"""Tests that need only the standard library, PyJWT and mcp (no FastAPI)."""
import os
import sqlite3
import tempfile

os.environ.setdefault("DATABASE_PATH", tempfile.mktemp(suffix=".db"))
os.environ.setdefault("UPLOAD_DIR", tempfile.mkdtemp())

import jwt
import pytest

from app import config, database, security, services


@pytest.fixture()
def conn():
    path = tempfile.mktemp(suffix=".db")
    database.init_db(path)
    c = database.connect(path)
    c.execute("INSERT INTO users (username, password_hash) VALUES ('alice', 'x')")
    c.commit()
    yield c
    c.close()


def test_password_hash_roundtrip():
    stored = security.hash_password("correct horse")
    assert security.verify_password("correct horse", stored)
    assert not security.verify_password("wrong", stored)
    assert not security.verify_password("x", "malformed")


def test_jwt_roundtrip_and_tamper():
    token = security.create_access_token("alice")
    assert security.decode_access_token(token) == "alice"
    with pytest.raises(jwt.InvalidTokenError):
        security.decode_access_token(token[:-2] + "xx")


def test_expired_token_rejected():
    token = security.create_access_token("alice", expires_minutes=-1)
    with pytest.raises(jwt.ExpiredSignatureError):
        security.decode_access_token(token)


def test_relevance_score_expression():
    # exact title match: (2*1 + 2 + 3*1) / (1 + 4 ** 0.5) = 7 / 3
    assert services.relevance_score("Recursion", "recursion and recursion", "recursion", 4) == pytest.approx(2.333, abs=1e-3)
    # no exact match:    (2*1 + 2 + 3*0) / (1 + 4 ** 0.5) = 4 / 3
    assert services.relevance_score("Recursion intro", "recursion and recursion", "recursion", 4) == pytest.approx(1.333, abs=1e-3)
    assert services.relevance_score("abc", "def", "zzz", 0) == 0.0
    assert isinstance(services.relevance_score("a", "a", "a", 0), float)


def test_notes_create_list_search(conn):
    services.create_note(conn, 1, "B recursion", "recursion basics", ["python", "cs"])
    services.create_note(conn, 1, "A loops", "for and while", ["python"])
    titles = [n["title"] for n in services.list_notes(conn, 1, "title")]
    assert titles == ["A loops", "B recursion"]
    hits = services.search_notes(conn, 1, "recursion")
    assert len(hits) == 1 and hits[0]["note"]["title"] == "B recursion"
    assert services.search_count() >= 1
    with pytest.raises(ValueError):
        services.list_notes(conn, 1, "random")


def test_stats(conn):
    services.create_note(conn, 1, "t", "b", ["python", "cs"])
    services.create_note(conn, 1, "t2", "b", ["python"])
    conn.execute("INSERT INTO files (owner_id, original_name, stored_name, size_bytes) VALUES (1,'a.txt','x',2048)")
    stats = services.user_stats(conn, 1)
    assert stats == {"notes": 2, "files": 1, "total_upload_kb": 2.0, "top_tags": ["python", "cs"]}


@pytest.mark.parametrize("name, ok", [("a.txt", True), ("A.PDF", True), ("x.exe", False),
                                       ("../etc/passwd", False), ("", False), (".env", False)])
def test_check_upload_name(name, ok):
    if ok:
        assert services.check_upload_name(name) in config.ALLOWED_EXTENSIONS
    else:
        with pytest.raises(ValueError):
            services.check_upload_name(name)


def test_foreign_key_enforced(conn):
    with pytest.raises(sqlite3.IntegrityError):
        services.create_note(conn, 999, "t", "b", [])


def test_mcp_tools_registered():
    import anyio
    from app.mcp_server import mcp

    tools = anyio.run(mcp.list_tools)
    assert {t.name for t in tools} >= {"search_notes", "list_notes", "add_note", "get_stats"}