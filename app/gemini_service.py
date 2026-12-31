from __future__ import annotations

import json
import logging
import re
import time
from pathlib import Path
from typing import Any

from app.config import GEMINI_API_KEY, GEMINI_MODEL

logger = logging.getLogger(__name__)

_MODEL_CANDIDATES = [
    GEMINI_MODEL,
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
]

_client = None
_client_error: str | None = None
_cached_status: dict[str, Any] | None = None


def _get_client():
    global _client, _client_error
    if not GEMINI_API_KEY:
        _client_error = "GEMINI_API_KEY not configured"
        return None
    if _client is not None:
        return _client
    try:
        from google import genai
        from google.genai import types

        _client = genai.Client(
            api_key=GEMINI_API_KEY,
            http_options=types.HttpOptions(timeout=20_000),
        )
        _client_error = None
        return _client
    except Exception as exc:
        _client_error = str(exc)
        logger.warning("Failed to initialize Gemini client: %s", exc)
        return None


def _extract_json_block(text: str) -> dict[str, Any]:
    cleaned = (text or "").strip()
    match = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if not match:
        return {}
    try:
        data = json.loads(match.group(0))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _generate_with_fallback(contents: Any) -> tuple[str | None, str | None]:
    client = _get_client()
    if client is None:
        return None, _client_error or "Gemini unavailable"

    seen: set[str] = set()
    last_error = "Gemini request failed"
    for model_name in _MODEL_CANDIDATES:
        if not model_name or model_name in seen:
            continue
        seen.add(model_name)
        for attempt in range(2):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=contents,
                )
                text = getattr(response, "text", None)
                if text and text.strip():
                    return text.strip(), None
                break
            except Exception as exc:
                last_error = f"{model_name}: {exc}"
                err_str = str(exc)
                if attempt == 0 and ("503" in err_str or "UNAVAILABLE" in err_str or "429" in err_str):
                    time.sleep(1.5)
                    continue
                logger.warning("Gemini call failed on %s: %s", model_name, exc)
                break
    return None, last_error


def get_gemini_status() -> dict[str, Any]:
    global _cached_status
    if not GEMINI_API_KEY:
        return {"configured": False, "available": False, "model": GEMINI_MODEL, "label": "Gemini not configured"}
    if _cached_status is not None:
        return _cached_status
    client = _get_client()
    status = {
        "configured": True,
        "available": client is not None,
        "model": GEMINI_MODEL,
        "label": "Gemini ready" if client is not None else "Gemini offline",
    }
    _cached_status = status
    return status


def analyze_text_memory(category: str, title: str, text: str) -> dict[str, str]:
    snippet = (text or "").strip()[:6000]
    if not snippet:
        return {"summary": "", "tags": "", "indexed_by": "local"}

    prompt = (
        f"You are Yaad, a personal memory assistant. Analyze this saved {category} titled '{title}'.\n"
        "Return ONLY valid JSON with keys:\n"
        '- "title": short clean title (max 8 words)\n'
        '- "summary": concise 1-2 sentence summary capturing key dates, names, numbers, or facts\n'
        '- "tags": comma-separated 3-6 lowercase keywords (include Hindi/Hinglish equivalents if relevant)\n\n'
        f"Content:\n{snippet}"
    )
    raw, err = _generate_with_fallback(prompt)
    if not raw:
        logger.info("Using local indexing fallback: %s", err)
        return {"summary": snippet[:220], "tags": "", "indexed_by": "local"}

    parsed = _extract_json_block(raw)
    return {
        "title": str(parsed.get("title") or "").strip(),
        "summary": str(parsed.get("summary") or raw[:220]).strip(),
        "tags": str(parsed.get("tags") or "").strip(),
        "indexed_by": "gemini",
    }


