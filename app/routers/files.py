"""File uploading and downloading."""
import uuid

from fastapi import APIRouter, BackgroundTasks, UploadFile, status
from fastapi.responses import FileResponse

from .. import config, services
from ..deps import DB, CurrentUser
from ..errors import FileRejectedError, NotFoundError, logger
from ..schemas import FileOut

router = APIRouter(prefix="/files", tags=["files"])


def log_upload(username: str, name: str, size: int) -> None:
    """Runs after the response is sent (FastAPI BackgroundTasks)."""
    logger.info("user=%s uploaded %s (%d bytes)", username, name, size)


@router.post("", response_model=FileOut, status_code=status.HTTP_201_CREATED)
async def upload_file(upload: UploadFile, user: CurrentUser, conn: DB, background: BackgroundTasks) -> dict:
    try:
        ext = services.check_upload_name(upload.filename)
    except ValueError as exc:
        raise FileRejectedError(str(exc)) from None

    stored_name = f"{uuid.uuid4().hex}{ext}"
    target = config.UPLOAD_DIR / stored_name
    size = 0
    ok = False
    try:  # Control Structures demo: exception handling with try / except / finally
        with target.open("wb") as out:
            while chunk := await upload.read(config.CHUNK_SIZE):  # loop + walrus assignment
                size += len(chunk)
                if size > config.MAX_UPLOAD_BYTES:
                    raise FileRejectedError(f"File is larger than {config.MAX_UPLOAD_MB} MB")
                out.write(chunk)
        if size == 0:
            raise FileRejectedError("File is empty")
        ok = True
    finally:
        await upload.close()
        if not ok:  # remove the half-written file on any failure
            target.unlink(missing_ok=True)

    cur = conn.execute(
        "INSERT INTO files (owner_id, original_name, stored_name, size_bytes) VALUES (?, ?, ?, ?)",
        (user["id"], upload.filename, stored_name, size),
    )
    conn.commit()
    background.add_task(log_upload, user["username"], upload.filename, size)
    row = conn.execute("SELECT * FROM files WHERE id = ?", (cur.lastrowid,)).fetchone()
    return dict(row)


@router.get("", response_model=list[FileOut])
def list_files(user: CurrentUser, conn: DB) -> list[dict]:
    rows = conn.execute("SELECT * FROM files WHERE owner_id = ? ORDER BY id DESC", (user["id"],))
    return [dict(r) for r in rows]


@router.get("/{file_id}")
def download_file(file_id: int, user: CurrentUser, conn: DB) -> FileResponse:
    row = conn.execute(
        "SELECT * FROM files WHERE id = ? AND owner_id = ?", (file_id, user["id"])
    ).fetchone()
    if row is None:
        raise NotFoundError(f"File {file_id} not found")
    return FileResponse(config.UPLOAD_DIR / row["stored_name"], filename=row["original_name"])