"""Collecte, test et classification (mobile / résidentiel / datacenter) de proxys publics HTTP/SOCKS."""
import json
import re
import socket
import struct
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36"}
RAW = "https://raw.githubusercontent.com/"

# (url, type par défaut : http | socks4 | socks5 | mixed)
PROXY_LISTS = [
    (RAW + "TheSpeedX/PROXY-List/master/http.txt", "http"),
    (RAW + "TheSpeedX/PROXY-List/master/socks5.txt", "socks5"),
    (RAW + "TheSpeedX/PROXY-List/master/socks4.txt", "socks4"),
    (RAW + "monosans/proxy-list/main/proxies/all.txt", "mixed"),
    (RAW + "hookzof/socks5_list/master/proxy.txt", "socks5"),
    (RAW + "clarketm/proxy-list/master/proxy-list-raw.txt", "http"),
    (RAW + "ShiftyTR/Proxy-List/master/proxy.txt", "http"),
    (RAW + "jetkai/proxy-list/main/online-proxies/txt/proxies.txt", "mixed"),
    (RAW + "proxifly/free-proxy-list/main/proxies/all/data.txt", "mixed"),
    (RAW + "mmpx12/proxy-list/master/proxies.txt", "mixed"),
    (RAW + "ErcinDedeoglu/proxies/main/proxies/http.txt", "http"),
    (RAW + "ErcinDedeoglu/proxies/main/proxies/socks5.txt", "socks5"),
    (RAW + "ErcinDedeoglu/proxies/main/proxies/socks4.txt", "socks4"),
    (RAW + "vakhov/fresh-proxy-list/master/proxylist.txt", "mixed"),
    (RAW + "Zaeem20/FREE_PROXIES_LIST/master/http.txt", "http"),
    (RAW + "MuRongPIG/Proxy-Master/main/http.txt", "http"),
    (RAW + "MuRongPIG/Proxy-Master/main/socks5.txt", "socks5"),
    (RAW + "MuRongPIG/Proxy-Master/main/socks4.txt", "socks4"),
    (RAW + "sunny9577/proxy-scraper/master/generated/http_proxies.txt", "http"),
    (RAW + "sunny9577/proxy-scraper/master/generated/socks5_proxies.txt", "socks5"),
    (RAW + "prxchk/proxy-list/main/all.txt", "mixed"),
    (RAW + "themiralay/Proxy-List-World/master/data.txt", "mixed"),
    (RAW + "ALIILAPRO/Proxy/main/http.txt", "http"),
    (RAW + "ALIILAPRO/Proxy/main/socks5.txt", "socks5"),
    (RAW + "roosterkid/openproxylist/main/HTTPS_RAW.txt", "http"),
    (RAW + "roosterkid/openproxylist/main/SOCKS5_RAW.txt", "socks5"),
    (RAW + "rdavydov/proxy-list/main/proxies/http.txt", "http"),
    (RAW + "rdavydov/proxy-list/main/proxies/socks5.txt", "socks5"),
    (RAW + "proxy4parsing/proxy-list/main/http.txt", "http"),
    (RAW + "Anonym0usWork1221/Free-Proxies/main/proxy_files/http_proxies.txt", "http"),
    (RAW + "Anonym0usWork1221/Free-Proxies/main/proxy_files/socks5_proxies.txt", "socks5"),
    (RAW + "Anonym0usWork1221/Free-Proxies/main/proxy_files/socks4_proxies.txt", "socks4"),
    (RAW + "zloi-user/hideip.me/master/http.txt", "http"),
    (RAW + "zloi-user/hideip.me/master/socks5.txt", "socks5"),
    (RAW + "dpangestuw/Free-Proxy/main/All_proxies.txt", "mixed"),
    (RAW + "TuanMinPay/live-proxy/master/http.txt", "http"),
    (RAW + "TuanMinPay/live-proxy/master/socks5.txt", "socks5"),
    ("https://api.proxyscrape.com/v2/?request=getproxies&protocol=http&timeout=10000&country=all", "http"),
    ("https://api.proxyscrape.com/v2/?request=getproxies&protocol=socks5&timeout=10000&country=all", "socks5"),
    ("https://api.proxyscrape.com/v2/?request=getproxies&protocol=socks4&timeout=10000&country=all", "socks4"),
    ("https://www.proxy-list.download/api/v1/get?type=http", "http"),
    ("https://www.proxy-list.download/api/v1/get?type=socks5", "socks5"),
    ("https://www.proxy-list.download/api/v1/get?type=socks4", "socks4"),
    ("https://openproxylist.xyz/http.txt", "http"),
    ("https://openproxylist.xyz/socks5.txt", "socks5"),
    ("https://multiproxy.org/txt_all/proxy.txt", "http"),
    ("https://spys.me/proxy.txt", "http"),
]

