"""Business logic that does not depend on FastAPI.

Keeping it framework-free means the same functions serve both the REST API
and the MCP server (app/mcp_server.py), and can be unit-tested directly.
"""
import sqlite3
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from . import config

# Names and Bindings demo: a module-level (global) name with static lifetime.
# It keeps its value across calls for as long as the process runs.
_search_count = 0


def row_to_note(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "title": row["title"],
        "body": row["body"],
        "tags": [t for t in row["tags"].split(",") if t],
        "created_at": row["created_at"],
    }


def create_note(conn: sqlite3.Connection, owner_id: int, title: str, body: str, tags: list[str]) -> dict:
    cur = conn.execute(
        "INSERT INTO notes (owner_id, title, body, tags) VALUES (?, ?, ?, ?)",
        (owner_id, title, body, ",".join(tags)),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM notes WHERE id = ?", (cur.lastrowid,)).fetchone()
    return row_to_note(row)


def list_notes(conn: sqlite3.Connection, owner_id: int, sort: str = "newest") -> list[dict]:
    # Control Structures demo: `match` (Python 3.10+) as a multi-way selector.
    match sort:
        case "newest":
            order = "created_at DESC, id DESC"
        case "oldest":
            order = "created_at ASC, id ASC"
        case "title":
            order = "title COLLATE NOCASE ASC"
        case _:
            raise ValueError(f"unknown sort order: {sort!r}")
    rows = conn.execute(f"SELECT * FROM notes WHERE owner_id = ? ORDER BY {order}", (owner_id,))
    return [row_to_note(r) for r in rows]


def relevance_score(title: str, body: str, query: str, age_days: float) -> float:
    """Expressions and Assignment demo (Topic 2.2).

    score = (2 * title_hits + body_hits + 3 * exact_bonus) / (1 + age_days ** 0.5)

    Precedence: ** binds tighter than *, which binds tighter than + ; the
    parentheses force the additions to happen before the division.
    Type conversion: `in` returns a bool; `int(bool)` gives 0 or 1. Mixing int
    and float in `/` always produces a float (true division), even 4 / 2 == 2.0.
    """
    q = query.lower()
    words = q.split()
    title_hits = sum(word in title.lower() for word in words)   # bools summed -> int
    body_hits = body.lower().count(q)
    exact_bonus = int(q == title.lower())                     # explicit bool -> int
    score = (2 * title_hits + body_hits + 3 * exact_bonus) / (1 + age_days ** 0.5)
    return round(score, 3)


def search_notes(conn: sqlite3.Connection, owner_id: int, query: str, limit: int = 5) -> list[dict]:
    global _search_count  # without this line, `+=` would raise UnboundLocalError
    _search_count += 1

    now = datetime.now(timezone.utc)
    hits: list[dict] = []
    for row in conn.execute("SELECT * FROM notes WHERE owner_id = ?", (owner_id,)):  # loop
        created = datetime.fromisoformat(row["created_at"]).replace(tzinfo=timezone.utc)
        age_days = (now - created).total_seconds() / 86_400
        score = relevance_score(row["title"], row["body"], query, age_days)
        if score <= 0:  # selection
            continue
        hits.append({"note": row_to_note(row), "score": score})
    hits.sort(key=lambda h: h["score"], reverse=True)
    return hits[:limit]


def search_count() -> int:
    return _search_count


def check_upload_name(filename: str | None) -> str:
    """Control Structures demo: if / elif / else selection. Returns the extension."""
    if not filename:
        raise ValueError("file has no name")
    elif "/" in filename or "\\" in filename or filename.startswith("."):
        raise ValueError("file name must not contain a path")
    ext = Path(filename).suffix.lower()
    if ext not in config.ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(config.ALLOWED_EXTENSIONS))
        raise ValueError(f"'{ext or 'no extension'}' is not allowed (allowed: {allowed})")
    else:
        return ext


def user_stats(conn: sqlite3.Connection, owner_id: int) -> dict:
    notes = conn.execute("SELECT tags FROM notes WHERE owner_id = ?", (owner_id,)).fetchall()
    file_row = conn.execute(
        "SELECT COUNT(*) AS n, COALESCE(SUM(size_bytes), 0) AS total FROM files WHERE owner_id = ?",
        (owner_id,),
    ).fetchone()
    tag_counts = Counter(t for n in notes for t in n["tags"].split(",") if t)
    return {
        "notes": len(notes),
        "files": file_row["n"],
        "total_upload_kb": round(file_row["total"] / 1024, 1),
        "top_tags": [tag for tag, _ in tag_counts.most_common(3)],
    }