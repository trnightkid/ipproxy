"""
Proxy Pool - FastAPI Server
Provides REST API + serves the web dashboard.
"""
import os
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse

from config import SERVER_HOST, SERVER_PORT
from database import (
    init_db,
    get_proxies,
    get_stats,
    get_best_proxy,
    get_random_proxy,
    get_countries,
    get_current_proxy,
    set_current_proxy,
    clear_current_proxy,
    count_proxies,
    count_alive,
)
from pool_manager import PoolManager

pool_mgr = PoolManager()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    await pool_mgr.start()
    print(f"[server] Proxy Pool running at http://127.0.0.1:{SERVER_PORT}")
    yield
    await pool_mgr.stop()


app = FastAPI(title="Proxy Pool", lifespan=lifespan)


# ── Dashboard ─────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def dashboard():
    html_path = os.path.join(os.path.dirname(__file__), "index.html")
    return FileResponse(html_path)


# ── API: Stats ────────────────────────────────────────────────

@app.get("/api/stats")
async def api_stats():
    return {
        **get_stats(),
        "pool": pool_mgr.status(),
    }


# ── API: Proxy List ───────────────────────────────────────────

@app.get("/api/proxies")
async def api_proxies(
    status: str = Query(None),
    protocol: str = Query(None),
    country: str = Query(None),
    anonymity: str = Query(None),
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    sort: str = Query("latency"),
):
    return get_proxies(status, protocol, country, anonymity, limit, offset, sort)


# ── API: Best / Random Proxy ──────────────────────────────────

@app.get("/api/best")
async def api_best(protocol: str = Query(None), country: str = Query(None)):
    proxy = get_best_proxy(protocol, country)
    if proxy:
        return proxy
    return JSONResponse({"error": "No available proxy"}, status_code=404)


@app.get("/api/random")
async def api_random(protocol: str = Query(None), country: str = Query(None)):
    proxy = get_random_proxy(protocol, country)
    if proxy:
        return proxy
    return JSONResponse({"error": "No available proxy"}, status_code=404)


# ── API: Countries ────────────────────────────────────────────

@app.get("/api/countries")
async def api_countries():
    """List all countries with alive proxy counts."""
    return get_countries()


# ── API: Refresh ──────────────────────────────────────────────

@app.post("/api/refresh")
async def api_refresh():
    """Trigger an immediate crawl + validate cycle."""
    crawled = await pool_mgr.crawl_now()
    # Give validation a moment to pick up new proxies
    await asyncio.sleep(1)
    validated = await pool_mgr.validate_now()
    return {
        "crawled": crawled,
        "validated": validated,
        "alive": count_alive(),
        "total": count_proxies(),
    }


# ── API: Connect / Disconnect ─────────────────────────────────

@app.post("/api/connect")
async def api_connect(protocol: str = Query("http"), country: str = Query(None)):
    """Get the best proxy and mark it as the current system proxy."""
    proxy = get_best_proxy(protocol, country)
    if not proxy and not country:
        # Try any protocol
        proxy = get_best_proxy()
    if not proxy:
        msg = "No alive proxy available."
        if country:
            msg += f" No alive proxy from country '{country}'."
        msg += " Try refreshing the pool."
        return JSONResponse({"error": msg}, status_code=503)
    set_current_proxy(proxy)
    return {
        "connected": True,
        "proxy": proxy,
        "instructions": _proxy_instructions(proxy),
    }


@app.post("/api/disconnect")
async def api_disconnect():
    clear_current_proxy()
    return {"connected": False}


@app.get("/api/current")
async def api_current():
    proxy = get_current_proxy()
    if proxy:
        return {"connected": True, "proxy": proxy}
    return {"connected": False}


def _proxy_instructions(proxy: dict) -> dict:
    """Generate shell commands for setting the proxy."""
    addr = f"{proxy['ip']}:{proxy['port']}"
    return {
        "bash": f'export HTTP_PROXY="http://{addr}" HTTPS_PROXY="http://{addr}" ALL_PROXY="{proxy["protocol"]}://{addr}"',
        "cmd": f'set HTTP_PROXY=http://{addr}&set HTTPS_PROXY=http://{addr}',
        "powershell": f'$env:HTTP_PROXY="http://{addr}"; $env:HTTPS_PROXY="http://{addr}"',
        "system": f"System proxy set to {addr}",
    }


# ── Entrypoint ────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "server:app",
        host=SERVER_HOST,
        port=SERVER_PORT,
        reload=False,
        log_level="info",
    )
