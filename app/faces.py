from __future__ import annotations

import json
import logging
import threading
import uuid
from io import BytesIO
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageOps

from app.config import FACES_DIR, MODELS_DIR
from app.db import db_session
from app.gemini_service import detect_faces_with_gemini

logger = logging.getLogger(__name__)

YUNET_PATH = MODELS_DIR / "face_detection_yunet_2023mar.onnx"
SFACE_PATH = MODELS_DIR / "face_recognition_sface_2021dec.onnx"

# Official OpenCV SFace cosine similarity threshold is ~0.363.
# 0.39 balances merging the same person across lighting/angles/glasses
# while avoiding falsely merging two different family members.
SFACE_MATCH_THRESHOLD = 0.39
YUNET_SCORE_THRESHOLD = 0.72
YUNET_NMS_THRESHOLD = 0.30
MIN_FACE_SIZE_PX = 36

_model_lock = threading.Lock()
_detector: Any = None
_recognizer: Any = None


def _load_models() -> tuple[Any | None, Any | None]:
    global _detector, _recognizer
    if _detector is not None and _recognizer is not None:
        return _detector, _recognizer
    with _model_lock:
        if _detector is not None and _recognizer is not None:
            return _detector, _recognizer
        if not (YUNET_PATH.exists() and SFACE_PATH.exists()):
            logger.warning(
                "YuNet/SFace models not found in %s; falling back to Gemini face detection.",
                MODELS_DIR,
            )
            return None, None
        try:
            _detector = cv2.FaceDetectorYN.create(
                str(YUNET_PATH),
                "",
                (320, 320),
                score_threshold=YUNET_SCORE_THRESHOLD,
                nms_threshold=YUNET_NMS_THRESHOLD,
                top_k=500,
            )
            _recognizer = cv2.FaceRecognizerSF.create(str(SFACE_PATH), "")
            logger.info("Loaded YuNet + SFace face recognition models successfully.")
            return _detector, _recognizer
        except Exception as exc:
            logger.warning("Failed to load YuNet/SFace models: %s", exc)
            return None, None


def _load_exif_image(image_path: Path) -> Image.Image:
    with Image.open(image_path) as im:
        return ImageOps.exif_transpose(im).convert("RGB")


def _pil_to_bgr(img: Image.Image) -> np.ndarray:
    return cv2.cvtColor(np.asarray(img), cv2.COLOR_RGB2BGR)


def _image_to_jpeg_bytes(img: Image.Image, max_dim: int | None = None, quality: int = 88) -> bytes:
    work = img.copy()
    if max_dim is not None:
        work.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
    buf = BytesIO()
    work.save(buf, format="JPEG", quality=quality)
    return buf.getvalue()


def _parse_embedding(signature_json: str) -> tuple[np.ndarray | None, int, bool]:
    """Return (l2_normalized_vec, count, is_sface)."""
    try:
        data = json.loads(signature_json or "")
        if isinstance(data, dict) and data.get("engine") == "sface" and isinstance(data.get("vec"), list):
            vec = np.asarray(data["vec"], dtype=np.float32)
            norm = float(np.linalg.norm(vec))
            if vec.shape[0] == 128 and norm > 1e-6:
                return vec / norm, max(1, int(data.get("count", 1))), True
    except Exception:
        pass
    return None, 0, False


def _serialize_embedding(vec: np.ndarray, count: int) -> str:
    norm = float(np.linalg.norm(vec))
    if norm > 1e-6:
        vec = vec / norm
    return json.dumps(
        {
            "engine": "sface",
            "count": int(count),
            "vec": [round(float(x), 6) for x in vec.tolist()],
        }
    )


def _cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom <= 1e-6:
        return -1.0
    return float(np.dot(a, b) / denom)


def _crop_portrait(img: Image.Image, x: float, y: float, w: float, h: float) -> Image.Image:
    """Create a clean, centered square portrait crop (256x256) around the detected face."""
    w_img, h_img = img.size
    cx = x + w / 2.0
    cy = y + h * 0.48
    half = max(w, h) * 0.78

    left = max(0, int(round(cx - half)))
    top = max(0, int(round(cy - half)))
    right = min(w_img, int(round(cx + half)))
    bottom = min(h_img, int(round(cy + half)))

    # Keep crop roughly square even near image edges
    crop = img.crop((left, top, right, bottom))
    cw, ch = crop.size
    if cw == 0 or ch == 0:
        return img.resize((256, 256), Image.Resampling.LANCZOS)
    return ImageOps.fit(crop, (256, 256), method=Image.Resampling.LANCZOS, centering=(0.5, 0.45))


