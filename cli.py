"""
Proxy Pool - CLI Tool
One-click proxy connection for local terminal.

Usage:
    python cli.py on                    # Connect to best proxy
    python cli.py on socks5             # Connect to best SOCKS5 proxy
    python cli.py on -c US              # Connect to best US proxy
    python cli.py on socks5 -c JP       # Connect to best SOCKS5 from Japan
    python cli.py off                   # Disconnect proxy
    python cli.py status                # Show current proxy status
    python cli.py list                  # List available proxies
    python cli.py list -c US            # List US proxies
    python cli.py list socks5 -c DE 50  # List 50 German SOCKS5 proxies
    python cli.py switch                # Switch to another proxy
    python cli.py switch -c GB          # Switch to a UK proxy
    python cli.py best                  # Show best proxy info
    python cli.py best -c US            # Show best US proxy
    python cli.py countries             # List available countries
    python cli.py config URL            # Set server URL
"""
import sys
import os
import json
import urllib.request
import urllib.error
import urllib.parse
import platform
import io

# Fix Windows console encoding for unicode symbols
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

# ── Server URL: config file > env var > default ──
_CLI_DIR = os.path.dirname(os.path.abspath(__file__))
_CONFIG_FILE = os.path.join(_CLI_DIR, "cli_config.json")


def _load_server():
    """Load server URL from config file, then env var, then default."""
    if os.path.exists(_CONFIG_FILE):
        try:
            with open(_CONFIG_FILE, "r") as f:
                return json.load(f).get("server", "")
        except Exception:
            pass
    env = os.environ.get("PROXY_POOL_SERVER", "")
    if env:
        return env
    return "http://127.0.0.1:8899"


def _save_server(url):
    with open(_CONFIG_FILE, "w") as f:
        json.dump({"server": url}, f, indent=2)
    print(f"{C.GREEN}✓ 服务器地址已保存: {url}{C.R}")
    print(f"  配置文件: {_CONFIG_FILE}")


SERVER = _load_server()

# ── Colors ────────────────────────────────────────────────────
class C:
    R = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    PURPLE = "\033[95m"
    CYAN = "\033[96m"


# ── Flag Parsing ──────────────────────────────────────────────

def _parse_args(args):
    """Parse args list: extract protocol, country flag, limit.
    Returns (protocol, country, limit, remaining).
    """
    protocol = None
    country = None
    limit = None
    remaining = []

    i = 0
    while i < len(args):
        arg = args[i]
        if arg in ("-c", "--country"):
            if i + 1 < len(args):
                country = args[i + 1]
                i += 2
                continue
        elif arg in ("-l", "--limit"):
            if i + 1 < len(args):
                try:
                    limit = int(args[i + 1])
                except ValueError:
                    pass
                i += 2
                continue
        elif arg in ("http", "https", "socks4", "socks5"):
            protocol = arg
        else:
            # Could be a numeric limit
            try:
                limit = int(arg)
            except ValueError:
                remaining.append(arg)
        i += 1

    return protocol, country, limit, remaining


# ── API Helpers ───────────────────────────────────────────────

def _api(path: str, method: str = "GET") -> dict:
    url = f"{SERVER}{path}"
    req = urllib.request.Request(url, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read())
    except urllib.error.URLError:
        print(f"{C.RED}✗ 无法连接到代理池服务器 ({SERVER}){C.R}")
        print(f"  请检查服务器是否运行，或用 {C.CYAN}python cli.py config URL{C.R} 设置地址")
        sys.exit(1)
    except Exception as e:
        print(f"{C.RED}✗ 请求失败: {e}{C.R}")
        sys.exit(1)


# ── Windows Proxy Setting ─────────────────────────────────────