LINE = re.compile(r"(?:(https?|socks4|socks5h?)://)?((?:\d{1,3}\.){3}\d{1,3}):(\d{2,5})", re.I)
CATS = ("mobile", "residential", "datacenter")

import base64
import os
import urllib.parse

NET = {"proxy": None, "workers": 400, "via_proxy": False}


def parse_proxy(raw):
    """Accepte host:port:user:pass | host:port | user:pass@host:port | http://user:pass@host:port. HTTP uniquement."""
    raw = (raw or "").strip()
    if not raw:
        return None
    if "://" in raw:
        u = urllib.parse.urlsplit(raw)
        if u.scheme not in ("http", "https"):
            raise ValueError("Seuls les proxys HTTP sont pris en charge (pas SOCKS).")
        if not u.hostname or not u.port:
            raise ValueError("Proxy invalide (hôte:port manquant).")
        return {"host": u.hostname, "port": u.port, "user": urllib.parse.unquote(u.username or ""), "pass": urllib.parse.unquote(u.password or "")}
    if "@" in raw:
        cred, hp = raw.rsplit("@", 1)
        user, _, pw = cred.partition(":")
        host, _, port = hp.partition(":")
    else:
        parts = raw.split(":")
        if len(parts) == 2:
            host, port = parts
            user = pw = ""
        elif len(parts) >= 4:
            host, port, user, pw = parts[0], parts[1], parts[2], ":".join(parts[3:])
        else:
            raise ValueError("Format attendu : hôte:port:utilisateur:motdepasse")
    if not host or not port.isdigit():
        raise ValueError("Proxy invalide (hôte:port).")
    return {"host": host, "port": int(port), "user": user, "pass": pw}


def configure_net(raw_proxy, workers, via_proxy):
    p = parse_proxy(raw_proxy)
    NET["proxy"] = p
    NET["workers"] = max(250, min(1500, int(workers or 400)))
    NET["via_proxy"] = bool(via_proxy and p)
    os.environ["no_proxy"] = "127.0.0.1,localhost"
    if p:
        cred = f"{urllib.parse.quote(p['user'], safe='')}:{urllib.parse.quote(p['pass'], safe='')}@" if p["user"] else ""
        url = f"http://{cred}{p['host']}:{p['port']}"
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": url, "https": url}))
    else:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    urllib.request.install_opener(opener)


def open_conn(host, port, timeout):
    """Connexion TCP directe, ou tunnel HTTP CONNECT via le proxy configuré."""
    p = NET["proxy"]
    if not (p and NET["via_proxy"]):
        return socket.create_connection((host, port), timeout=timeout)
    s = socket.create_connection((p["host"], p["port"]), timeout=timeout)
    try:
        s.settimeout(timeout)
        auth = ""
        if p["user"]:
            tok = base64.b64encode(f"{p['user']}:{p['pass']}".encode()).decode()
            auth = f"Proxy-Authorization: Basic {tok}\r\n"
        s.sendall(f"CONNECT {host}:{port} HTTP/1.1\r\nHost: {host}:{port}\r\n{auth}\r\n".encode())
        buf = b""
        while b"\r\n\r\n" not in buf and len(buf) < 4096:
            chunk = s.recv(1024)
            if not chunk:
                break
            buf += chunk
        if not buf.startswith(b"HTTP/1.") or b" 200" not in buf.split(b"\r\n")[0]:
            raise OSError("CONNECT refusé")
        return s
    except Exception:
        s.close()
        raise


_ctx = {"db": None, "lock": None, "log": lambda m, l="info": None}
LOCK = threading.Lock()
PROGRESS = {"phase": "idle", "done": 0, "total": 0}


def configure(get_db, db_lock, log):
    _ctx.update(db=get_db, lock=db_lock, log=log)


