from __future__ import annotations

import json
import logging
import re
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Cookie, Depends, FastAPI, File, Form, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.auth import (
    clear_session_cookie,
    create_session,
    delete_session,
    get_user_by_token,
    hash_password,
    require_user,
    set_session_cookie,
    verify_password,
)
from app.config import (
    FACES_DIR,
    MAX_UPLOAD_BYTES,
    SESSION_COOKIE_NAME,
    STATIC_DIR,
    UPLOADS_DIR,
    ensure_dirs,
)
from app.db import db_session, init_db
from app.faces import scan_all_user_photos, scan_photo_for_faces
from app.gemini_service import (
    analyze_audio_memory,
    analyze_image_memory,
    analyze_text_memory,
    answer_question,
    get_gemini_status,
)
from app.ingestion import classify_upload, extract_pdf_text, fetch_url_content, guess_title_from_text, is_url
from app.search import search_memories

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_dirs()
    init_db()
    yield


app = FastAPI(title="Yaad", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


# ---------------------------------------------------------------------------
# Pydantic schemas
# ---------------------------------------------------------------------------

class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: str = Field(min_length=3, max_length=160)
    password: str = Field(min_length=6, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=160)
    password: str = Field(min_length=1, max_length=128)


class UpdateMemoryRequest(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    content: str | None = Field(default=None, max_length=30000)
    tags: str | None = Field(default=None, max_length=500)


class RenamePersonRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _safe_filename(original: str) -> str:
    stem = Path(original or "file").name
    stem = re.sub(r"[^a-zA-Z0-9._-]", "_", stem)
    return stem[:120] or "file"


def _hydrate_memories(conn, user_id: int, rows: list[Any]) -> list[dict[str, Any]]:
    if not rows:
        return []
    mem_ids = [int(r["id"]) for r in rows]
    placeholders = ",".join("?" for _ in mem_ids)
    people_links = conn.execute(
        f"""
        SELECT mp.memory_id, p.id AS person_id, p.name, p.avatar_path
        FROM memory_people mp
        JOIN people p ON p.id = mp.person_id
        WHERE p.user_id = ? AND mp.memory_id IN ({placeholders})
        """,
        [user_id, *mem_ids],
    ).fetchall()

    people_map: dict[int, list[dict[str, Any]]] = {}
    for link in people_links:
        mid = int(link["memory_id"])
        people_map.setdefault(mid, []).append(
            {
                "id": int(link["person_id"]),
                "name": link["name"],
                "avatar_url": f"/media/faces/{link['avatar_path']}",
            }
        )

    result: list[dict[str, Any]] = []
    for row in rows:
        mid = int(row["id"])
        file_rel = row["file_path"]
        people_list = people_map.get(mid, [])
        result.append(
            {
                "id": mid,
                "category": row["category"],
                "title": row["title"],
                "content": row["content"],
                "summary": row["summary"],
                "tags": row["tags"],
                "source_url": row["source_url"],
                "file_url": f"/media/uploads/{file_rel}" if file_rel else None,
                "file_name": row["file_name"],
                "mime_type": row["mime_type"],
                "file_size": row["file_size"],
                "indexed_by": row["indexed_by"],
                "created_at": row["created_at"],
                "people": people_list,
                "people_names": [p["name"] for p in people_list],
            }
        )
    return result


def _get_all_user_memories(user_id: int) -> list[dict[str, Any]]:
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM memories WHERE user_id = ? ORDER BY created_at DESC, id DESC",
            (user_id,),
        ).fetchall()
        return _hydrate_memories(conn, user_id, rows)


def _get_category_counts(user_id: int) -> dict[str, int]:
    counts = {"all": 0, "photo": 0, "video": 0, "link": 0, "note": 0, "pdf": 0, "voice": 0}
    with db_session() as conn:
        rows = conn.execute(
            "SELECT category, COUNT(*) AS cnt FROM memories WHERE user_id = ? GROUP BY category",
            (user_id,),
        ).fetchall()
    total = 0
    for row in rows:
        cat = row["category"]
        cnt = int(row["cnt"])
        if cat in counts:
            counts[cat] = cnt
        total += cnt
    counts["all"] = total
    return counts


def _cleanup_orphan_people(conn, user_id: int) -> None:
    orphans = conn.execute(
        """
        SELECT p.id, p.avatar_path
        FROM people p
        LEFT JOIN memory_people mp ON mp.person_id = p.id
        WHERE p.user_id = ? AND mp.memory_id IS NULL
        """,
        (user_id,),
    ).fetchall()
    for orphan in orphans:
        avatar = FACES_DIR / orphan["avatar_path"]
        if avatar.exists():
            try:
                avatar.unlink()
            except OSError:
                pass
        conn.execute("DELETE FROM people WHERE id = ?", (orphan["id"],))


# ---------------------------------------------------------------------------
# HTML Pages
# ---------------------------------------------------------------------------

@app.get("/", include_in_schema=False)
def serve_index(yaad_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME)):
    user = get_user_by_token(yaad_session)
    if not user:
        return RedirectResponse(url="/auth", status_code=status.HTTP_302_FOUND)
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/auth", include_in_schema=False)
def serve_auth(yaad_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME)):
    user = get_user_by_token(yaad_session)
    if user:
        return RedirectResponse(url="/", status_code=status.HTTP_302_FOUND)
    return FileResponse(str(STATIC_DIR / "auth.html"))