def _set_system_proxy_win(ip: str, port: int, protocol: str = "http"):
    """Set Windows system proxy. SOCKS proxies need special registry format."""
    try:
        import winreg
        import ctypes

        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
            0, winreg.KEY_SET_VALUE,
        )

        if protocol in ("socks4", "socks5"):
            # Windows system proxy supports SOCKS via socks= prefix
            proxy_str = f"socks={ip}:{port}"
            # Also set http for fallback (some apps ignore socks=)
            winreg.SetValueEx(key, "ProxyServer", 0, winreg.REG_SZ, proxy_str)
        else:
            # HTTP/HTTPS proxy
            winreg.SetValueEx(key, "ProxyServer", 0, winreg.REG_SZ, f"{ip}:{port}")

        winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(key, "ProxyOverride", 0, winreg.REG_SZ, "<local>;localhost;127.*")
        winreg.CloseKey(key)

        INTERNET_OPTION_SETTINGS_CHANGED = 39
        INTERNET_OPTION_REFRESH = 37
        ctypes.windll.wininet.InternetSetOptionW(0, INTERNET_OPTION_SETTINGS_CHANGED, 0, 0)
        ctypes.windll.wininet.InternetSetOptionW(0, INTERNET_OPTION_REFRESH, 0, 0)
        return True
    except Exception as e:
        print(f"{C.YELLOW}⚠ 系统代理设置失败: {e}{C.R}")
        return False


def _clear_system_proxy_win():
    try:
        import winreg
        import ctypes

        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
            0, winreg.KEY_SET_VALUE,
        )
        winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, 0)
        winreg.CloseKey(key)

        ctypes.windll.wininet.InternetSetOptionW(0, 39, 0, 0)
        ctypes.windll.wininet.InternetSetOptionW(0, 37, 0, 0)
        return True
    except Exception as e:
        print(f"{C.YELLOW}⚠ 系统代理清除失败: {e}{C.R}")
        return False


def _set_env_vars(ip: str, port: int, protocol: str):
    addr = f"{ip}:{port}"
    if platform.system() == "Windows":
        os.system(f'setx HTTP_PROXY "http://{addr}" >nul 2>&1')
        os.system(f'setx HTTPS_PROXY "http://{addr}" >nul 2>&1')
        os.system(f'setx ALL_PROXY "{protocol}://{addr}" >nul 2>&1')


def _clear_env_vars():
    if platform.system() == "Windows":
        os.system('setx HTTP_PROXY "" >nul 2>&1')
        os.system('setx HTTPS_PROXY "" >nul 2>&1')
        os.system('setx ALL_PROXY "" >nul 2>&1')


# ── Proxy Verification ────────────────────────────────────────

def _verify_proxy(ip: str, port: int, protocol: str, timeout: int = 10):
    """Actually test the proxy by making an HTTP request through it.
    Returns (success, external_ip, country, error_msg).
    """
    import urllib.request

    proxy_addr = f"{ip}:{port}"
    if protocol in ("socks4", "socks5"):
        # urllib doesn't support SOCKS natively, use http for the test URL
        # but we can't route through socks without PySocks
        # Fall back to just testing HTTP proxy
        proxy_handler = urllib.request.ProxyHandler({
            "http": f"http://{proxy_addr}",
            "https": f"http://{proxy_addr}",
        })
    else:
        proxy_handler = urllib.request.ProxyHandler({
            "http": f"http://{proxy_addr}",
            "https": f"http://{proxy_addr}",
        })

    opener = urllib.request.build_opener(proxy_handler)
    try:
        req = urllib.request.Request(
            "http://ip-api.com/json/?fields=status,country,countryCode,query",
            headers={"User-Agent": "Mozilla/5.0"},
        )
        with opener.open(req, timeout=timeout) as resp:
            import json as _json
            data = _json.loads(resp.read())
            if data.get("status") == "success":
                return True, data.get("query", ""), data.get("country", ""), ""
            return False, "", "", f"API returned: {data}"
    except Exception as e:
        return False, "", "", str(e)