def init_table():
    with _ctx["lock"]:
        with _ctx["db"]() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS proxies (
                host TEXT NOT NULL, port INTEGER NOT NULL, type TEXT NOT NULL,
                category TEXT, country TEXT, isp TEXT,
                alive INTEGER, latency_ms INTEGER, source TEXT,
                first_seen TEXT NOT NULL, last_checked TEXT,
                PRIMARY KEY (host, port, type));
            CREATE INDEX IF NOT EXISTS idx_px_alive ON proxies(alive, category);
            """)
            cols = {r[1] for r in c.execute("PRAGMA table_info(channels)").fetchall()}
            if "category" not in cols:
                c.execute("ALTER TABLE channels ADD COLUMN category TEXT NOT NULL DEFAULT 'vpn'")
            c.commit()


def _get(url, timeout=20, max_bytes=8_000_000):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(max_bytes).decode("utf-8", errors="ignore")


def parse(text, default_type):
    out = set()
    for scheme, ip, port in LINE.findall(text):
        port = int(port)
        octs = ip.split(".")
        if port > 65535 or any(int(o) > 255 for o in octs) or octs[0] in ("0", "10", "127") or ip.startswith(("192.168.", "169.254.")):
            continue
        t = (scheme or default_type).lower().rstrip("h")
        if t == "mixed":
            t = "http"
        if t == "https":
            t = "http"
        out.add((ip, port, t))
    return out


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def collect_lists(extra_urls=()):
    found = {}
    jobs = list(PROXY_LISTS) + [(u, "mixed") for u in extra_urls]

    def one(j):
        try:
            return j[0], parse(_get(j[0]), j[1])
        except Exception:
            return j[0], set()
    with ThreadPoolExecutor(max_workers=12) as ex:
        for url, items in ex.map(one, jobs):
            for it in items:
                found.setdefault(it, url)
    return found


def collect_channels(names, pages=2):
    """Extrait des ip:port postés dans des canaux Telegram publics."""
    found = {}

    def one(n):
        res = set()
        nxt = f"https://t.me/s/{n}"
        for _ in range(pages):
            try:
                body = _get(nxt, timeout=12, max_bytes=1_500_000)
            except Exception:
                break
            res |= parse(re.sub(r"<[^>]+>", " ", body).replace("&#036;", "$"), "http")
            m = re.search(r'data-before="(\d+)"', body)
            if not m:
                break
            nxt = f"https://t.me/s/{n}?before={m.group(1)}"
        return n, res
    with ThreadPoolExecutor(max_workers=30) as ex:
        for n, items in ex.map(one, names):
            for it in items:
                found.setdefault(it, "tg:" + n)
    return found


# ---------------- test de vie via le proxy ----------------
def _recv_head(s):
    try:
        return s.recv(64)
    except Exception:
        return b""


def test_proxy(host, port, ptype, timeout=6):
    """Retourne latence ms si le proxy relaie une requête HTTP vers 1.1.1.1:80, sinon None."""
    t0 = time.time()
    s = None
    try:
        s = open_conn(host, port, timeout)
        s.settimeout(timeout)
        req = b"GET / HTTP/1.1\r\nHost: 1.1.1.1\r\nConnection: close\r\n\r\n"
        if ptype == "http":
            s.sendall(b"GET http://1.1.1.1/ HTTP/1.1\r\nHost: 1.1.1.1\r\nConnection: close\r\n\r\n")
            head = _recv_head(s)
            ok = head.startswith(b"HTTP/") and not head.split(b" ")[1:2] == [b"407"]
            code = head.split(b" ")[1:2]
            ok = head.startswith(b"HTTP/") and code and code[0][:1] in (b"2", b"3")
        elif ptype == "socks5":
            s.sendall(b"\x05\x01\x00")
            if s.recv(2) != b"\x05\x00":
                return None
            s.sendall(b"\x05\x01\x00\x01" + socket.inet_aton("1.1.1.1") + struct.pack(">H", 80))
            if s.recv(10)[1:2] != b"\x00":
                return None
            s.sendall(req)
            ok = _recv_head(s).startswith(b"HTTP/")
        elif ptype == "socks4":
            s.sendall(b"\x04\x01" + struct.pack(">H", 80) + socket.inet_aton("1.1.1.1") + b"\x00")
            if s.recv(8)[1:2] != b"\x5a":
                return None
            s.sendall(req)
            ok = _recv_head(s).startswith(b"HTTP/")
        else:
            return None
        return int((time.time() - t0) * 1000) if ok else None
    except Exception:
        return None
    finally:
        if s:
            try:
                s.close()
            except Exception:
                pass


def check_batch(rows, workers=None):
    res = {}
    with ThreadPoolExecutor(max_workers=workers or NET["workers"]) as ex:
        futs = {ex.submit(test_proxy, h, p, t): (h, p, t) for h, p, t in rows}
        for i, f in enumerate(as_completed(futs), 1):
            res[futs[f]] = f.result()
            if i % 200 == 0:
                PROGRESS["done"] = i
    return res


# ---------------- classification IP ----------------
def classify_ips(ips, should_stop=lambda: False):
    """ip-api.com batch (gratuit, usage personnel) → {ip: (category, country, isp)}."""
    out = {}
    ips = list(ips)
    for i in range(0, len(ips), 100):
        if should_stop():
            break
        chunk = ips[i:i + 100]
        body = json.dumps([{"query": ip, "fields": "status,query,countryCode,isp,mobile,hosting,proxy"} for ip in chunk]).encode()
        for attempt in range(3):
            try:
                req = urllib.request.Request("http://ip-api.com/batch?fields=status,query,countryCode,isp,mobile,hosting,proxy",
                                             data=body, headers={**UA, "Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=25) as r:
                    data = json.loads(r.read().decode())
                    left = int(r.headers.get("X-Rl", "1") or 1)
                    ttl = int(r.headers.get("X-Ttl", "4") or 4)
                for d in data:
                    if d.get("status") != "success":
                        continue
                    cat = "mobile" if d.get("mobile") else ("datacenter" if d.get("hosting") else "residential")
                    out[d["query"]] = (cat, d.get("countryCode", ""), d.get("isp", ""), 1 if d.get("proxy") else 0)
                if left <= 0:
                    time.sleep(ttl + 1)
                else:
                    time.sleep(0.5)
                break
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    time.sleep(int(e.headers.get("X-Ttl", "30") or 30) + 2)
                else:
                    break
            except Exception:
                time.sleep(3)
    return out


# ---------------- pipeline ----------------
def run_pipeline(max_check=30000, channel_names=(), extra_urls=()):
    if not LOCK.acquire(blocking=False):
        return
    log = _ctx["log"]
    try:
        PROGRESS.update(phase="collecte", done=0, total=0)
        found = collect_lists(extra_urls)
        if channel_names:
            found.update({k: v for k, v in collect_channels(channel_names).items() if k not in found})
        ts = now()
        with _ctx["lock"]:
            with _ctx["db"]() as c:
                before = c.execute("SELECT COUNT(*) FROM proxies").fetchone()[0]
                c.executemany("INSERT OR IGNORE INTO proxies (host, port, type, source, first_seen) VALUES (?,?,?,?,?)",
                              [(h, p, t, src, ts) for (h, p, t), src in found.items()])
                c.commit()
                after = c.execute("SELECT COUNT(*) FROM proxies").fetchone()[0]
        log(f"Proxys : {len(found)} trouvés, {after - before} nouveaux (total {after}).")

        with _ctx["db"]() as c:
            rows = [tuple(r) for r in c.execute(
                "SELECT host, port, type FROM proxies ORDER BY (last_checked IS NOT NULL), last_checked LIMIT ?", (max_check,)).fetchall()]
        PROGRESS.update(phase="test", done=0, total=len(rows))
        log(f"Test de {len(rows)} proxys (relais HTTP réel via 1.1.1.1)...")
        alive = 0
        for i in range(0, len(rows), 4000):
            res = check_batch(rows[i:i + 4000])
            ts = now()
            with _ctx["lock"]:
                with _ctx["db"]() as c:
                    for (h, p, t), lat in res.items():
                        c.execute("UPDATE proxies SET alive=?, latency_ms=?, last_checked=? WHERE host=? AND port=? AND type=?",
                                  (1 if lat is not None else 0, lat, ts, h, p, t))
                        alive += lat is not None
                    c.commit()
            PROGRESS.update(done=min(len(rows), i + 4000))
        log(f"Test terminé : {alive} proxys vivants sur {len(rows)}.")

        with _ctx["db"]() as c:
            ips = [r[0] for r in c.execute("SELECT DISTINCT host FROM proxies WHERE alive=1 AND category IS NULL LIMIT 6000").fetchall()]
        PROGRESS.update(phase="classification", done=0, total=len(ips))
        log(f"Classification de {len(ips)} IP (mobile / datacenter / résidentiel)...")
        cl = classify_ips(ips)
        with _ctx["lock"]:
            with _ctx["db"]() as c:
                for ip, (cat, cc, isp, _v) in cl.items():
                    c.execute("UPDATE proxies SET category=?, country=?, isp=? WHERE host=?", (cat, cc, isp[:60], ip))
                c.commit()
        log(f"Classification : {len(cl)} IP classées.")
    except Exception as e:
        log(f"Pipeline proxys en erreur : {e}", "error")
    finally:
        PROGRESS.update(phase="idle")
        LOCK.release()


# ==============================================================================
# CLASSIFICATION DES CONFIGS VPN (vless/vmess/trojan/ss...) PAR TYPE D'IP
# ==============================================================================
VPN_LOCK = threading.Lock()
VPN_PROGRESS = {"phase": "idle", "done": 0, "total": 0}


def init_vpn_tables():
    with _ctx["lock"]:
        with _ctx["db"]() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS host_info (
                host TEXT PRIMARY KEY, ip TEXT, alive INTEGER, category TEXT,
                country TEXT, isp TEXT, checked_at TEXT);
            CREATE INDEX IF NOT EXISTS idx_hi_cat ON host_info(alive, category);
            CREATE INDEX IF NOT EXISTS idx_seen_src ON seen_configs(source_channel);
            CREATE INDEX IF NOT EXISTS idx_seen_host ON seen_configs(host);
            """)
            hc = {r[1] for r in c.execute("PRAGMA table_info(host_info)").fetchall()}
            if "is_vpn" not in hc:
                c.execute("ALTER TABLE host_info ADD COLUMN is_vpn INTEGER")
            for tbl in ("channels", "alt_sources"):
                cols = {r[1] for r in c.execute(f"PRAGMA table_info({tbl})").fetchall()}
                for col in ("n_mobile", "n_resi", "n_dc", "n_vpn"):
                    if col not in cols:
                        c.execute(f"ALTER TABLE {tbl} ADD COLUMN {col} INTEGER NOT NULL DEFAULT 0")
            c.commit()


