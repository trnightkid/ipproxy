"""
Proxy Pool - Async Proxy Validator
Tests proxies concurrently, measures latency, determines anonymity & country.
"""
import asyncio
import time
import aiohttp
from aiohttp_socks import ProxyConnector

from config import VALIDATE_TIMEOUT, VALIDATE_CONCURRENCY, TEST_URL, TEST_URL_FALLBACK


async def _validate_one(proxy: dict, semaphore: asyncio.Semaphore) -> dict:
    """Validate a single proxy. Returns result dict."""
    async with semaphore:
        # ProxyConnector supports http://, socks4://, socks5://
        # HTTPS proxies use HTTP CONNECT, so convert to http://
        proto = proxy['protocol']
        if proto in ('https', 'http'):
            proto = 'http'
        proxy_url = f"{proto}://{proxy['ip']}:{proxy['port']}"
        start = time.time()

        try:
            connector = ProxyConnector.from_url(proxy_url, rdns=True)
            async with aiohttp.ClientSession(connector=connector) as session:
                result = await _try_url(session, TEST_URL, start, proxy)
                if result["status"] == "alive":
                    return result
                # Fallback to secondary test URL
                result = await _try_url(session, TEST_URL_FALLBACK, start, proxy)
                return result
        except Exception:
            pass

        return {"status": "dead", "latency": 0, "country": None,
                "country_code": None, "anonymity": None}


async def _try_url(session: aiohttp.ClientSession, url: str, start: float, proxy: dict) -> dict:
    """Try a single test URL through the proxy."""
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=VALIDATE_TIMEOUT)) as resp:
            if resp.status != 200:
                return {"status": "dead", "latency": 0, "country": None,
                        "country_code": None, "anonymity": None}
            latency = int((time.time() - start) * 1000)
            text = await resp.text()
            return _parse_result(text, latency, proxy)
    except Exception:
        return {"status": "dead", "latency": 0, "country": None,
                "country_code": None, "anonymity": None}


def _parse_result(text: str, latency: int, proxy: dict) -> dict:
    """Parse test URL response to extract country, anonymity."""
    import json

    country = None
    country_code = None
    anonymity = None

    try:
        data = json.loads(text)
    except Exception:
        # Plain text response (e.g. ipify without format=json)
        origin_ip = text.strip()
        if origin_ip:
            anonymity = "transparent" if origin_ip == proxy["ip"] else "anonymous"
        return {"status": "alive", "latency": latency, "country": country,
                "country_code": country_code, "anonymity": anonymity}

    # ip-api.com/json response
    if "status" in data and "query" in data:
        if data.get("status") == "success":
            country = data.get("country", "Unknown")
            country_code = data.get("countryCode", "")
            origin_ip = data.get("query", "")
            anonymity = "transparent" if origin_ip == proxy["ip"] else "anonymous"
            return {"status": "alive", "latency": latency, "country": country,
                    "country_code": country_code, "anonymity": anonymity}
        else:
            return {"status": "dead", "latency": 0, "country": None,
                    "country_code": None, "anonymity": None}

    # httpbin.org/ip response: {"origin": "1.2.3.4"}
    origin = data.get("origin", "")
    if origin:
        anonymity = "transparent" if origin == proxy["ip"] else "anonymous"
        return {"status": "alive", "latency": latency, "country": country,
                "country_code": country_code, "anonymity": anonymity}

    # ipify response: {"ip": "1.2.3.4"}
    ip = data.get("ip", "")
    if ip:
        anonymity = "transparent" if ip == proxy["ip"] else "anonymous"
        return {"status": "alive", "latency": latency, "country": country,
                "country_code": country_code, "anonymity": anonymity}

    return {"status": "alive", "latency": latency, "country": country,
            "country_code": country_code, "anonymity": anonymity}


async def validate_proxies(proxies: list[dict]) -> list[tuple[dict, dict]]:
    """
    Validate a batch of proxies concurrently.
    Returns list of (proxy, result) tuples.
    """
    if not proxies:
        return []

    semaphore = asyncio.Semaphore(VALIDATE_CONCURRENCY)
    tasks = [_validate_one(p, semaphore) for p in proxies]
    results = await asyncio.gather(*tasks)
    return list(zip(proxies, results))
