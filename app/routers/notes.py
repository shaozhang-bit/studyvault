"""Notes CRUD and search, stored in SQLite."""
from typing import Annotated, Literal

from fastapi import APIRouter, Query, status

from .. import services
from ..deps import DB, CurrentUser
from ..errors import NotFoundError
from ..schemas import NoteCreate, NoteOut, SearchHit, Stats

router = APIRouter(prefix="/notes", tags=["notes"])


@router.post("", response_model=NoteOut, status_code=status.HTTP_201_CREATED)
def create_note(note: NoteCreate, user: CurrentUser, conn: DB) -> dict:
    return services.create_note(conn, user["id"], note.title, note.body, note.tags)


@router.get("", response_model=list[NoteOut])
def list_notes(
    user: CurrentUser,
    conn: DB,
    sort: Literal["newest", "oldest", "title"] = "newest",
) -> list[dict]:
    return services.list_notes(conn, user["id"], sort)


@router.get("/search", response_model=list[SearchHit])
def search(
    user: CurrentUser,
    conn: DB,
    q: Annotated[str, Query(min_length=2, max_length=50)],
    limit: Annotated[int, Query(ge=1, le=20)] = 5,
) -> list[dict]:
    return services.search_notes(conn, user["id"], q, limit)


@router.get("/stats", response_model=Stats)
def stats(user: CurrentUser, conn: DB) -> dict:
    return services.user_stats(conn, user["id"])


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(note_id: int, user: CurrentUser, conn: DB) -> None:
    cur = conn.execute("DELETE FROM notes WHERE id = ? AND owner_id = ?", (note_id, user["id"]))
    conn.commit()
    if cur.rowcount == 0:
        raise NotFoundError(f"Note {note_id} not found")