def _detect_and_embed_sface(full_img: Image.Image) -> list[tuple[np.ndarray, Image.Image, float]]:
    """Detect faces with YuNet and compute 128-D SFace embeddings.

    Returns list of (embedding_128d, portrait_pil, score).
    """
    detector, recognizer = _load_models()
    if detector is None or recognizer is None:
        return []

    w_orig, h_orig = full_img.size
    max_side = 1280
    scale = 1.0
    if max(w_orig, h_orig) > max_side:
        scale = max_side / float(max(w_orig, h_orig))
        resized = full_img.resize(
            (max(1, int(round(w_orig * scale))), max(1, int(round(h_orig * scale)))),
            Image.Resampling.LANCZOS,
        )
    else:
        resized = full_img

    bgr = _pil_to_bgr(resized)
    rh, rw = bgr.shape[:2]

    with _model_lock:
        detector.setInputSize((rw, rh))
        _ok, faces = detector.detect(bgr)

    if faces is None or len(faces) == 0:
        return []

    results: list[tuple[np.ndarray, Image.Image, float]] = []
    # Sort largest / highest-confidence faces first
    sorted_faces = sorted(faces, key=lambda f: float(f[2] * f[3]) * float(f[-1]), reverse=True)

    for face in sorted_faces:
        x, y, w, h = float(face[0]), float(face[1]), float(face[2]), float(face[3])
        score = float(face[-1])
        if min(w, h) < MIN_FACE_SIZE_PX or score < YUNET_SCORE_THRESHOLD:
            continue

        try:
            with _model_lock:
                aligned = recognizer.alignCrop(bgr, face)
                feat = recognizer.feature(aligned)
            emb = np.asarray(feat, dtype=np.float32).flatten()
            norm = float(np.linalg.norm(emb))
            if emb.shape[0] != 128 or norm <= 1e-6:
                continue
            emb = emb / norm
        except Exception as exc:
            logger.debug("SFace alignment/embedding failed: %s", exc)
            continue

        # Map box back to original high-res image for crisp avatar crop
        ox, oy, ow, oh = x / scale, y / scale, w / scale, h / scale
        portrait = _crop_portrait(full_img, ox, oy, ow, oh)
        results.append((emb, portrait, score))

    return results


def _detect_fallback_gemini(full_img: Image.Image) -> list[Image.Image]:
    resized_bytes = _image_to_jpeg_bytes(full_img, max_dim=1024, quality=85)
    boxes = detect_faces_with_gemini(resized_bytes, mime_type="image/jpeg")
    w_img, h_img = full_img.size
    crops: list[Image.Image] = []
    for ymin, xmin, ymax, xmax in boxes:
        x1 = (xmin / 1000.0) * w_img
        y1 = (ymin / 1000.0) * h_img
        x2 = (xmax / 1000.0) * w_img
        y2 = (ymax / 1000.0) * h_img
        crops.append(_crop_portrait(full_img, x1, y1, max(1.0, x2 - x1), max(1.0, y2 - y1)))
    return crops


def _load_user_people_embeddings(user_id: int) -> list[dict[str, Any]]:
    with db_session() as conn:
        rows = conn.execute(
            "SELECT id, name, avatar_path, signature_json FROM people WHERE user_id = ? ORDER BY id ASC",
            (user_id,),
        ).fetchall()
    items: list[dict[str, Any]] = []
    for row in rows:
        vec, count, is_sface = _parse_embedding(row["signature_json"])
        if is_sface and vec is not None:
            items.append(
                {
                    "id": int(row["id"]),
                    "name": row["name"],
                    "avatar_path": row["avatar_path"],
                    "vec": vec,
                    "count": count,
                }
            )
    return items


