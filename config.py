"""
Proxy Pool - Configuration
"""
import os

# === Server ===
SERVER_HOST = "0.0.0.0"
SERVER_PORT = 8899

# === Database ===
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "proxy_pool.db")

# === Crawler ===
CRAWL_INTERVAL = 300        # seconds between crawl cycles
CRAWLER_TIMEOUT = 15        # timeout for fetching source pages
CRAWLER_PROXY = os.environ.get("CRAWLER_PROXY", "")  # e.g. "http://127.0.0.1:7890" to bypass GFW

# === Validator ===
VALIDATE_INTERVAL = 120     # seconds between validation cycles
VALIDATE_TIMEOUT = 8        # timeout per proxy check
VALIDATE_CONCURRENCY = 150  # simultaneous validation tasks
TEST_URL = "http://ip-api.com/json"  # returns {status, country, countryCode, query, ...}
TEST_URL_FALLBACK = "http://httpbin.org/ip"

# === Pool ===
MAX_PROXY_AGE = 1800        # remove dead proxies older than 30 min
MAX_FAIL_COUNT = 3          # remove proxy after 3 consecutive failures
MIN_POOL_SIZE = 20          # warn if alive pool drops below this

# === Proxy Sources ===
PROXY_SOURCES = [
    {
        "name": "proxyscrape-http",
        "url": "https://api.proxyscrape.com/v2/?request=getproxies&protocol=http&timeout=10000&country=all&ssl=all&anonymity=all",
        "format": "text",
        "protocol": "http",
    },
    {
        "name": "proxyscrape-socks4",
        "url": "https://api.proxyscrape.com/v2/?request=getproxies&protocol=socks4&timeout=10000&country=all",
        "format": "text",
        "protocol": "socks4",
    },
    {
        "name": "proxyscrape-socks5",
        "url": "https://api.proxyscrape.com/v2/?request=getproxies&protocol=socks5&timeout=10000&country=all",
        "format": "text",
        "protocol": "socks5",
    },
    {
        "name": "geonode",
        "url": "https://proxylist.geonode.com/api/proxy-list?limit=500&page=1&sort_by=lastChecked&sort_type=desc",
        "format": "json",
        "protocol": "auto",
    },
    {
        "name": "proxy-list-http",
        "url": "https://www.proxy-list.download/api/v1/get?type=http",
        "format": "text",
        "protocol": "http",
    },
    {
        "name": "proxy-list-https",
        "url": "https://www.proxy-list.download/api/v1/get?type=https",
        "format": "text",
        "protocol": "https",
    },
    {
        "name": "proxy-list-socks4",
        "url": "https://www.proxy-list.download/api/v1/get?type=socks4",
        "format": "text",
        "protocol": "socks4",
    },
    {
        "name": "proxy-list-socks5",
        "url": "https://www.proxy-list.download/api/v1/get?type=socks5",
        "format": "text",
        "protocol": "socks5",
    },
    {
        "name": "free-proxy-list",
        "url": "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt",
        "format": "text",
        "protocol": "http",
    },
    {
        "name": "free-proxy-socks4",
        "url": "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/socks4.txt",
        "format": "text",
        "protocol": "socks4",
    },
    {
        "name": "free-proxy-socks5",
        "url": "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/socks5.txt",
        "format": "text",
        "protocol": "socks5",
    },
    {
        "name": "clarketm-http",
        "url": "https://raw.githubusercontent.com/clarketm/proxy-list/master/proxy-list-raw.txt",
        "format": "text",
        "protocol": "http",
    },
]