def _resolve_check(host, port, timeout=4):
    try:
        port = int(port)
    except Exception:
        port = 443
    try:
        infos = socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM)
        ip = infos[0][4][0]
    except Exception:
        return None, 0
    try:
        with open_conn(ip, port, timeout):
            return ip, 1
    except Exception:
        return ip, 0


def _udp_check(host, port, timeout=3):
    """Serveur OpenVPN en UDP : poignée de main « hard reset », réponse = vivant. L2TP : non testable ici."""
    try:
        ip = socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_DGRAM)[0][4][0]
    except Exception:
        return None, 0
    if port == 1701 or NET.get("proxy"):
        return ip, None  # inconnu (UDP ne passe pas par un proxy HTTP : on ne sort pas en direct)
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.settimeout(timeout)
            for _ in range(2):
                s.sendto(b"\x38" + os.urandom(8) + b"\x00" + b"\x00" * 4, (ip, port))
                try:
                    d = s.recvfrom(200)[0]
                    return ip, int(d[:1] == b"\x40")
                except socket.timeout:
                    continue
    except Exception:
        pass
    return ip, 0


def _check_host(host, code):
    code = int(code or 0)
    return _udp_check(host, code - 100000) if code > 100000 else _resolve_check(host, code or 443)


def recompute_source_counts():
    with _ctx["lock"]:
        with _ctx["db"]() as c:
            rows = c.execute("""
                SELECT s.source_channel, h.category, COUNT(*) FROM seen_configs s
                JOIN host_info h ON h.host = s.host
                WHERE s.status='active' AND h.alive=1 AND h.category IS NOT NULL
                GROUP BY s.source_channel, h.category""").fetchall()
            vrows = c.execute("""
                SELECT s.source_channel, COUNT(*) FROM seen_configs s
                JOIN host_info h ON h.host = s.host
                WHERE s.status='active' AND h.alive=1 AND h.is_vpn=1
                GROUP BY s.source_channel""").fetchall()
            c.execute("UPDATE channels SET n_mobile=0, n_resi=0, n_dc=0, n_vpn=0")
            c.execute("UPDATE alt_sources SET n_mobile=0, n_resi=0, n_dc=0, n_vpn=0")
            for src, n in vrows:
                if src.startswith("alt:"):
                    c.execute("UPDATE alt_sources SET n_vpn=? WHERE name=?", (n, src[4:]))
                else:
                    c.execute("UPDATE channels SET n_vpn=? WHERE name=?", (n, src))
            col = {"mobile": "n_mobile", "residential": "n_resi", "datacenter": "n_dc"}
            for src, cat, n in rows:
                if src.startswith("alt:"):
                    c.execute(f"UPDATE alt_sources SET {col[cat]}=? WHERE name=?", (n, src[4:]))
                else:
                    c.execute(f"UPDATE channels SET {col[cat]}=? WHERE name=?", (n, src))
            c.commit()