def scan_photo_for_faces(user_id: int, memory_id: int, image_path: Path) -> int:
    """Detect faces with YuNet + SFace embeddings and cluster matching people accurately."""
    if not image_path.exists():
        return 0

    try:
        full_img = _load_exif_image(image_path)
    except Exception as exc:
        logger.warning("Could not open photo %s: %s", image_path, exc)
        return 0

    user_faces_dir = FACES_DIR / str(user_id)
    user_faces_dir.mkdir(parents=True, exist_ok=True)

    detected = _detect_and_embed_sface(full_img)
    if not detected:
        # Fallback if models are missing
        detector, recognizer = _load_models()
        if detector is None or recognizer is None:
            fallback_crops = _detect_fallback_gemini(full_img)
            assigned: list[int] = []
            for crop in fallback_crops:
                avatar_name = f"{uuid.uuid4().hex}.jpg"
                (user_faces_dir / avatar_name).write_bytes(_image_to_jpeg_bytes(crop, max_dim=256, quality=88))
                with db_session() as conn:
                    cur = conn.execute(
                        "INSERT INTO people (user_id, name, avatar_path, signature_json) VALUES (?, ?, ?, ?)",
                        (user_id, "Untitled", f"{user_id}/{avatar_name}", json.dumps({"engine": "fallback"})),
                    )
                    assigned.append(int(cur.lastrowid))
            with db_session() as conn:
                for pid in assigned:
                    conn.execute(
                        "INSERT OR IGNORE INTO memory_people (memory_id, person_id) VALUES (?, ?)",
                        (memory_id, pid),
                    )
            return len(assigned)
        return 0

    existing_people = _load_user_people_embeddings(user_id)
    used_person_ids: set[int] = set()
    assigned_people: list[int] = []

    for emb, portrait, _score in detected:
        best_person: dict[str, Any] | None = None
        best_sim = -1.0

        for person in existing_people:
            if person["id"] in used_person_ids:
                continue
            sim = _cosine_similarity(emb, person["vec"])
            if sim > best_sim:
                best_sim = sim
                best_person = person

        if best_person is not None and best_sim >= SFACE_MATCH_THRESHOLD:
            person_id = best_person["id"]
            # Update running centroid so recognition improves as more photos are added
            new_count = best_person["count"] + 1
            new_vec = (best_person["vec"] * best_person["count"] + emb) / float(new_count)
            norm = float(np.linalg.norm(new_vec))
            if norm > 1e-6:
                new_vec = new_vec / norm
            best_person["vec"] = new_vec
            best_person["count"] = new_count
            with db_session() as conn:
                conn.execute(
                    "UPDATE people SET signature_json = ? WHERE id = ?",
                    (_serialize_embedding(new_vec, new_count), person_id),
                )
        else:
            avatar_name = f"{uuid.uuid4().hex}.jpg"
            avatar_path = user_faces_dir / avatar_name
            avatar_path.write_bytes(_image_to_jpeg_bytes(portrait, max_dim=256, quality=90))
            rel_avatar = f"{user_id}/{avatar_name}"
            with db_session() as conn:
                cur = conn.execute(
                    "INSERT INTO people (user_id, name, avatar_path, signature_json) VALUES (?, ?, ?, ?)",
                    (user_id, "Untitled", rel_avatar, _serialize_embedding(emb, 1)),
                )
                person_id = int(cur.lastrowid)
            existing_people.append(
                {
                    "id": person_id,
                    "name": "Untitled",
                    "avatar_path": rel_avatar,
                    "vec": emb,
                    "count": 1,
                }
            )

        used_person_ids.add(person_id)
        assigned_people.append(person_id)

    with db_session() as conn:
        for person_id in assigned_people:
            conn.execute(
                "INSERT OR IGNORE INTO memory_people (memory_id, person_id) VALUES (?, ?)",
                (memory_id, person_id),
            )

    return len(assigned_people)


def scan_all_user_photos(user_id: int, uploads_root: Path, force: bool = False) -> dict[str, Any]:
    """Scan user photos with YuNet + SFace.

    When force=True, rebuilds Untitled/legacy clusters cleanly from scratch
    so upgraded recognition fixes any previously misgrouped faces.
    """
    if force:
        with db_session() as conn:
            # Remove old links and legacy non-SFace or Untitled clusters
            legacy_people = conn.execute(
                "SELECT id, avatar_path, name, signature_json FROM people WHERE user_id = ?",
                (user_id,),
            ).fetchall()
            for row in legacy_people:
                _vec, _cnt, is_sface = _parse_embedding(row["signature_json"])
                if not is_sface or row["name"] == "Untitled":
                    avatar = FACES_DIR / row["avatar_path"]
                    if avatar.exists():
                        try:
                            avatar.unlink()
                        except OSError:
                            pass
                    conn.execute("DELETE FROM people WHERE id = ?", (row["id"],))

            # Clear links for photos we are about to re-scan
            conn.execute(
                """
                DELETE FROM memory_people
                WHERE memory_id IN (SELECT id FROM memories WHERE user_id = ? AND category = 'photo')
                """,
                (user_id,),
            )

    with db_session() as conn:
        if force:
            photos = conn.execute(
                """
                SELECT m.id, m.file_path
                FROM memories m
                WHERE m.user_id = ? AND m.category = 'photo' AND m.file_path IS NOT NULL
                ORDER BY m.id ASC
                """,
                (user_id,),
            ).fetchall()
        else:
            photos = conn.execute(
                """
                SELECT m.id, m.file_path
                FROM memories m
                WHERE m.user_id = ?
                  AND m.category = 'photo'
                  AND m.file_path IS NOT NULL
                  AND NOT EXISTS (
                    SELECT 1 FROM memory_people mp WHERE mp.memory_id = m.id
                  )
                ORDER BY m.id ASC
                """,
                (user_id,),
            ).fetchall()

    total_faces = 0
    scanned_photos = 0
    for row in photos:
        rel = row["file_path"]
        abs_path = uploads_root / rel
        if not abs_path.exists():
            continue
        scanned_photos += 1
        try:
            total_faces += scan_photo_for_faces(user_id, int(row["id"]), abs_path)
        except Exception as exc:
            logger.warning("Face scan failed for memory %s: %s", row["id"], exc)

    return {"scanned_photos": scanned_photos, "faces_detected": total_faces}
