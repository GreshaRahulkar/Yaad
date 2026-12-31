<<<<<<< HEAD
# Yaad.

Personal AI memory vault inspired by Yaad — save **notes, screenshots/photos, PDFs, voice notes, videos & links**, group people across photos automatically, and ask questions in English, Hindi, or Hinglish using **Gemini API** + **BM25 search**.

Includes a full **authentication page** (`/auth`) with per-account private vaults, salted PBKDF2-SHA256 password hashing, and `HttpOnly` session cookies.

## Project Structure

- `app/main.py` — FastAPI server, auth, memories, people/face grouping, Ask Yaad endpoints
- `app/auth.py` — Password hashing and session cookie management
- `app/db.py` — SQLite schema (`data/yaad.db`)
- `app/gemini_service.py` — Gemini API integration (multimodal OCR/audio/text indexing + Q&A with BM25 fallback)
- `app/search.py` — BM25 keyword search (English, Hindi & Hinglish aware)
- `app/faces.py` — OpenCV Haar-cascade face detection & histogram-based people clustering
- `app/ingestion.py` — File classification, PDF extraction, and URL metadata extraction
- `static/` — Responsive dark/light UI (`index.html`, `auth.html`, `styles.css`, `app.js`, `auth.js`)
- `.env` — Holds `GEMINI_API_KEY` (server-side only, never sent to the browser)

## Run Locally

```powershell
# From d:\Yaad__
C:\Users\Gresha\AppData\Local\Python\bin\python.exe -m uvicorn app.main:app --reload --port 8000
```

Open **http://localhost:8000** in your browser — you will be redirected to `/auth` to create an account or sign in.

## Features

- **Authentication**: Sign in / Create account with email & password, per-user data isolation, and Sign out.
- **Theme toggle**: Warm obsidian dark mode (default) and warm cream light mode.
- **Smart capture**: Paste a note or link, or drag & drop a photo, PDF, video, or voice note (`Ctrl+Enter` to save).
- **Gemini indexing**: Automatically extracts OCR text from photos, transcribes voice notes, and generates summaries/tags. Falls back gracefully to local BM25 if Gemini is offline or unavailable.
- **People grouping**: Click **Scan photos** to detect and group faces into circular avatars. Click an avatar to filter photos; double-click the label (`Untitled`) to rename a person.
- **Ask Yaad**: Ask in English, Hindi, or Hinglish and optionally attach a photo with `+`. Every answer includes clickable source memory chips.
=======
# Yaad
This is self-made project
>>>>>>> 8dce0a39e68697a38484a122c6860211d0101d57