def run_vpn_classify(max_hosts=40000):
    if not VPN_LOCK.acquire(blocking=False):
        return
    log = _ctx["log"]
    try:
        with _ctx["db"]() as c:
            rows = [tuple(r) for r in c.execute("""
                SELECT host, MIN(CAST(port AS INTEGER) + CASE WHEN protocol='l2tp' OR (protocol='openvpn' AND raw_uri LIKE '%proto=udp%') THEN 100000 ELSE 0 END) FROM seen_configs
                WHERE status='active' AND host != '' AND host NOT IN (SELECT host FROM host_info)
                GROUP BY host ORDER BY MAX(rowid) DESC LIMIT ?""", (max_hosts,)).fetchall()]
        VPN_PROGRESS.update(phase="test des serveurs", done=0, total=len(rows))
        log(f"Classification VPN : test de {len(rows)} serveurs (DNS + connexion TCP)...")
        ts = now()
        done = 0
        for i in range(0, len(rows), 3000):
            chunk = rows[i:i + 3000]
            with ThreadPoolExecutor(max_workers=NET["workers"]) as ex:
                res = list(ex.map(lambda r: _check_host(r[0], r[1]), chunk))
            with _ctx["lock"]:
                with _ctx["db"]() as c:
                    c.executemany("INSERT OR REPLACE INTO host_info (host, ip, alive, checked_at) VALUES (?,?,?,?)",
                                  [(r[0], ip, alive, ts) for r, (ip, alive) in zip(chunk, res)])
                    c.commit()
            done += len(chunk)
            VPN_PROGRESS.update(done=done)

        with _ctx["db"]() as c:
            # IP déjà connues → réutiliser leur catégorie (une seule passe, indexée)
            c.execute("CREATE INDEX IF NOT EXISTS idx_hi_ip ON host_info(ip)")
        with _ctx["lock"]:
            with _ctx["db"]() as c:
                c.execute("""UPDATE host_info AS t SET category=s.category, country=s.country, isp=s.isp, is_vpn=s.is_vpn
                             FROM (SELECT ip, MAX(category) AS category, MAX(country) AS country, MAX(isp) AS isp, MAX(is_vpn) AS is_vpn
                                   FROM host_info WHERE category IS NOT NULL AND is_vpn IS NOT NULL GROUP BY ip) AS s
                             WHERE t.ip = s.ip AND t.alive=1 AND (t.category IS NULL OR t.is_vpn IS NULL)""")
                c.commit()
        with _ctx["db"]() as c:
            ips = [r[0] for r in c.execute("SELECT DISTINCT ip FROM host_info WHERE alive=1 AND (category IS NULL OR is_vpn IS NULL) AND ip IS NOT NULL").fetchall()]
        VPN_PROGRESS.update(phase="classification IP", done=0, total=len(ips))
        log(f"Classification de {len(ips)} IP (mobile / résidentiel / datacenter)...")
        for i in range(0, len(ips), 1500):
            cl = classify_ips(ips[i:i + 1500])
            with _ctx["lock"]:
                with _ctx["db"]() as c:
                    for ip, (cat, cc, isp, vpn) in cl.items():
                        c.execute("UPDATE host_info SET category=?, country=?, isp=?, is_vpn=? WHERE ip=?", (cat, cc, isp[:60], vpn, ip))
                    c.commit()
            VPN_PROGRESS.update(done=min(len(ips), i + 1500))
            recompute_source_counts()
        recompute_source_counts()
        log("Classification VPN terminée.")
    except Exception as e:
        log(f"Classification VPN en erreur : {e}", "error")
    finally:
        VPN_PROGRESS.update(phase="idle")
        VPN_LOCK.release()
