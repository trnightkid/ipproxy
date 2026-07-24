"""
Proxy Pool - SQLite Database Layer
"""
import sqlite3
import time
from config import DB_PATH, VALIDATE_INTERVAL


def _connect():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    conn = _connect()
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS proxies (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            ip            TEXT    NOT NULL,
            port          INTEGER NOT NULL,
            protocol      TEXT    NOT NULL,
            country       TEXT    DEFAULT 'Unknown',
            country_code  TEXT    DEFAULT '',
            anonymity     TEXT    DEFAULT 'unknown',
            latency       INTEGER DEFAULT 0,
            status        TEXT    DEFAULT 'unchecked',
            source        TEXT    DEFAULT '',
            success_count INTEGER DEFAULT 0,
            fail_count    INTEGER DEFAULT 0,
            last_check    REAL    DEFAULT 0,
            created_at    REAL    DEFAULT 0,
            UNIQUE(ip, port, protocol)
        )
    """)
    c.execute("CREATE INDEX IF NOT EXISTS idx_status   ON proxies(status)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_protocol ON proxies(protocol)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_country  ON proxies(country_code)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_latency  ON proxies(latency)")
    conn.commit()
    conn.close()


def add_proxy(ip, port, protocol, source="", country="Unknown", country_code="", anonymity="unknown"):
    conn = _connect()
    try:
        conn.execute(
            """INSERT OR IGNORE INTO proxies
               (ip, port, protocol, source, country, country_code, anonymity, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (ip, port, protocol, source, country, country_code, anonymity, time.time()),
        )
        conn.commit()
    finally:
        conn.close()


def update_proxy_result(ip, port, protocol, status, latency=0, country=None, country_code=None, anonymity=None):
    conn = _connect()
    now = time.time()
    fields = ["status = ?", "last_check = ?", "latency = ?"]
    values = [status, now, latency]
    if status == "alive":
        fields.append("success_count = success_count + 1")
        fields.append("fail_count = 0")
    else:
        fields.append("fail_count = fail_count + 1")
    if country is not None:
        fields.append("country = ?")
        values.append(country)
    if country_code is not None:
        fields.append("country_code = ?")
        values.append(country_code)
    if anonymity is not None:
        fields.append("anonymity = ?")
        values.append(anonymity)
    values.extend([ip, port, protocol])
    conn.execute(
        f"UPDATE proxies SET {', '.join(fields)} WHERE ip=? AND port=? AND protocol=?",
        values,
    )
    conn.commit()
    conn.close()