def _get_real_ip():
    """Get current external IP without proxy (bypass any proxy settings)."""
    try:
        # Force direct connection, ignore HTTP_PROXY etc.
        no_proxy_handler = urllib.request.ProxyHandler({})
        opener = urllib.request.build_opener(no_proxy_handler)
        req = urllib.request.Request(
            "http://ip-api.com/json/?fields=status,country,countryCode,query",
            headers={"User-Agent": "Mozilla/5.0"},
        )
        with opener.open(req, timeout=8) as resp:
            import json as _json
            data = _json.loads(resp.read())
            if data.get("status") == "success":
                return data.get("query", "?"), data.get("country", "?"), data.get("countryCode", "?")
    except Exception:
        pass
    return "?", "?", "?"


# ── Commands ──────────────────────────────────────────────────

def cmd_on(protocol=None, country=None):
    """Connect to the best available proxy."""
    params = []
    if protocol:
        params.append(f"protocol={protocol}")
    if country:
        params.append(f"country={urllib.parse.quote(country)}")
    query = "&".join(params)
    path = f"/api/connect?{query}" if query else "/api/connect"
    data = _api(path, method="POST")

    if "error" in data:
        print(f"{C.RED}✗ {data['error']}{C.R}")
        return

    proxy = data["proxy"]
    ip = proxy["ip"]
    port = proxy["port"]
    proto = proxy["protocol"]
    latency = proxy.get("latency", 0)
    country_name = proxy.get("country", "Unknown")

    print(f"{C.GREEN}{C.BOLD}✓ 代理已分配{C.R}")
    print(f"  {C.DIM}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━{C.R}")
    print(f"  {C.CYAN}地址{C.R}      {proto}://{ip}:{port}")
    print(f"  {C.CYAN}延迟{C.R}      {latency}ms")
    print(f"  {C.CYAN}国家{C.R}      {country_name}")
    print(f"  {C.CYAN}匿名性{C.R}    {proxy.get('anonymity', 'unknown')}")
    print(f"  {C.DIM}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━{C.R}")

    # ── Step 1: Get real IP before proxy ──
    print(f"\n  {C.CYAN}[1/3]{C.R} 检测当前 IP...")
    real_ip, real_country, real_code = _get_real_ip()
    print(f"       当前 IP: {real_ip} ({real_country})")

    # ── Step 2: Verify proxy actually works ──
    print(f"  {C.CYAN}[2/3]{C.R} 验证代理连通性...")
    ok, proxy_ip, proxy_country, err = _verify_proxy(ip, port, proto)

    if not ok:
        print(f"       {C.RED}✗ 代理无法连通: {err[:80]}{C.R}")
        print(f"       {C.YELLOW}该代理可能已失效，正在尝试切换...{C.R}")
        # Auto-retry with a different proxy
        import time
        time.sleep(1)
        # Try again without the dead proxy
        data2 = _api(path, method="POST")
        if "error" not in data2:
            proxy2 = data2["proxy"]
            ip2, port2, proto2 = proxy2["ip"], proxy2["port"], proxy2["protocol"]
            print(f"       {C.CYAN}尝试新代理: {proto2}://{ip2}:{port2}{C.R}")
            ok2, proxy_ip2, proxy_country2, err2 = _verify_proxy(ip2, port2, proto2)
            if ok2:
                ip, port, proto = ip2, port2, proto2
                proxy_ip, proxy_country = proxy_ip2, proxy_country2
                ok = True
                print(f"       {C.GREEN}✓ 新代理验证成功{C.R}")
            else:
                print(f"       {C.RED}✗ 新代理也失败了: {err2[:80]}{C.R}")
                print(f"       {C.YELLOW}建议: 运行 python cli.py switch 重试{C.R}")
                return
        else:
            print(f"       {C.RED}没有更多可用代理{C.R}")
            return
    else:
        print(f"       {C.GREEN}✓ 代理验证成功{C.R}")
        print(f"       代理出口 IP: {proxy_ip} ({proxy_country})")

    if proxy_ip == real_ip:
        print(f"\n  {C.RED}⚠ 警告: 代理出口 IP 与真实 IP 相同!{C.R}")
        print(f"  {C.YELLOW}代理可能未生效，请尝试其他代理: python cli.py switch{C.R}")

    # ── Step 3: Apply proxy settings ──
    print(f"  {C.CYAN}[3/3]{C.R} 设置系统代理...")

    if platform.system() == "Windows":
        if _set_system_proxy_win(ip, port, proto):
            print(f"       {C.GREEN}✓ Windows 系统代理已设置{C.R}")
            print(f"       {C.DIM}(浏览器会自动生效, 可能需要刷新页面){C.R}")

        # Set env vars for future terminals
        _set_env_vars(ip, port, proto)

        # Show correct Windows cmd commands for CURRENT terminal
        print(f"\n  {C.YELLOW}{'━'*48}{C.R}")
        print(f"  {C.BOLD}要让当前 CMD 窗口立即生效, 复制执行:{C.R}")
        print(f"  {C.YELLOW}{'━'*48}{C.R}")
        print(f"\n  {C.PURPLE}set HTTP_PROXY=http://{ip}:{port}{C.R}")
        print(f"  {C.PURPLE}set HTTPS_PROXY=http://{ip}:{port}{C.R}")
        if proto in ("socks4", "socks5"):
            print(f"  {C.PURPLE}set ALL_PROXY={proto}://{ip}:{port}{C.R}")
        else:
            print(f"  {C.PURPLE}set ALL_PROXY=http://{ip}:{port}{C.R}")
        print(f"\n  {C.DIM}验证当前终端 IP: curl ip-api.com/json{C.R}")
        print(f"  {C.DIM}PowerShell 用 $env:HTTP_PROXY 而非 set{C.R}")
        print(f"  {C.DIM}浏览器直接刷新即可 (已设系统代理){C.R}")
    else:
        print(f"\n  {C.YELLOW}当前终端立即生效 (复制执行):{C.R}")
        print(f"  {C.PURPLE}export HTTP_PROXY=\"http://{ip}:{port}\" HTTPS_PROXY=\"http://{ip}:{port}\" ALL_PROXY=\"{proto}://{ip}:{port}\"{C.R}")

    print(f"\n  {C.GREEN}✓ 完成! 代理: {proxy_ip} ({proxy_country}){C.R}")
    print(f"  {C.DIM}断开: python cli.py off{C.R}")