def analyze_image_memory(image_path: Path, filename: str, caption: str = "") -> dict[str, str]:
    client = _get_client()
    if client is None or not image_path.exists():
        return {"content": caption, "summary": caption or filename, "tags": "photo", "indexed_by": "local"}

    try:
        from io import BytesIO
        from PIL import Image, ImageOps
        from google.genai import types

        with Image.open(image_path) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
            im.thumbnail((1280, 1280), Image.Resampling.LANCZOS)
            buf = BytesIO()
            im.save(buf, format="JPEG", quality=85)
            image_bytes = buf.getvalue()
        mime_type = "image/jpeg"

        prompt = (
            "You are Yaad, a personal memory assistant. Inspect this photo/screenshot carefully.\n"
            "Extract all visible text (OCR) if any, describe people/objects/scene/context briefly.\n"
            f"User note: {caption or '(none)'}\n"
            "Return ONLY valid JSON with keys:\n"
            '- "summary": concise 1-2 sentence description\n'
            '- "ocr_text": any text visible in the image (or empty string)\n'
            '- "tags": comma-separated 4-8 descriptive lowercase keywords'
        )
        part = types.Part.from_bytes(data=image_bytes, mime_type=mime_type)
        raw, err = _generate_with_fallback([prompt, part])
        if not raw:
            logger.info("Image Gemini fallback for %s: %s", filename, err)
            return {"content": caption, "summary": caption or f"Photo {filename}", "tags": "photo", "indexed_by": "local"}

        parsed = _extract_json_block(raw)
        ocr_text = str(parsed.get("ocr_text") or "").strip()
        summary = str(parsed.get("summary") or raw[:240]).strip()
        tags = str(parsed.get("tags") or "photo").strip()
        combined = "\n".join(p for p in [caption.strip(), ocr_text, summary] if p).strip()
        return {"content": combined, "summary": summary, "tags": tags, "indexed_by": "gemini"}
    except Exception as exc:
        logger.warning("Gemini image analysis error: %s", exc)
        return {"content": caption, "summary": caption or f"Photo {filename}", "tags": "photo", "indexed_by": "local"}


def analyze_audio_memory(audio_path: Path, filename: str, mime_type: str, note: str = "") -> dict[str, str]:
    client = _get_client()
    if client is None or not audio_path.exists():
        return {"content": note, "summary": note or f"Voice note {filename}", "tags": "voice,audio", "indexed_by": "local"}

    try:
        from google.genai import types

        audio_bytes = audio_path.read_bytes()
        prompt = (
            "You are Yaad, a personal memory assistant. Listen to this voice note (it may be English, Hindi, or Hinglish).\n"
            "Return ONLY valid JSON with keys:\n"
            '- "transcript": faithful transcript\n'
            '- "summary": concise 1-2 sentence summary\n'
            '- "tags": comma-separated 3-6 lowercase keywords'
        )
        part = types.Part.from_bytes(data=audio_bytes, mime_type=mime_type or "audio/mpeg")
        raw, err = _generate_with_fallback([prompt, part])
        if not raw:
            logger.info("Audio Gemini fallback for %s: %s", filename, err)
            return {"content": note, "summary": note or f"Voice note {filename}", "tags": "voice,audio", "indexed_by": "local"}

        parsed = _extract_json_block(raw)
        transcript = str(parsed.get("transcript") or raw).strip()
        summary = str(parsed.get("summary") or transcript[:220]).strip()
        tags = str(parsed.get("tags") or "voice,audio").strip()
        combined = "\n".join(p for p in [note.strip(), transcript] if p).strip()
        return {"content": combined, "summary": summary, "tags": tags, "indexed_by": "gemini"}
    except Exception as exc:
        logger.warning("Gemini audio analysis error: %s", exc)
        return {"content": note, "summary": note or f"Voice note {filename}", "tags": "voice,audio", "indexed_by": "local"}