def get_proxies(status=None, protocol=None, country=None, anonymity=None,
                limit=100, offset=0, sort="latency"):
    conn = _connect()
    q = "SELECT * FROM proxies WHERE 1=1"
    params = []
    if status:
        q += " AND status = ?"
        params.append(status)
    if protocol:
        q += " AND protocol = ?"
        params.append(protocol)
    if country:
        q += " AND country_code = ?"
        params.append(country)
    if anonymity:
        q += " AND anonymity = ?"
        params.append(anonymity)
    sort_map = {
        "latency": "latency ASC",
        "last_check": "last_check DESC",
        "success": "success_count DESC",
        "country": "country ASC",
    }
    q += f" ORDER BY {sort_map.get(sort, 'latency ASC')}, success_count DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])
    rows = conn.execute(q, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_best_proxy(protocol=None, country=None):
    conn = _connect()
    q = 'SELECT * FROM proxies WHERE status="alive" AND latency > 0'
    params = []
    if protocol:
        q += " AND protocol = ?"
        params.append(protocol)
    if country:
        # Support both country code (US) and name (United States)
        q += " AND (country_code = ? COLLATE NOCASE OR country = ? COLLATE NOCASE)"
        params.extend([country, country])
    q += " ORDER BY latency ASC, success_count DESC LIMIT 1"
    row = conn.execute(q, params).fetchone()
    conn.close()
    return dict(row) if row else None


def get_random_proxy(protocol=None, country=None):
    conn = _connect()
    q = 'SELECT * FROM proxies WHERE status="alive" AND latency > 0'
    params = []
    if protocol:
        q += " AND protocol = ?"
        params.append(protocol)
    if country:
        q += " AND (country_code = ? COLLATE NOCASE OR country = ? COLLATE NOCASE)"
        params.extend([country, country])
    q += " ORDER BY RANDOM() LIMIT 1"
    row = conn.execute(q, params).fetchone()
    conn.close()
    return dict(row) if row else None


def get_countries():
    """Return list of countries with alive proxy counts, sorted by count desc."""
    conn = _connect()
    rows = conn.execute(
        """SELECT country_code, country, COUNT(*) as cnt
           FROM proxies WHERE status="alive" AND country_code != ''
           GROUP BY country_code ORDER BY cnt DESC"""
    ).fetchall()
    conn.close()
    return [{"code": r["country_code"], "name": r["country"], "count": r["cnt"]} for r in rows]


def get_stats():
    conn = _connect()
    status_rows = conn.execute(
        "SELECT status, COUNT(*) as cnt FROM proxies GROUP BY status"
    ).fetchall()
    status_counts = {r["status"]: r["cnt"] for r in status_rows}

    proto_rows = conn.execute(
        'SELECT protocol, COUNT(*) as cnt FROM proxies WHERE status="alive" GROUP BY protocol'
    ).fetchall()
    protocol_counts = {r["protocol"]: r["cnt"] for r in proto_rows}

    country_rows = conn.execute(
        """SELECT country_code, country, COUNT(*) as cnt
           FROM proxies WHERE status="alive" AND country_code != ''
           GROUP BY country_code ORDER BY cnt DESC LIMIT 15"""
    ).fetchall()
    country_counts = [
        {"code": r["country_code"], "name": r["country"], "count": r["cnt"]}
        for r in country_rows
    ]

    anon_rows = conn.execute(
        'SELECT anonymity, COUNT(*) as cnt FROM proxies WHERE status="alive" GROUP BY anonymity'
    ).fetchall()
    anonymity_counts = {r["anonymity"]: r["cnt"] for r in anon_rows}

    avg = conn.execute(
        'SELECT AVG(latency) as v FROM proxies WHERE status="alive" AND latency > 0'
    ).fetchone()
    avg_latency = round(avg["v"]) if avg["v"] else 0

    fastest = conn.execute(
        'SELECT MIN(latency) as v FROM proxies WHERE status="alive" AND latency > 0'
    ).fetchone()
    min_latency = fastest["v"] if fastest["v"] else 0

    conn.close()
    return {
        "total": sum(status_counts.values()),
        "alive": status_counts.get("alive", 0),
        "dead": status_counts.get("dead", 0),
        "unchecked": status_counts.get("unchecked", 0),
        "by_protocol": protocol_counts,
        "by_country": country_counts,
        "by_anonymity": anonymity_counts,
        "avg_latency": avg_latency,
        "min_latency": min_latency,
    }


def cleanup_dead_proxies(max_fail=3, max_age=1800):
    conn = _connect()
    now = time.time()
    conn.execute("DELETE FROM proxies WHERE fail_count >= ?", (max_fail,))
    conn.execute('DELETE FROM proxies WHERE status="dead" AND last_check < ?', (now - max_age,))
    conn.execute('DELETE FROM proxies WHERE status="unchecked" AND created_at < ?', (now - max_age,))
    conn.commit()
    conn.close()


def get_proxies_to_validate(limit=500):
    """Get unchecked proxies and alive proxies that need re-validation."""
    conn = _connect()
    now = time.time()
    rows = conn.execute(
        """SELECT * FROM proxies
           WHERE status = 'unchecked'
              OR (status = 'alive' AND last_check < ?)
           ORDER BY last_check ASC LIMIT ?""",
        (now - VALIDATE_INTERVAL, limit),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def count_proxies():
    conn = _connect()
    c = conn.execute("SELECT COUNT(*) FROM proxies").fetchone()[0]
    conn.close()
    return c


def count_alive():
    conn = _connect()
    c = conn.execute('SELECT COUNT(*) FROM proxies WHERE status="alive"').fetchone()[0]
    conn.close()
    return c


def get_current_proxy():
    """Return the proxy currently set as system proxy (stored in a meta table)."""
    conn = _connect()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS meta (
            key   TEXT PRIMARY KEY,
            value TEXT
        )
    """)
    row = conn.execute("SELECT value FROM meta WHERE key='current_proxy'").fetchone()
    conn.close()
    if row:
        import json
        return json.loads(row["value"])
    return None


def set_current_proxy(proxy_dict):
    conn = _connect()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS meta (
            key   TEXT PRIMARY KEY,
            value TEXT
        )
    """)
    import json
    conn.execute(
        "INSERT OR REPLACE INTO meta (key, value) VALUES ('current_proxy', ?)",
        (json.dumps(proxy_dict),),
    )
    conn.commit()
    conn.close()


def clear_current_proxy():
    conn = _connect()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS meta (
            key   TEXT PRIMARY KEY,
            value TEXT
        )
    """)
    conn.execute("DELETE FROM meta WHERE key='current_proxy'")
    conn.commit()
    conn.close()