def cmd_off():
    """Disconnect proxy."""
    _api("/api/disconnect", method="POST")

    if platform.system() == "Windows":
        _clear_system_proxy_win()
        _clear_env_vars()

    print(f"{C.GREEN}{C.BOLD}✓ 代理已断开{C.R}")
    print(f"  系统代理和环境变量已清除")
    if platform.system() == "Windows":
        print(f"\n  {C.YELLOW}当前 CMD 窗口清除 (复制执行):{C.R}")
        print(f"  {C.PURPLE}set HTTP_PROXY={C.R}")
        print(f"  {C.PURPLE}set HTTPS_PROXY={C.R}")
        print(f"  {C.PURPLE}set ALL_PROXY={C.R}")
        print(f"\n  {C.DIM}验证: curl ip-api.com/json{C.R}")


def cmd_status():
    """Show current proxy status."""
    data = _api("/api/current")
    stats = _api("/api/stats")

    print(f"\n{C.BOLD}{'━'*40}{C.R}")
    print(f"{C.BOLD}  代理池状态{C.R}")
    print(f"{C.BOLD}{'━'*40}{C.R}")

    if data.get("connected"):
        p = data["proxy"]
        print(f"  {C.GREEN}● 已连接{C.R}  {p['protocol']}://{p['ip']}:{p['port']}")
        print(f"  延迟: {p.get('latency', '?')}ms  国家: {p.get('country', '?')}")
    else:
        print(f"  {C.DIM}○ 未连接{C.R}")

    print(f"\n  {C.CYAN}代理池:{C.R}")
    print(f"    总数: {stats['total']}  存活: {C.GREEN}{stats['alive']}{C.R}  "
          f"失效: {C.RED}{stats['dead']}{C.R}  待检: {C.YELLOW}{stats['unchecked']}{C.R}")
    print(f"    平均延迟: {stats['avg_latency']}ms  最低延迟: {stats['min_latency']}ms")

    # Show top countries
    countries = stats.get("by_country", [])
    if countries:
        top5 = ", ".join(f"{c['name']}({c['count']})" for c in countries[:5])
        print(f"    热门国家: {top5}")

    pool = stats.get("pool", {})
    if pool:
        import time
        lc = pool.get("last_crawl", 0)
        lv = pool.get("last_validate", 0)
        now = time.time()
        lc_s = f"{int(now - lc)}s ago" if lc else "never"
        lv_s = f"{int(now - lv)}s ago" if lv else "never"
        print(f"\n  {C.CYAN}后台任务:{C.R}")
        print(f"    状态: {'运行中' if pool.get('running') else '已停止'}")
        print(f"    上次爬取: {lc_s} ({pool.get('last_crawl_count', 0)} 个)")
        print(f"    上次验证: {lv_s} ({pool.get('last_validate_count', 0)} 个, 存活 {pool.get('last_validate_alive', 0)})")
    print()


