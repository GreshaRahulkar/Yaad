from __future__ import annotations

import logging
import mimetypes
import re
from pathlib import Path

from pypdf import PdfReader

logger = logging.getLogger(__name__)

URL_RE = re.compile(r"^https?://\S+$", re.IGNORECASE)

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".heic"}
VIDEO_EXTS = {".mp4", ".webm", ".mov", ".mkv", ".avi", ".m4v"}
AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".ogg", ".opus", ".aac", ".flac", ".webm"}
PDF_EXTS = {".pdf"}


def is_url(text: str) -> bool:
    return bool(URL_RE.match((text or "").strip()))


def classify_upload(filename: str, mime_type: str | None) -> str:
    ext = Path(filename or "").suffix.lower()
    mime = (mime_type or mimetypes.guess_type(filename or "")[0] or "").lower()

    if ext in PDF_EXTS or mime == "application/pdf":
        return "pdf"
    if ext in IMAGE_EXTS or mime.startswith("image/"):
        return "photo"
    if mime.startswith("audio/") or (ext in AUDIO_EXTS and not mime.startswith("video/")):
        return "voice"
    if ext in VIDEO_EXTS or mime.startswith("video/"):
        return "video"
    return "note"


def extract_pdf_text(pdf_path: Path, max_chars: int = 12000) -> str:
    try:
        reader = PdfReader(str(pdf_path))
        chunks: list[str] = []
        total = 0
        for page in reader.pages:
            text = (page.extract_text() or "").strip()
            if text:
                chunks.append(text)
                total += len(text)
                if total >= max_chars:
                    break
        return "\n\n".join(chunks)[:max_chars]
    except Exception as exc:
        logger.warning("Failed to extract PDF text from %s: %s", pdf_path, exc)
        return ""


def fetch_url_content(url: str) -> tuple[str, str]:
    """Fetch web page title and clean extracted text for a saved link."""
    try:
        import trafilatura

        downloaded = trafilatura.fetch_url(url)
        if not downloaded:
            return url, ""
        text = trafilatura.extract(downloaded, include_comments=False, include_tables=True) or ""
        meta = trafilatura.extract_metadata(downloaded)
        title = meta.title if meta and meta.title else url
        return title.strip(), text.strip()[:10000]
    except Exception as exc:
        logger.warning("Link fetch failed for %s: %s", url, exc)
        return url, ""


def guess_title_from_text(text: str, fallback: str = "Quick note") -> str:
    cleaned = " ".join((text or "").strip().split())
    if not cleaned:
        return fallback
    return cleaned[:60] + ("…" if len(cleaned) > 60 else "")
