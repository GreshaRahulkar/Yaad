from __future__ import annotations

import re
from typing import Any

from rank_bm25 import BM25Okapi

# Keeps Latin letters/digits and Devanagari characters for Hindi/Hinglish search
TOKEN_RE = re.compile(r"[a-zA-Z0-9\u0900-\u097F]+")

STOP_WORDS = {
    "the", "a", "an", "is", "are", "was", "were", "what", "when", "where", "who",
    "how", "why", "did", "do", "does", "to", "of", "in", "on", "at", "for", "from",
    "with", "about", "me", "my", "i", "you", "your", "it", "this", "that", "and", "or",
    "hai", "tha", "thi", "the", "kya", "kab", "kahan", "kaun", "ka", "ki", "ke", "mein",
}


def tokenize(text: str) -> list[str]:
    tokens = [t.lower() for t in TOKEN_RE.findall(text or "")]
    filtered = [t for t in tokens if len(t) > 1 and t not in STOP_WORDS]
    return filtered or tokens


def search_memories(query: str, memories: list[dict[str, Any]], top_k: int = 6) -> list[dict[str, Any]]:
    if not memories:
        return []
    q_tokens = tokenize(query)
    if not q_tokens:
        return memories[:top_k]

    corpus: list[list[str]] = []
    for mem in memories:
        people_str = " ".join(mem.get("people_names", []))
        combined = " ".join(
            [
                str(mem.get("title", "")),
                str(mem.get("title", "")),  # slight boost for title
                str(mem.get("category", "")),
                str(mem.get("tags", "")),
                str(mem.get("summary", "")),
                str(mem.get("content", "")),
                str(mem.get("source_url") or ""),
                people_str,
            ]
        )
        corpus.append(tokenize(combined))

    bm25 = BM25Okapi(corpus)
    scores = bm25.get_scores(q_tokens)

    q_lower = query.lower()
    scored_pairs: list[tuple[float, dict[str, Any]]] = []
    for mem, raw_score in zip(memories, scores):
        bonus = 0.0
        title_l = str(mem.get("title", "")).lower()
        tags_l = str(mem.get("tags", "")).lower()
        if any(tok in title_l for tok in q_tokens):
            bonus += 0.6
        if any(tok in tags_l for tok in q_tokens):
            bonus += 0.35
        if any(tok in q_lower for tok in ["photo", "pic", "image", "selfie", "photo"]) and mem.get("category") == "photo":
            bonus += 0.25
        if any(tok in q_lower for tok in ["pdf", "timetable", "document", "exam"]) and mem.get("category") == "pdf":
            bonus += 0.25
        if any(tok in q_lower for tok in ["voice", "audio", "recording"]) and mem.get("category") == "voice":
            bonus += 0.25
        if any(tok in q_lower for tok in ["link", "url", "website", "article"]) and mem.get("category") == "link":
            bonus += 0.25

        total = float(raw_score) + bonus
        if total > 0:
            scored_pairs.append((total, mem))

    scored_pairs.sort(key=lambda item: item[0], reverse=True)
    if not scored_pairs:
        return []
    return [mem for _, mem in scored_pairs[:top_k]]