# ---------------------------------------------------------------------------
# Media (user-scoped)
# ---------------------------------------------------------------------------

@app.get("/media/uploads/{owner_id}/{filename}", include_in_schema=False)
def serve_upload(owner_id: int, filename: str, user: dict[str, Any] = Depends(require_user)):
    if user["id"] != owner_id:
        raise HTTPException(status_code=403, detail="Forbidden")
    safe = Path(filename).name
    target = (UPLOADS_DIR / str(owner_id) / safe).resolve()
    if not str(target).startswith(str((UPLOADS_DIR / str(owner_id)).resolve())) or not target.exists():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(str(target))


@app.get("/media/faces/{owner_id}/{filename}", include_in_schema=False)
def serve_face(owner_id: int, filename: str, user: dict[str, Any] = Depends(require_user)):
    if user["id"] != owner_id:
        raise HTTPException(status_code=403, detail="Forbidden")
    safe = Path(filename).name
    target = (FACES_DIR / str(owner_id) / safe).resolve()
    if not str(target).startswith(str((FACES_DIR / str(owner_id)).resolve())) or not target.exists():
        raise HTTPException(status_code=404, detail="Face not found")
    return FileResponse(str(target))


# ---------------------------------------------------------------------------
# Authentication API
# ---------------------------------------------------------------------------

@app.post("/api/auth/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, response: Response):
    name = payload.name.strip()
    email = payload.email.strip().lower()
    if not EMAIL_RE.match(email):
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")
    if len(name) < 2:
        raise HTTPException(status_code=400, detail="Name must be at least 2 characters.")

    pw_hash = hash_password(payload.password)
    with db_session() as conn:
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            raise HTTPException(status_code=409, detail="An account with this email already exists.")
        cursor = conn.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            (name, email, pw_hash),
        )
        user_id = int(cursor.lastrowid)

    token, _ = create_session(user_id)
    set_session_cookie(response, token)
    return {"user": {"id": user_id, "name": name, "email": email}}