def _resize_image_bytes(raw_bytes: bytes, max_dim: int = 1024, quality: int = 82) -> tuple[bytes, str]:
    """Resize/re-encode image bytes to compact JPEG for fast Gemini Vision calls."""
    try:
        from io import BytesIO
        from PIL import Image, ImageOps

        with Image.open(BytesIO(raw_bytes)) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
            im.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
            buf = BytesIO()
            im.save(buf, format="JPEG", quality=quality)
            return buf.getvalue(), "image/jpeg"
    except Exception:
        return raw_bytes, "image/jpeg"


def answer_question(
    question: str,
    retrieved_memories: list[dict[str, Any]],
    attachment_bytes: bytes | None = None,
    attachment_mime: str | None = None,
    candidate_images: list[tuple[int, bytes, str]] | None = None,
) -> tuple[str, str]:
    """Return (answer_text, engine_used) where engine_used is 'gemini' or 'bm25'."""
    context_blocks: list[str] = []
    for idx, mem in enumerate(retrieved_memories, start=1):
        people_str = ", ".join(mem.get("people_names", [])) if mem.get("people_names") else ""
        parts = [
            f"[Memory {idx}] ID={mem['id']} | Type={mem['category'].upper()} | Title={mem['title']}",
            f"Saved: {mem.get('created_at', '')}",
        ]
        if people_str:
            parts.append(f"People: {people_str}")
        if mem.get("source_url"):
            parts.append(f"URL: {mem['source_url']}")
        if mem.get("tags"):
            parts.append(f"Tags: {mem['tags']}")
        body = (mem.get("content") or mem.get("summary") or "").strip()[:1200]
        if body:
            parts.append(f"Content: {body}")
        context_blocks.append("\n".join(parts))

    context_text = "\n\n".join(context_blocks) if context_blocks else "(No matching saved memories found.)"

    visual_note = ""
    if attachment_bytes and candidate_images:
        visual_note = (
            "\nVisual comparison mode: The user attached a QUERY PHOTO, and thumbnails of their saved photos are also attached below with their [Memory N] labels. "
            "Carefully compare the QUERY PHOTO against every saved photo thumbnail visually (same person, same outfit/colors, same background/location, same pose, or exact/near duplicate). "
            "List the closest matching or similar photos first using [Memory N] and explain briefly why each matches. "
            "Do NOT claim you cannot see the saved photos — their thumbnails are right below.\n"
        )

    system_prompt = (
        "You are Yaad, a warm, helpful personal memory assistant. "
        "The user may ask in English, Hindi, or Hinglish — reply naturally in the same language style.\n"
        "Answer ONLY using the saved memories below (and any attached photos if provided). "
        "Cite the exact source memory titles using [Memory N] when referencing them. "
        "If the saved memories do not contain the answer, honestly say you couldn't find it in their saved memories and suggest what they could save.\n"
        f"{visual_note}\n"
        f"Saved memories:\n{context_text}\n\n"
        f"User question: {question}"
    )

    contents: Any = system_prompt
    if attachment_bytes and attachment_mime:
        try:
            from google.genai import types

            compact_bytes, compact_mime = _resize_image_bytes(attachment_bytes, max_dim=768, quality=82)
            parts_list: list[Any] = [
                system_prompt,
                "\nQUERY PHOTO (attached by user):",
                types.Part.from_bytes(data=compact_bytes, mime_type=compact_mime),
            ]
            if candidate_images:
                parts_list.append("\nSAVED PHOTO THUMBNAILS TO COMPARE:")
                for mem_idx, thumb_bytes, mem_title in candidate_images:
                    parts_list.append(f"\n[Memory {mem_idx}] {mem_title}:")
                    parts_list.append(types.Part.from_bytes(data=thumb_bytes, mime_type="image/jpeg"))
            contents = parts_list
        except Exception as exc:
            logger.warning("Could not attach image parts to Gemini request: %s", exc)

    answer, err = _generate_with_fallback(contents)
    if answer:
        return answer, "gemini"

    logger.info("Ask Yaad falling back to BM25 summary: %s", err)
    if not retrieved_memories:
        return (
            "I couldn't reach Gemini right now, and keyword search (BM25) didn't find any saved memories matching your question. "
            "Try saving a note, PDF, link, or photo first, or use a few different keywords.",
            "bm25",
        )

    lines = [
        "Gemini is currently unavailable, so here are the closest matches from your saved memories (BM25 keyword search):"
    ]
    for idx, mem in enumerate(retrieved_memories[:4], start=1):
        snippet = (mem.get("summary") or mem.get("content") or "").strip().replace("\n", " ")[:180]
        detail = f" — {snippet}" if snippet else ""
        lines.append(f"• [Memory {idx}] **{mem['title']}** ({mem['category'].upper()}){detail}")
    return "\n".join(lines), "bm25"


