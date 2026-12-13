"""End-to-end API tests with FastAPI's TestClient (needs fastapi + httpx installed)."""
import os
import tempfile

os.environ.setdefault("DATABASE_PATH", tempfile.mktemp(suffix=".db"))
os.environ.setdefault("UPLOAD_DIR", tempfile.mkdtemp())

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app, raise_server_exceptions=False) as c:  # runs the lifespan
        yield c


@pytest.fixture(scope="module")
def auth(client):
    client.post("/auth/register", json={"username": "tester", "password": "secret~+removed"})
    r = client.post("/auth/token", data={"username": "tester", "password": "secret~+removed"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_register_duplicate_and_validation(client, auth):
    assert client.post("/auth/register", json={"username": "tester", "password": "secret~+removed"}).status_code == 409
    r = client.post("/auth/register", json={"username": "x", "password": "short"})
    assert r.status_code == 422 and r.json()["error"] == "ValidationError"


def test_wrong_password_and_bad_token(client, auth):
    assert client.post("/auth/token", data={"username": "tester", "password": "nope"}).status_code == 401
    assert client.get("/auth/me", headers={"Authorization": "Bearer bad"}).status_code == 401
    assert client.get("/auth/me", headers=auth).json()["username"] == "tester"


def test_notes_flow(client, auth):
    r = client.post("/notes", headers=auth, json={"title": "Recursion", "body": "base case", "tags": ["CS", " cs "]})
    assert r.status_code == 201 and r.json()["tags"] == ["cs"]
    note_id = r.json()["id"]
    assert client.get("/notes?sort=title", headers=auth).status_code == 200
    assert client.get("/notes?sort=bogus", headers=auth).status_code == 422
    hits = client.get("/notes/search?q=recursion", headers=auth).json()
    assert hits[0]["note"]["id"] == note_id
    assert client.delete(f"/notes/{note_id}", headers=auth).status_code == 204
    r = client.delete(f"/notes/{note_id}", headers=auth)
    assert r.status_code == 404 and r.json()["error"] == "NotFoundError"


def test_upload(client, auth):
    r = client.post("/files", headers=auth, files={"upload": ("hello.txt", b"hello world", "text/plain")})
    assert r.status_code == 201 and r.json()["size_bytes"] == 11
    assert client.get(f"/files/{r.json()['id']}", headers=auth).content == b"hello world"
    assert client.post("/files", headers=auth, files={"upload": ("bad.exe", b"x", "application/octet-stream")}).status_code == 422
    assert client.post("/files", headers=auth, files={"upload": ("empty.txt", b"", "text/plain")}).status_code == 422


def test_async_demo(client):
    concurrent = client.get("/async/demo?mode=concurrent").json()["elapsed_seconds"]
    assert concurrent < 2.0


def test_unhandled_error_is_hidden(client):
    r = client.get("/boom")
    assert r.status_code == 500 and r.json()["detail"] == "Something went wrong."


def test_mcp_requires_token(client):
    assert client.post("/mcp/", json={}).status_code == 401