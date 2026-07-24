"""
Proxy Pool - Pool Manager
Background tasks for crawling, validating, and cleaning up proxies.
"""
import asyncio
import time

from crawler import crawl_all
from validator import validate_proxies
from database import (
    add_proxy,
    update_proxy_result,
    cleanup_dead_proxies,
    get_proxies_to_validate,
    count_proxies,
    count_alive,
)
from config import (
    CRAWL_INTERVAL,
    VALIDATE_INTERVAL,
    MAX_PROXY_AGE,
    MAX_FAIL_COUNT,
)


class PoolManager:
    """Manages the rolling proxy pool with background asyncio tasks."""

    def __init__(self):
        self.running = False
        self._tasks: list[asyncio.Task] = []
        self.last_crawl = 0
        self.last_validate = 0
        self.last_crawl_count = 0
        self.last_validate_count = 0
        self.last_validate_alive = 0
        self._crawl_lock = asyncio.Lock()
        self._validate_lock = asyncio.Lock()

    async def start(self):
        if self.running:
            return
        self.running = True
        self._tasks = [
            asyncio.create_task(self._crawl_loop()),
            asyncio.create_task(self._validate_loop()),
            asyncio.create_task(self._cleanup_loop()),
        ]
        print("[pool] Background tasks started")

    async def stop(self):
        self.running = False
        for t in self._tasks:
            t.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
        print("[pool] Background tasks stopped")

    # ── Background Loops ──────────────────────────────────────────

    async def _crawl_loop(self):
        # Initial crawl immediately
        await self._do_crawl()
        while self.running:
            await asyncio.sleep(CRAWL_INTERVAL)
            if not self.running:
                break
            await self._do_crawl()

    async def _validate_loop(self):
        while self.running:
            await asyncio.sleep(5)  # small delay after crawl starts
            if not self.running:
                break
            await self._do_validate()

    async def _cleanup_loop(self):
        while self.running:
            await asyncio.sleep(60)
            try:
                cleanup_dead_proxies(MAX_FAIL_COUNT, MAX_PROXY_AGE)
            except Exception as e:
                print(f"[pool] cleanup error: {e}")

    # ── Actions ───────────────────────────────────────────────────

    async def _do_crawl(self):
        async with self._crawl_lock:
            try:
                print("[pool] Crawling proxy sources...")
                proxies = await crawl_all()
                for p in proxies:
                    add_proxy(
                        ip=p["ip"],
                        port=p["port"],
                        protocol=p["protocol"],
                        source=p.get("source", ""),
                        country=p.get("country", "Unknown"),
                        country_code=p.get("country_code", ""),
                        anonymity=p.get("anonymity", "unknown"),
                    )
                self.last_crawl = time.time()
                self.last_crawl_count = len(proxies)
                print(f"[pool] Crawled {len(proxies)} unique proxies (pool total: {count_proxies()})")
            except Exception as e:
                print(f"[pool] crawl error: {e}")

    async def _do_validate(self):
        async with self._validate_lock:
            try:
                to_check = get_proxies_to_validate(limit=500)
                if not to_check:
                    return
                print(f"[pool] Validating {len(to_check)} proxies...")
                results = await validate_proxies(to_check)
                alive = 0
                for proxy, result in results:
                    update_proxy_result(
                        ip=proxy["ip"],
                        port=proxy["port"],
                        protocol=proxy["protocol"],
                        status=result["status"],
                        latency=result["latency"],
                        country=result.get("country"),
                        country_code=result.get("country_code"),
                        anonymity=result.get("anonymity"),
                    )
                    if result["status"] == "alive":
                        alive += 1
                self.last_validate = time.time()
                self.last_validate_count = len(to_check)
                self.last_validate_alive = alive
                print(f"[pool] Validated {len(to_check)}, alive={alive}, pool alive={count_alive()}")
            except Exception as e:
                print(f"[pool] validate error: {e}")

    async def crawl_now(self) -> int:
        """Trigger an immediate crawl (non-blocking from caller perspective)."""
        await self._do_crawl()
        return self.last_crawl_count

    async def validate_now(self) -> int:
        """Trigger an immediate validation cycle."""
        await self._do_validate()
        return self.last_validate_count

    def status(self) -> dict:
        return {
            "running": self.running,
            "pool_total": count_proxies(),
            "pool_alive": count_alive(),
            "last_crawl": self.last_crawl,
            "last_validate": self.last_validate,
            "last_crawl_count": self.last_crawl_count,
            "last_validate_count": self.last_validate_count,
            "last_validate_alive": self.last_validate_alive,
        }