def detect_faces_with_gemini(image_bytes: bytes, mime_type: str = "image/jpeg") -> list[list[int]]:
    """Use Gemini Vision to detect human faces and return normalized [ymin, xmin, ymax, xmax] boxes (0-1000)."""
    client = _get_client()
    if client is None:
        return []
    try:
        from google.genai import types

        prompt = (
            "Detect every clearly visible human face in this photo (including tilted, selfie, or partially turned faces). "
            "Return ONLY valid JSON in this exact format:\n"
            '{"faces": [{"box_2d": [ymin, xmin, ymax, xmax]}]}\n'
            "where coordinates are integers from 0 to 1000 relative to image height (y) and width (x). "
            'If there are no human faces, return {"faces": []}.'
        )
        part = types.Part.from_bytes(data=image_bytes, mime_type=mime_type)
        raw, err = _generate_with_fallback([prompt, part])
        if not raw:
            logger.warning("Gemini face detection failed: %s", err)
            return []
        parsed = _extract_json_block(raw)
        faces = parsed.get("faces") or []
        boxes: list[list[int]] = []
        for item in faces:
            box = item.get("box_2d") if isinstance(item, dict) else item
            if isinstance(box, list) and len(box) == 4:
                try:
                    ymin, xmin, ymax, xmax = [max(0, min(1000, int(round(float(v))))) for v in box]
                    if ymax > ymin + 20 and xmax > xmin + 20:
                        boxes.append([ymin, xmin, ymax, xmax])
                except (ValueError, TypeError):
                    continue
        return boxes
    except Exception as exc:
        logger.warning("Gemini face detection error: %s", exc)
        return []


def match_face_with_gemini(
    new_face_bytes: bytes,
    candidates: list[tuple[int, bytes]],
) -> int | None:
    """Ask Gemini Vision which existing candidate face avatar shows the SAME person as new_face_bytes."""
    client = _get_client()
    if client is None or not candidates:
        return None
    try:
        from google.genai import types

        parts: list[Any] = [
            "Compare the TARGET face below against the numbered CANDIDATE faces. "
            "Decide if any candidate shows the exact same real person (ignore lighting, angle, glasses, expression). "
            'Return ONLY valid JSON: {"match_index": <1-based integer or null>}. '
            "Be reasonably confident before matching two faces as the same person.\n\nTARGET FACE:",
            types.Part.from_bytes(data=new_face_bytes, mime_type="image/jpeg"),
        ]
        for idx, (_pid, cand_bytes) in enumerate(candidates, start=1):
            parts.append(f"\nCANDIDATE {idx}:")
            parts.append(types.Part.from_bytes(data=cand_bytes, mime_type="image/jpeg"))

        raw, err = _generate_with_fallback(parts)
        if not raw:
            logger.warning("Gemini face match failed: %s", err)
            return None
        parsed = _extract_json_block(raw)
        match_idx = parsed.get("match_index")
        if isinstance(match_idx, int) and 1 <= match_idx <= len(candidates):
            return candidates[match_idx - 1][0]
        return None
    except Exception as exc:
        logger.warning("Gemini face match error: %s", exc)
        return None