def cmd_list(protocol=None, country=None, limit=20):
    """List available proxies."""
    params = ["status=alive", f"limit={limit}", "sort=latency"]
    if protocol:
        params.append(f"protocol={protocol}")
    if country:
        params.append(f"country={urllib.parse.quote(country)}")
    path = "/api/proxies?" + "&".join(params)
    proxies = _api(path)

    if not proxies:
        print(f"{C.YELLOW}⚠ 没有可用的代理{C.R}", end="")
        if country:
            print(f" (国家: {country})")
        else:
            print()
        return

    print(f"\n{C.BOLD}  {'协议':<8} {'地址':<24} {'延迟':>6}  {'国家':<16} {'匿名':<12} {'来源':<16}{C.R}")
    print(f"  {'─'*82}")
    for p in proxies:
        addr = f"{p['ip']}:{p['port']}"
        latency = f"{p['latency']}ms"
        country_name = p.get("country", "?")[:14]
        anon = p.get("anonymity", "?")
        source = p.get("source", "?")[:14]
        lat_color = C.GREEN if p["latency"] < 500 else (C.YELLOW if p["latency"] < 1500 else C.RED)
        print(f"  {p['protocol']:<8} {addr:<24} {lat_color}{latency:>6}{C.R}  "
              f"{country_name:<16} {anon:<12} {source:<16}")
    print(f"\n  {C.DIM}共 {len(proxies)} 条 (按延迟排序){C.R}\n")


def cmd_switch(protocol=None, country=None):
    """Switch to a different proxy."""
    label = ""
    if country:
        label = f" ({country})"
    elif protocol:
        label = f" ({protocol})"
    print(f"{C.CYAN}⟳ 切换代理{label}...{C.R}")
    cmd_off()
    import time
    time.sleep(0.5)
    cmd_on(protocol, country)


