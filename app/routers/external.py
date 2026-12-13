"""Asynchronous requests: run several slow I/O jobs at the same time.

`async def` + `await` lets one server process handle other requests while it
waits for the network. `asyncio.gather` starts several waits concurrently, so
the total time is roughly the slowest job, not the sum of all jobs.
"""
import asyncio
import time

import httpx2 as httpx  # httpx2 is installed with mcp 2.x; same API as httpx
from fastapi import APIRouter, HTTPException, Query

router = APIRouter(prefix="/async", tags=["asynchronous requests"])

PUBLIC_APIS = {
    "fastapi_github": "https://api.github.com/repos/fastapi/fastapi",
    "mcp_github": "https://api.github.com/repos/modelcontextprotocol/python-sdk",
    "fastapi_pypi": "https://pypi.org/pypi/fastapi/json",
}


async def fake_io(name: str, seconds: float) -> dict:
    await asyncio.sleep(seconds)  # stands in for a database or network wait
    return {"job": name, "seconds": seconds}


@router.get("/demo")
async def concurrency_demo(mode: str = Query("concurrent", pattern="^(concurrent|sequential)$")) -> dict:
    """Offline demo: three 1-second jobs. Concurrent ~1 s, sequential ~3 s."""
    jobs = [("db", 1.0), ("email", 1.0), ("report", 1.0)]
    start = time.perf_counter()
    if mode == "concurrent":
        results = await asyncio.gather(*(fake_io(n, s) for n, s in jobs))
    else:
        results = [await fake_io(n, s) for n, s in jobs]
    return {"mode": mode, "elapsed_seconds": round(time.perf_counter() - start, 2), "results": results}


async def fetch_json(client: httpx.AsyncClient, name: str, url: str) -> tuple[str, dict]:
    try:
        response = await client.get(url)
        response.raise_for_status()
        return name, response.json()
    except (httpx.HTTPError, ValueError) as exc:  # network failure, bad status, bad JSON
        return name, {"error": type(exc).__name__}


@router.get("/project-stats")
async def project_stats() -> dict:
    """Live popularity numbers fetched from three public APIs at once."""
    start = time.perf_counter()
    async with httpx.AsyncClient(timeout=5.0, headers={"User-Agent": "studyvault-demo"}) as client:
        pairs = await asyncio.gather(*(fetch_json(client, n, u) for n, u in PUBLIC_APIS.items()))
    data = dict(pairs)
    if all("error" in v for v in data.values()):
        raise HTTPException(502, "All upstream APIs failed")
    return {
        "elapsed_seconds": round(time.perf_counter() - start, 2),
        "fastapi_stars": data["fastapi_github"].get("stargazers_count"),
        "mcp_python_sdk_stars": data["mcp_github"].get("stargazers_count"),
        "fastapi_latest_version": data["fastapi_pypi"].get("info", {}).get("version"),
    }