@app.post("/api/auth/login")
def login(payload: LoginRequest, response: Response):
    email = payload.email.strip().lower()
    with db_session() as conn:
        row = conn.execute(
            "SELECT id, name, email, password_hash FROM users WHERE email = ?",
            (email,),
        ).fetchone()
    if not row or not verify_password(payload.password, row["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    token, _ = create_session(int(row["id"]))
    set_session_cookie(response, token)
    return {"user": {"id": int(row["id"]), "name": row["name"], "email": row["email"]}}


@app.post("/api/auth/logout")
def logout(
    response: Response,
    yaad_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
):
    delete_session(yaad_session)
    clear_session_cookie(response)
    return {"ok": True}


@app.get("/api/auth/me")
def me(user: dict[str, Any] = Depends(require_user)):
    return {"user": user}


# ---------------------------------------------------------------------------
# Status API
# ---------------------------------------------------------------------------

@app.get("/api/status")
def api_status(user: dict[str, Any] = Depends(require_user)):
    counts = _get_category_counts(user["id"])
    gemini = get_gemini_status()
    return {
        "gemini": gemini,
        "counts": counts,
        "total_saved": counts["all"],
        "user": user,
    }


# ---------------------------------------------------------------------------
# Memories API
# ---------------------------------------------------------------------------

@app.get("/api/memories")
def list_memories(
    category: str = Query(default="all"),
    person_id: int | None = Query(default=None),
    q: str = Query(default=""),
    user: dict[str, Any] = Depends(require_user),
):
    memories = _get_all_user_memories(user["id"])
    if category and category != "all":
        memories = [m for m in memories if m["category"] == category]
    if person_id is not None:
        memories = [m for m in memories if any(p["id"] == person_id for p in m["people"])]
    if q.strip():
        memories = search_memories(q.strip(), memories, top_k=30)

    return {
        "memories": memories,
        "counts": _get_category_counts(user["id"]),
    }


@app.post("/api/memories", status_code=status.HTTP_201_CREATED)
async def create_memory(
    text: str = Form(default=""),
    category_override: str = Form(default=""),
    file: UploadFile | None = File(default=None),
    user: dict[str, Any] = Depends(require_user),
):
    raw_text = (text or "").strip()
    has_file = file is not None and bool(file.filename)

    if not raw_text and not has_file:
        raise HTTPException(status_code=400, detail="Please enter a note/link or choose a file to save.")

    user_id = int(user["id"])
    category = "note"
    title = ""
    content = raw_text
    summary = ""
    tags = ""
    source_url: str | None = None
    file_rel: str | None = None
    orig_filename: str | None = None
    mime_type: str | None = None
    file_size: int | None = None
    indexed_by = "local"
    saved_abs_path: Path | None = None

    if has_file and file is not None:
        orig_filename = file.filename or "upload"
        mime_type = file.content_type
        blob = await file.read()
        if len(blob) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="File is too large (max 50 MB).")
        file_size = len(blob)

        valid_overrides = {"photo", "video", "link", "note", "pdf", "voice"}
        category = category_override if category_override in valid_overrides else classify_upload(orig_filename, mime_type)

        user_upload_dir = UPLOADS_DIR / str(user_id)
        user_upload_dir.mkdir(parents=True, exist_ok=True)
        stored_name = f"{uuid.uuid4().hex}_{_safe_filename(orig_filename)}"
        saved_abs_path = user_upload_dir / stored_name
        saved_abs_path.write_bytes(blob)
        file_rel = f"{user_id}/{stored_name}"

        title = orig_filename

        if category == "photo":
            analysis = analyze_image_memory(saved_abs_path, orig_filename, caption=raw_text)
            content = analysis["content"]
            summary = analysis["summary"]
            tags = analysis["tags"]
            indexed_by = analysis["indexed_by"]
        elif category == "pdf":
            extracted = extract_pdf_text(saved_abs_path)
            combined = "\n\n".join(p for p in [raw_text, extracted] if p).strip()
            analysis = analyze_text_memory("pdf", orig_filename, combined)
            content = combined
            summary = analysis.get("summary") or guess_title_from_text(combined, orig_filename)
            tags = analysis.get("tags") or "pdf,document"
            indexed_by = analysis.get("indexed_by", "local")
        elif category == "voice":
            analysis = analyze_audio_memory(saved_abs_path, orig_filename, mime_type or "audio/mpeg", note=raw_text)
            content = analysis["content"]
            summary = analysis["summary"]
            tags = analysis["tags"]
            indexed_by = analysis["indexed_by"]
        elif category == "video":
            summary = raw_text or f"Saved video: {orig_filename}"
            tags = "video"
            content = raw_text
        else:
            # Text file uploaded as note
            decoded = ""
            try:
                decoded = blob.decode("utf-8", errors="ignore")[:15000]
            except Exception:
                decoded = ""
            combined = "\n\n".join(p for p in [raw_text, decoded] if p).strip()
            analysis = analyze_text_memory("note", orig_filename, combined)
            content = combined
            summary = analysis.get("summary") or guess_title_from_text(combined, orig_filename)
            tags = analysis.get("tags") or "note"
            indexed_by = analysis.get("indexed_by", "local")
    else:
        if is_url(raw_text):
            category = "link"
            source_url = raw_text
            page_title, page_text = fetch_url_content(raw_text)
            title = page_title or raw_text
            content = page_text or raw_text
            analysis = analyze_text_memory("link", title, content)
            summary = analysis.get("summary") or page_title or raw_text
            tags = analysis.get("tags") or "link"
            indexed_by = analysis.get("indexed_by", "local")
        else:
            category = "note"
            title = guess_title_from_text(raw_text, "Quick note")
            analysis = analyze_text_memory("note", title, raw_text)
            if analysis.get("title"):
                title = analysis["title"]
            summary = analysis.get("summary") or guess_title_from_text(raw_text, "Quick note")
            tags = analysis.get("tags") or "note"
            indexed_by = analysis.get("indexed_by", "local")

    with db_session() as conn:
        cursor = conn.execute(
            """
            INSERT INTO memories (
                user_id, category, title, content, summary, tags,
                source_url, file_path, file_name, mime_type, file_size, indexed_by
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                category,
                title,
                content,
                summary,
                tags,
                source_url,
                file_rel,
                orig_filename,
                mime_type,
                file_size,
                indexed_by,
            ),
        )
        memory_id = int(cursor.lastrowid)

    # Auto-detect faces when a photo is saved
    faces_found = 0
    if category == "photo" and saved_abs_path is not None:
        try:
            faces_found = scan_photo_for_faces(user_id, memory_id, saved_abs_path)
        except Exception as exc:
            logger.warning("Auto face scan failed: %s", exc)

    with db_session() as conn:
        row = conn.execute("SELECT * FROM memories WHERE id = ? AND user_id = ?", (memory_id, user_id)).fetchone()
        hydrated = _hydrate_memories(conn, user_id, [row])[0]

    return {
        "memory": hydrated,
        "faces_found": faces_found,
        "counts": _get_category_counts(user_id),
    }


@app.get("/api/memories/{memory_id}")
def get_memory(memory_id: int, user: dict[str, Any] = Depends(require_user)):
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM memories WHERE id = ? AND user_id = ?",
            (memory_id, user["id"]),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Memory not found.")
        hydrated = _hydrate_memories(conn, user["id"], [row])[0]
    return {"memory": hydrated}


@app.patch("/api/memories/{memory_id}")
def update_memory(
    memory_id: int,
    payload: UpdateMemoryRequest,
    user: dict[str, Any] = Depends(require_user),
):
    with db_session() as conn:
        existing = conn.execute(
            "SELECT * FROM memories WHERE id = ? AND user_id = ?",
            (memory_id, user["id"]),
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Memory not found.")
        new_title = payload.title.strip() if payload.title is not None else existing["title"]
        new_content = payload.content if payload.content is not None else existing["content"]
        new_tags = payload.tags.strip() if payload.tags is not None else existing["tags"]
        conn.execute(
            "UPDATE memories SET title = ?, content = ?, tags = ? WHERE id = ? AND user_id = ?",
            (new_title or existing["title"], new_content, new_tags, memory_id, user["id"]),
        )
        row = conn.execute("SELECT * FROM memories WHERE id = ? AND user_id = ?", (memory_id, user["id"])).fetchone()
        hydrated = _hydrate_memories(conn, user["id"], [row])[0]
    return {"memory": hydrated}


@app.delete("/api/memories/{memory_id}")
def delete_memory(memory_id: int, user: dict[str, Any] = Depends(require_user)):
    with db_session() as conn:
        existing = conn.execute(
            "SELECT file_path FROM memories WHERE id = ? AND user_id = ?",
            (memory_id, user["id"]),
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Memory not found.")
        if existing["file_path"]:
            target = UPLOADS_DIR / existing["file_path"]
            if target.exists():
                try:
                    target.unlink()
                except OSError:
                    pass
        conn.execute("DELETE FROM memories WHERE id = ? AND user_id = ?", (memory_id, user["id"]))
        _cleanup_orphan_people(conn, user["id"])
    return {"ok": True, "counts": _get_category_counts(user["id"])}


# ---------------------------------------------------------------------------
# People / Face Grouping API
# ---------------------------------------------------------------------------

@app.get("/api/people")
def list_people(user: dict[str, Any] = Depends(require_user)):
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT p.id, p.name, p.avatar_path, COUNT(mp.memory_id) AS photo_count
            FROM people p
            LEFT JOIN memory_people mp ON mp.person_id = p.id
            WHERE p.user_id = ?
            GROUP BY p.id
            HAVING photo_count > 0
            ORDER BY photo_count DESC, p.id ASC
            """,
            (user["id"],),
        ).fetchall()
    return {
        "people": [
            {
                "id": int(r["id"]),
                "name": r["name"],
                "avatar_url": f"/media/faces/{r['avatar_path']}",
                "count": int(r["photo_count"]),
            }
            for r in rows
        ]
    }


@app.post("/api/people/scan")
def scan_people(
    force: bool = Query(default=True),
    user: dict[str, Any] = Depends(require_user),
):
    stats = scan_all_user_photos(user["id"], UPLOADS_DIR, force=force)
    people_data = list_people(user)
    return {**stats, **people_data}


@app.patch("/api/people/{person_id}")
def rename_person(
    person_id: int,
    payload: RenamePersonRequest,
    user: dict[str, Any] = Depends(require_user),
):
    new_name = payload.name.strip() or "Untitled"
    with db_session() as conn:
        existing = conn.execute(
            "SELECT id FROM people WHERE id = ? AND user_id = ?",
            (person_id, user["id"]),
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Person not found.")
        conn.execute(
            "UPDATE people SET name = ? WHERE id = ? AND user_id = ?",
            (new_name, person_id, user["id"]),
        )
    return {"ok": True, "id": person_id, "name": new_name}


@app.delete("/api/people/{person_id}")
def delete_person(person_id: int, user: dict[str, Any] = Depends(require_user)):
    with db_session() as conn:
        row = conn.execute(
            "SELECT avatar_path FROM people WHERE id = ? AND user_id = ?",
            (person_id, user["id"]),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Person not found.")
        avatar = FACES_DIR / row["avatar_path"]
        if avatar.exists():
            try:
                avatar.unlink()
            except OSError:
                pass
        conn.execute("DELETE FROM people WHERE id = ? AND user_id = ?", (person_id, user["id"]))
    return {"ok": True}


# ---------------------------------------------------------------------------
# Ask Yaad Chat API
# ---------------------------------------------------------------------------

@app.get("/api/chat")
def get_chat(user: dict[str, Any] = Depends(require_user)):
    with db_session() as conn:
        rows = conn.execute(
            "SELECT id, role, content, sources_json, attachment_name, created_at FROM chat_messages WHERE user_id = ? ORDER BY id ASC",
            (user["id"],),
        ).fetchall()
    messages = []
    for r in rows:
        try:
            sources = json.loads(r["sources_json"] or "[]")
        except Exception:
            sources = []
        messages.append(
            {
                "id": int(r["id"]),
                "role": r["role"],
                "content": r["content"],
                "sources": sources,
                "attachment_name": r["attachment_name"],
                "created_at": r["created_at"],
            }
        )
    return {"messages": messages}


@app.delete("/api/chat")
def clear_chat(user: dict[str, Any] = Depends(require_user)):
    with db_session() as conn:
        conn.execute("DELETE FROM chat_messages WHERE user_id = ?", (user["id"],))
    return {"ok": True}


@app.post("/api/ask")
async def ask_yaad(
    question: str = Form(default=""),
    photo: UploadFile | None = File(default=None),
    user: dict[str, Any] = Depends(require_user),
):
    q = (question or "").strip()
    has_photo = photo is not None and bool(photo.filename)
    if not q and not has_photo:
        raise HTTPException(status_code=400, detail="Please enter a question or attach a photo.")
    if not q and has_photo:
        q = "What is in this photo, and do I have any matching saved memories?"

    attachment_bytes: bytes | None = None
    attachment_mime: str | None = None
    attachment_name: str | None = None
    if has_photo and photo is not None:
        attachment_bytes = await photo.read()
        if len(attachment_bytes) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="Attached photo is too large (max 50 MB).")
        attachment_mime = photo.content_type or "image/jpeg"
        attachment_name = photo.filename

    all_memories = _get_all_user_memories(user["id"])
    if has_photo:
        # Include saved photos so Gemini Vision can visually compare them against the attached photo
        retrieved = [m for m in all_memories if m["category"] == "photo"][:12]
        if not retrieved:
            retrieved = search_memories(q, all_memories, top_k=6)
    else:
        retrieved = search_memories(q, all_memories, top_k=8)

    candidate_images: list[tuple[int, bytes, str]] = []
    if has_photo and attachment_bytes:
        from app.gemini_service import _resize_image_bytes

        for idx, mem in enumerate(retrieved, start=1):
            if mem.get("category") != "photo" or not mem.get("file_url"):
                continue
            # file_url format: /media/uploads/{owner_id}/{filename}
            rel_part = mem["file_url"].removeprefix("/media/uploads/")
            photo_path = (UPLOADS_DIR / rel_part).resolve()
            if photo_path.exists() and str(photo_path).startswith(str(UPLOADS_DIR.resolve())):
                try:
                    thumb_bytes, _ = _resize_image_bytes(photo_path.read_bytes(), max_dim=448, quality=76)
                    candidate_images.append((idx, thumb_bytes, mem["title"]))
                except Exception as exc:
                    logger.warning("Could not build thumbnail for memory %s: %s", mem["id"], exc)

    answer_text, engine_used = answer_question(
        question=q,
        retrieved_memories=retrieved,
        attachment_bytes=attachment_bytes,
        attachment_mime=attachment_mime,
        candidate_images=candidate_images or None,
    )

    sources = [
        {
            "id": mem["id"],
            "title": mem["title"],
            "category": mem["category"],
            "file_url": mem["file_url"],
            "source_url": mem["source_url"],
            "summary": (mem.get("summary") or "")[:140],
        }
        for mem in retrieved
    ]

    with db_session() as conn:
        u_cur = conn.execute(
            "INSERT INTO chat_messages (user_id, role, content, sources_json, attachment_name) VALUES (?, 'user', ?, '[]', ?)",
            (user["id"], q, attachment_name),
        )
        user_msg_id = int(u_cur.lastrowid)
        a_cur = conn.execute(
            "INSERT INTO chat_messages (user_id, role, content, sources_json) VALUES (?, 'assistant', ?, ?)",
            (user["id"], answer_text, json.dumps(sources)),
        )
        assistant_msg_id = int(a_cur.lastrowid)

    return {
        "user_message": {
            "id": user_msg_id,
            "role": "user",
            "content": q,
            "attachment_name": attachment_name,
        },
        "assistant_message": {
            "id": assistant_msg_id,
            "role": "assistant",
            "content": answer_text,
            "sources": sources,
            "engine": engine_used,
        },
    }