def cmd_best(protocol=None, country=None):
    """Show the best proxy without connecting."""
    params = []
    if protocol:
        params.append(f"protocol={protocol}")
    if country:
        params.append(f"country={urllib.parse.quote(country)}")
    query = "&".join(params)
    path = f"/api/best?{query}" if query else "/api/best"
    data = _api(path)
    if "error" in data:
        print(f"{C.YELLOW}⚠ {data['error']}{C.R}")
        if country:
            print(f"  筛选条件: 国家={country}" + (f", 协议={protocol}" if protocol else ""))
        return
    print(f"\n{C.GREEN}{C.BOLD}★ 最佳代理{C.R}")
    if country or protocol:
        filters = []
        if country:
            filters.append(f"国家={country}")
        if protocol:
            filters.append(f"协议={protocol}")
        print(f"  {C.DIM}筛选: {' / '.join(filters)}{C.R}")
    print(f"  {data['protocol']}://{data['ip']}:{data['port']}")
    print(f"  延迟: {data['latency']}ms")
    print(f"  国家: {data.get('country', '?')} ({data.get('country_code', '?')})")
    print(f"  匿名: {data.get('anonymity', '?')}")
    print(f"  成功: {data.get('success_count', 0)} 次\n")


def cmd_test():
    """Test if the proxy is actually working by checking current external IP."""
    print(f"\n{C.BOLD}  代理连通性测试{C.R}")
    print(f"  {'━'*44}")

    # Get current status from server
    data = _api("/api/current")
    if not data.get("connected"):
        print(f"  {C.YELLOW}⚠ 当前未连接代理{C.R}")
        # Show real IP
        print(f"\n  {C.CYAN}检测真实 IP...{C.R}")
        ip, country, code = _get_real_ip()
        print(f"  当前 IP: {ip} ({country})")
        print(f"  {C.DIM}连接代理: python cli.py on{C.R}\n")
        return

    p = data["proxy"]
    ip, port, proto = p["ip"], p["port"], p["protocol"]
    print(f"  {C.CYAN}已连接代理:{C.R} {proto}://{ip}:{port}")

    # Step 1: Real IP
    print(f"\n  {C.CYAN}[1/2]{C.R} 检测真实 IP...")
    real_ip, real_country, _ = _get_real_ip()
    print(f"       真实 IP: {real_ip} ({real_country})")

    # Step 2: Proxy IP
    print(f"  {C.CYAN}[2/2]{C.R} 通过代理检测出口 IP...")
    ok, proxy_ip, proxy_country, err = _verify_proxy(ip, port, proto)

    if ok:
        print(f"       代理出口 IP: {proxy_ip} ({proxy_country})")
        if proxy_ip == real_ip:
            print(f"\n  {C.RED}✗ 代理未生效!{C.R}")
            print(f"  {C.YELLOW}出口 IP 与真实 IP 相同, 代理可能已失效{C.R}")
            print(f"  {C.DIM}建议: python cli.py switch{C.R}")
        else:
            print(f"\n  {C.GREEN}✓ 代理工作正常!{C.R}")
            print(f"  {C.GREEN}✓ IP 已变更: {real_ip} → {proxy_ip}{C.R}")
            print(f"  {C.GREEN}✓ 地区: {real_country} → {proxy_country}{C.R}")
    else:
        print(f"\n  {C.RED}✗ 代理无法连通: {err[:80]}{C.R}")
        print(f"  {C.YELLOW}该代理已失效, 建议切换: python cli.py switch{C.R}")
    print()


def cmd_countries():
    """List all available countries with alive proxy counts."""
    countries = _api("/api/countries")
    if not countries:
        print(f"{C.YELLOW}⚠ 暂无可用国家数据{C.R}")
        return

    print(f"\n{C.BOLD}  {'代码':<6} {'国家':<24} {'数量':>6}{C.R}")
    print(f"  {'─'*40}")
    for c in countries:
        code = c.get("code", "??")
        name = c.get("name", "Unknown")[:22]
        count = c.get("count", 0)
        count_color = C.GREEN if count >= 10 else (C.YELLOW if count >= 3 else C.DIM)
        print(f"  {code:<6} {name:<24} {count_color}{count:>6}{C.R}")
    print(f"\n  {C.DIM}共 {len(countries)} 个国家, {sum(c['count'] for c in countries)} 个存活代理{C.R}")
    print(f"  {C.DIM}使用: python cli.py on -c US  (按国家代码筛选){C.R}\n")


