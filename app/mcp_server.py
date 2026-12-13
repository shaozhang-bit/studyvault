"""Model Context Protocol (MCP) server.

MCP is an open protocol that lets AI assistants (Claude, ChatGPT, IDE agents)
call *tools* and read *resources* exposed by an application. Here the same
notes database used by the REST API is exposed as MCP tools, so an AI client
can say "search my notes for recursion" and get real data back.

Transport: Streamable HTTP, mounted inside the FastAPI app at /mcp.
Security: every MCP request must carry the same JWT used by the REST API
(Authorization: Bearer <token>). The small ASGI wrapper `JWTGuard` checks it
and stores the username in a ContextVar that the tools read.
"""
import contextvars

import jwt
from mcp.server.mcpserver import MCPServer
from starlette.responses import JSONResponse

from . import database, services
from .security import decode_access_token

current_username: contextvars.ContextVar[str] = contextvars.ContextVar("current_username")

mcp = MCPServer(
    name="StudyVault",
    instructions="Tools to search, list and add the signed-in user's study notes.",
)


def _owner_id(conn) -> int:
    row = conn.execute("SELECT id FROM users WHERE username = ?", (current_username.get(),)).fetchone()
    if row is None:
        raise ValueError("user no longer exists")
    return row["id"]


@mcp.tool()
def search_notes(query: str, limit: int = 5) -> list[dict]:
    """Search the user's notes by keyword. Returns the best matches with a relevance score."""
    conn = database.connect()
    try:
        return services.search_notes(conn, _owner_id(conn), query, max(1, min(limit, 20)))
    finally:
        conn.close()


@mcp.tool()
def list_notes(sort: str = "newest") -> list[dict]:
    """List all of the user's notes. sort is 'newest', 'oldest' or 'title'."""
    conn = database.connect()
    try:
        return services.list_notes(conn, _owner_id(conn), sort)
    finally:
        conn.close()


@mcp.tool()
def add_note(title: str, body: str, tags: list[str] | None = None) -> dict:
    """Save a new note for the user."""
    if not title.strip() or not body.strip():
        raise ValueError("title and body must not be empty")
    conn = database.connect()
    try:
        clean = sorted({t.strip().lower() for t in (tags or []) if t.strip()})
        return services.create_note(conn, _owner_id(conn), title.strip(), body.strip(), clean)
    finally:
        conn.close()


@mcp.tool()
def get_stats() -> dict:
    """Count the user's notes and files and list their most used tags."""
    conn = database.connect()
    try:
        return services.user_stats(conn, _owner_id(conn))
    finally:
        conn.close()


@mcp.resource("studyvault://about", mime_type="text/plain")
def about() -> str:
    """A short description of this server."""
    return "StudyVault: a FastAPI notes and file app for TPL6213. Tools: search_notes, list_notes, add_note, get_stats."


class JWTGuard:
    """ASGI middleware: reject MCP requests without a valid StudyVault JWT."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = dict(scope.get("headers") or [])
        auth = headers.get(b"authorization", b"").decode()
        scheme, _, token = auth.partition(" ")
        try:
            if scheme.lower() != "bearer" or not token:
                raise jwt.InvalidTokenError("missing bearer token")
            username = decode_access_token(token)
        except jwt.InvalidTokenError as exc:
            response = JSONResponse({"error": "Unauthorized", "detail": str(exc)}, status_code=401)
            return await response(scope, receive, send)
        reset = current_username.set(username)
        try:
            await self.app(scope, receive, send)
        finally:
            current_username.reset(reset)


def build_mcp_asgi_app():
    """The Streamable-HTTP MCP app, served at the root of wherever it is mounted."""
    return JWTGuard(mcp.streamable_http_app(streamable_http_path="/", stateless_http=True, json_response=True))