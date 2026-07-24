"""
Proxy Pool - Async Proxy Crawler
Crawls free proxy lists from multiple sources concurrently.
"""
import re
import asyncio
import aiohttp

from config import PROXY_SOURCES, CRAWLER_TIMEOUT, CRAWLER_PROXY

IP_PORT_RE = re.compile(r"(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}):(\d{2,5})")


async def _fetch_source(session: aiohttp.ClientSession, source: dict) -> list[dict]:
    """Fetch and parse a single proxy source."""
    try:
        kwargs = {"timeout": aiohttp.ClientTimeout(total=CRAWLER_TIMEOUT)}
        # Use crawler proxy if configured (bypass GFW)
        if CRAWLER_PROXY:
            kwargs["proxy"] = CRAWLER_PROXY

        async with session.get(source["url"], **kwargs) as resp:
            if resp.status != 200:
                return []
            if source["format"] == "json":
                data = await resp.json(content_type=None)
                return _parse_json(data, source["name"])
            else:
                text = await resp.text()
                return _parse_text(text, source["protocol"], source["name"])
    except Exception as e:
        print(f"  [crawler] {source['name']}: {e}")
        return []


def _parse_text(text: str, protocol: str, source_name: str) -> list[dict]:
    proxies = []
    for m in IP_PORT_RE.finditer(text):
        ip = m.group(1)
        port = int(m.group(2))
        if 1 <= port <= 65535:
            proxies.append({
                "ip": ip,
                "port": port,
                "protocol": protocol,
                "source": source_name,
                "country": "Unknown",
                "country_code": "",
                "anonymity": "unknown",
            })
    return proxies


def _parse_json(data: dict, source_name: str) -> list[dict]:
    proxies = []
    if source_name == "geonode":
        items = data.get("data", [])
        for item in items:
            ip = item.get("ip")
            port_raw = item.get("port")
            if not ip or not port_raw:
                continue
            try:
                port = int(port_raw)
            except (ValueError, TypeError):
                continue
            protos = item.get("protocols", [])
            protocol = protos[0] if isinstance(protos, list) and protos else "http"
            country = item.get("country", "Unknown")
            country_code = item.get("countryCode", "")
            anonymity = item.get("anonymityLevel", "unknown")
            proxies.append({
                "ip": ip,
                "port": port,
                "protocol": protocol,
                "source": source_name,
                "country": country,
                "country_code": country_code,
                "anonymity": anonymity,
            })
    return proxies


async def crawl_all() -> list[dict]:
    """Crawl all configured proxy sources concurrently. Returns deduplicated list."""
    connector = aiohttp.TCPConnector(limit=20, ssl=False)
    async with aiohttp.ClientSession(connector=connector) as session:
        tasks = [_fetch_source(session, src) for src in PROXY_SOURCES]
        results = await asyncio.gather(*tasks)

    all_proxies = []
    for r in results:
        all_proxies.extend(r)

    # Deduplicate by (ip, port, protocol)
    seen = set()
    unique = []
    for p in all_proxies:
        key = (p["ip"], p["port"], p["protocol"])
        if key not in seen:
            seen.add(key)
            unique.append(p)

    return unique