def cmd_config(url=None):
    """Show or set the server URL."""
    if url:
        if not url.startswith("http"):
            url = f"http://{url}"
        _save_server(url)
        print(f"  {C.DIM}当前终端可设置环境变量临时覆盖:{C.R}")
        print(f"  {C.PURPLE}set PROXY_POOL_SERVER={url}{C.R}")
    else:
        print(f"\n  {C.CYAN}当前服务器:{C.R} {SERVER}")
        print(f"  {C.DIM}配置文件: {_CONFIG_FILE}{C.R}")
        print(f"  {C.DIM}修改: python cli.py config http://your-vps:8899{C.R}\n")


# ── Main ──────────────────────────────────────────────────────

def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help", "help"):
        print(f"""
{C.BOLD}{C.CYAN}╔══════════════════════════════════════╗
║       Proxy Pool CLI Tool             ║
║       一键代理连接工具                ║
╚══════════════════════════════════════╝{C.R}

{C.BOLD}用法:{C.R}
  {C.GREEN}python cli.py on{C.R}                    连接最佳代理
  {C.GREEN}python cli.py on socks5{C.R}             连接最佳 SOCKS5 代理
  {C.GREEN}python cli.py on -c US{C.R}              连接最佳美国代理
  {C.GREEN}python cli.py on socks5 -c JP{C.R}       连接日本 SOCKS5 代理
  {C.GREEN}python cli.py off{C.R}                   断开代理
  {C.GREEN}python cli.py status{C.R}                查看状态
  {C.GREEN}python cli.py list{C.R}                  列出可用代理
  {C.GREEN}python cli.py list -c US{C.R}            列出美国代理
  {C.GREEN}python cli.py list socks5 -c DE 50{C.R}  列出50个德国SOCKS5代理
  {C.GREEN}python cli.py switch{C.R}                切换到另一个代理
  {C.GREEN}python cli.py switch -c GB{C.R}          切换到英国代理
  {C.GREEN}python cli.py best{C.R}                  查看最佳代理
  {C.GREEN}python cli.py best -c US{C.R}            查看最佳美国代理
  {C.GREEN}python cli.py test{C.R}                  测试代理是否生效
  {C.GREEN}python cli.py countries{C.R}             列出可用国家
  {C.GREEN}python cli.py config URL{C.R}            设置服务器地址

{C.BOLD}选项:{C.R}
  {C.CYAN}-c, --country CODE{C.R}   按国家代码筛选 (如 US, JP, DE, GB)
  {C.CYAN}-l, --limit N{C.R}        列表数量 (默认 20)
  {C.PURPLE}protocol{C.R}              协议: http / https / socks4 / socks5

{C.BOLD}环境变量:{C.R}
  PROXY_POOL_SERVER  服务器地址 (默认 http://127.0.0.1:8899)
""")
        return

    cmd = args[0].lower()
    rest = args[1:]

    if cmd == "on":
        proto, country, _, _ = _parse_args(rest)
        cmd_on(proto, country)
    elif cmd == "off":
        cmd_off()
    elif cmd in ("status", "st"):
        cmd_status()
    elif cmd in ("list", "ls"):
        proto, country, limit, _ = _parse_args(rest)
        cmd_list(proto, country, limit or 20)
    elif cmd == "switch":
        proto, country, _, _ = _parse_args(rest)
        cmd_switch(proto, country)
    elif cmd == "best":
        proto, country, _, _ = _parse_args(rest)
        cmd_best(proto, country)
    elif cmd in ("countries", "country", "cs"):
        cmd_countries()
    elif cmd == "test":
        cmd_test()
    elif cmd == "config":
        cmd_config(rest[0] if rest else None)
    else:
        print(f"{C.RED}未知命令: {cmd}{C.R}")
        print(f"运行 {C.CYAN}python cli.py help{C.R} 查看帮助")


if __name__ == "__main__":
    main()
