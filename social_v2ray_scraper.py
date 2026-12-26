#!/usr/bin/env python3
import base64
import contextlib
import functools
import hashlib
import html
import http.client
import http.server
import json
import os
import re
import sqlite3
import threading
import time
import urllib.parse
import urllib.request
import zlib
from concurrent.futures import ThreadPoolExecutor, as_completed

import alt_extractors

# ==============================================================================
# CONFIGURATION & CHEMINS
# ==============================================================================
import sys
if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(os.path.abspath(sys.executable))
    RES_DIR = getattr(sys, "_MEIPASS", BASE_DIR)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    RES_DIR = BASE_DIR
import channel_discovery
import cycle_workers
import github_sync
import proxy_engine
import vpn_sites
EXTRACTIONS_DIR = os.path.join(BASE_DIR, "extractions")
DB_FILE = os.path.join(BASE_DIR, "scraper_state.db")
PANEL_FILE = os.path.join(RES_DIR, "panel.html")
LEGACY_POOL_FILE = os.path.join(BASE_DIR, "telegram_pool.txt")
CHANNELS_CACHE_FILE = os.path.join(BASE_DIR, "discovered_channels.json")

HTTP_PORT = 8899
MAX_ALT_DOWNLOAD_BYTES = 12 * 1024 * 1024
MAX_PASTE_FOLLOW_PER_CYCLE = 40

DEFAULT_SETTINGS = {
    "auto_enabled": "1",
    "scrape_interval_sec": "900",
    "max_channels_per_cycle": "2500",
    "pages_per_channel": "3",
    "max_workers": "45",
    "create_empty_batch": "0",
    "include_alt_sources": "1",
    "follow_paste_links": "1",
    "proxy_url": "",
    "test_workers": "400",
    "discovery_workers": "40",
    "via_proxy": "1",
    "gh_repo": "",
    "gh_push_token": "",
    "gh_auto": "1",
}

CHANNEL_DIRECTORIES = [
    "https://raw.githubusercontent.com/Surfboardv2ray/TGParse/main/telegramchannels.json",
    "https://raw.githubusercontent.com/Surfboardv2ray/TGParse/main/configtg.txt",
    "https://raw.githubusercontent.com/V2RayRoot/V2RayConfig/main/telegram_channels.json",
    "https://raw.githubusercontent.com/V2RayRoot/V2RayConfig/main/Logs/channel_stats.json",
    "https://raw.githubusercontent.com/V2RayRoot/V2RayConfig/main/FetchConfig.py",
    "https://raw.githubusercontent.com/miladtahanian/Config-Collector/main/channels.csv",
    "https://raw.githubusercontent.com/miladtahanian/Config-Collector/main/channels_to_check.txt",
    "https://raw.githubusercontent.com/mrvcoder/V2rayCollector/main/channels.csv",
    "https://raw.githubusercontent.com/mrvcoder/V2rayCollector/main/channels_to_check.txt",
    "https://raw.githubusercontent.com/MhdiTaheri/V2rayCollector/main/channel.php",
    "https://raw.githubusercontent.com/shabane/kamaji/master/channels.lst",
    "https://raw.githubusercontent.com/shabane/kamaji/master/config.py",
    "https://raw.githubusercontent.com/MohammadBahemmat/V2ray-Collector/main/data/channels.txt",
    "https://raw.githubusercontent.com/MohammadBahemmat/V2ray-Collector/main/for%20Developers/channels_Fullversion.txt",
    "https://raw.githubusercontent.com/mohamadfg-dev/telegram-v2ray-configs-collector/main/telegram_channels.json",
    "https://raw.githubusercontent.com/morpheusadam/v2ray-config/main/proxies/sources.txt",
    "https://raw.githubusercontent.com/Pasimand/v2ray-config-agg/main/sources.json",
    "https://raw.githubusercontent.com/YawStar/Proxy-Hunter/main/configs/channel_stats.json",
    "https://raw.githubusercontent.com/Alirewa/V2ray-Configs/main/fetch_configs.py",
    "https://raw.githubusercontent.com/crackbest/V2ray-Config/main/config.py",
    "https://raw.githubusercontent.com/gfpcom/free-proxy-list/main/sources/tg.txt",
    "https://raw.githubusercontent.com/Freedom-Guard-Builder/Freedom-Finder/main/app/services/channel_service.py",
]

TELEGRAM_CHANNELS = [
    "v2rayng_org", "PrivateVPNs", "v2ray_free_conf", "ConfigsHUB", "DirectVPN",
    "V2rayCollector", "OutlineVpnOfficial", "free4allVPN", "v2ray_outlineir",
    "Proxy_kafee", "V2RayTz", "v2rayngvpn", "v2ray_configs_pool", "FreeV2rays",
    "v2ray_alpha", "ServerNett", "v2rayNG_Matsuri", "customv2ray", "v2line",
    "forwardv2ray", "vpn_xw", "v2ray_reality_new", "reality_daily", "hy2_configs",
    "vless_vmess", "v2ray_ng", "v2ray_free", "free_v2ray_configs", "vmess_vless_v2ray",
    "ShadowsocksM", "shadowsockskeys", "OutlineKeys", "v2ray_configs_ir",
    "v2rayNG_vpn", "v2ray_sub", "v2rayng_configs", "v2ray_hub", "proxy_v2ray",
    "v2ray_pro", "v2ray_fast", "v2ray_vip", "free_vpn_v2ray", "v2ray_unlimited",
    "v2ray_europe", "v2ray_germany", "v2ray_france", "v2ray_nl", "v2ray_uk",
    "v2ray_poland", "v2ray_spain", "v2ray_finland", "v2ray_russia", "v2ray_trojan",
    "trojan_v2ray", "hysteria2_vpn", "tuic_v2ray", "reality_vless", "xray_configs",
    "xray_vless", "marzban_configs", "singbox_configs", "nekobox_configs",
    "v2ray_share", "node_free", "free_nodes", "jiedian_free", "v2ray_jiedian",
    "ssr_v2ray", "clash_v2ray", "v2ray_daily", "daily_v2ray", "vpn_configs_free",
    "best_v2ray", "fast_v2ray", "ultravpn_free", "super_v2ray", "turbo_v2ray",
    "mega_v2ray", "pro_v2ray_configs", "v2ray_master", "v2ray_king", "v2ray_zone",
    "v2ray_world", "global_v2ray", "open_v2ray", "public_v2ray", "netfreedom_v2ray",
    "bypass_censorship", "antifilter_v2ray", "freedom_configs", "free_internet_vpn",
    "safe_vpn_configs", "secure_v2ray", "anon_v2ray", "cyber_v2ray", "ghost_v2ray",
    "V2rayTG", "AlphaV2ray", "ultravpnv2ray", "V2RayRootFree", "Surfboardv2ray",
]

URI_REGEX = re.compile(
    r'(?:vless|vmess|trojan|sstp|ss|ssr|hy2|hysteria2|tuic|wireguard|anytls)://[a-zA-Z0-9\-._~:/?#\[\]@!$&\'()*+,;=%]+'
)
BASE64_BLOCK_REGEX = re.compile(r'(?<![a-zA-Z0-9+/=])[a-zA-Z0-9+/]{40,}={0,2}(?![a-zA-Z0-9+/=])')
TG_MENTION_REGEX = re.compile(r'(?:t\.me/(?:s/)?|@)([a-zA-Z][a-zA-Z0-9_]{4,31})')
PASTE_URL_REGEX = re.compile(
    r'https?://(?:telegra\.ph/[a-zA-Z0-9\-_%]+|rentry\.(?:co|org)/[a-zA-Z0-9_\-/]+|'
    r'gist\.githubusercontent\.com/[^\s\"<>`]+|pastebin\.com/raw/[a-zA-Z0-9]+)'
)

BAD_HANDLES = {
    "https", "http", "telegram", "channels", "invalid", "true", "false", "null",
    "proxy", "socks", "share", "joinchat", "addstickers", "addtheme", "setlanguage",
    "login", "contact", "blog", "apps", "support", "botfather", "username",
    "channel", "yourchannel", "example", "test", "admin", "owner", "main", "master",
}

RELEVANT_KEYWORDS = (
    "v2ray", "vpn", "proxy", "proxies", "vless", "vmess", "trojan", "ss",
    "shadow", "outline", "xray", "reality", "hy2", "hysteria", "tuic",
    "config", "node", "free", "net", "tunnel", "sub", "clash", "singbox",
    "nekobox", "marzban", "bypass", "filter", "freedom", "server", "mtproto",
)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}

DB_WRITE_LOCK = threading.Lock()
CYCLE_LOCK = threading.Lock()
WAKEUP_EVENT = threading.Event()
STOP_CYCLE_EVENT = threading.Event()

STATE = {
    "github": None,
    "running_cycle": False,
    "cycle_started_at": None,
    "cycle_phase": "idle",
    "channels_total": 0,
    "channels_done": 0,
    "new_found_current": 0,
    "dups_skipped_current": 0,
    "last_cycle_at": None,
    "last_cycle_summary": None,
    "next_run_ts": None,
}
STATE_LOCK = threading.Lock()


def now_iso() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


@contextlib.contextmanager
def get_db():
    conn = sqlite3.connect(DB_FILE, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=30000")
    try:
        yield conn
    finally:
        conn.close()


def add_log(message: str, level: str = "info"):
    ts = now_iso()
    print(f"[{ts}] [{level.upper()}] {message}", flush=True)
    with DB_WRITE_LOCK:
        try:
            with get_db() as conn:
                conn.execute(
                    "INSERT INTO logs (created_at, level, message) VALUES (?, ?, ?)",
                    (ts, level, message),
                )
                conn.execute(
                    "DELETE FROM logs WHERE id NOT IN (SELECT id FROM logs ORDER BY id DESC LIMIT 400)"
                )
                conn.commit()
        except Exception:
            pass


def fetch_url_text(url: str, timeout: int = 12, max_bytes: int = MAX_ALT_DOWNLOAD_BYTES) -> str:
    safe_url = urllib.parse.quote(url, safe=":/?&=%@#+,;")
    req = urllib.request.Request(safe_url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read(max_bytes).decode("utf-8", errors="ignore")


# ==============================================================================
# NORMALISATION CANONIQUE & EMPREINTE ANTI-DOUBLONS
# ==============================================================================
def _b64_decode_flexible(raw: str) -> str | None:
    cleaned = "".join(raw.split()).replace("-", "+").replace("_", "/")
    if not cleaned:
        return None
    padded = cleaned + "=" * (-len(cleaned) % 4)
    try:
        return base64.b64decode(padded).decode("utf-8", errors="strict")
    except Exception:
        try:
            return base64.b64decode(padded).decode("utf-8", errors="ignore")
        except Exception:
            return None


def clean_extracted_uri(link: str) -> str:
    link = link.strip()
    while link and link[-1] in ",;'\"":
        link = link[:-1]
    if link.endswith(")") and "(" not in link:
        link = link[:-1]
    return link.strip()


@functools.lru_cache(maxsize=60_000)
def canonicalize_node(link: str) -> tuple[str, str, str, str]:
    """Retourne (fingerprint_sha256, protocol, host, port) pour un dédoublonnage strict inter-cycles."""
    link = clean_extracted_uri(link)
    scheme = link.split("://", 1)[0].lower() if "://" in link else "unknown"
    norm_scheme = "hy2" if scheme == "hysteria2" else scheme

    host = ""
    port = ""
    canonical = link.split("#", 1)[0]

    if scheme == "vmess":
        body = link[len("vmess://"):].split("#", 1)[0].strip()
        decoded = _b64_decode_flexible(body)
        if decoded:
            try:
                obj = json.loads(decoded)
                if isinstance(obj, dict):
                    host = str(obj.get("add", "")).strip().lower()
                    port = str(obj.get("port", "")).strip()
                    norm_obj = {k: v for k, v in obj.items() if k not in ("ps", "remark", "name")}
                    if "add" in norm_obj:
                        norm_obj["add"] = host
                    if "port" in norm_obj:
                        norm_obj["port"] = port
                    if "aid" in norm_obj:
                        norm_obj["aid"] = str(norm_obj["aid"])
                    if "v" in norm_obj:
                        norm_obj["v"] = str(norm_obj["v"])
                    if "host" in norm_obj and isinstance(norm_obj["host"], str):
                        norm_obj["host"] = norm_obj["host"].strip().lower()
                    if "sni" in norm_obj and isinstance(norm_obj["sni"], str):
                        norm_obj["sni"] = norm_obj["sni"].strip().lower()
                    canonical = "vmess://" + json.dumps(
                        norm_obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True
                    )
            except Exception:
                pass
    elif scheme == "ss":
        core = link[len("ss://"):].split("#", 1)[0].strip()
        if "@" in core:
            userinfo, hostpart = core.split("@", 1)
            decoded_user = _b64_decode_flexible(userinfo) if ":" not in userinfo else userinfo
            user_norm = decoded_user if decoded_user and ":" in decoded_user else userinfo
            parsed = urllib.parse.urlsplit(f"ss://dummy@{hostpart}")
            try:
                host = (parsed.hostname or "").lower()
                port = str(parsed.port) if parsed.port else ""
            except ValueError:
                host, port = "", ""
            query = "&".join(
                f"{k}={v}" for k, v in sorted(urllib.parse.parse_qsl(parsed.query, keep_blank_values=True))
            )
            canonical = f"ss://{user_norm}@{host}:{port}?{query}"
        else:
            decoded_all = _b64_decode_flexible(core)
            if decoded_all and "@" in decoded_all:
                userinfo, hostpart = decoded_all.split("@", 1)
                parsed = urllib.parse.urlsplit(f"ss://dummy@{hostpart}")
                try:
                    host = (parsed.hostname or "").lower()
                    port = str(parsed.port) if parsed.port else ""
                except ValueError:
                    host, port = "", ""
                canonical = f"ss://{userinfo}@{host}:{port}"
    else:
        core = link.split("#", 1)[0].strip()
        try:
            parsed = urllib.parse.urlsplit(core)
            try:
                host = (parsed.hostname or "").lower()
                port = str(parsed.port) if parsed.port else ""
            except ValueError:
                host, port = "", ""
            userinfo = ""
            if parsed.username is not None:
                userinfo = urllib.parse.unquote(parsed.username)
                if parsed.password is not None:
                    userinfo += ":" + urllib.parse.unquote(parsed.password)
            path = "" if parsed.path in ("", "/") else parsed.path
            q_pairs = sorted(urllib.parse.parse_qsl(parsed.query, keep_blank_values=True))
            query_norm = urllib.parse.urlencode(q_pairs)
            host_fmt = f"[{host}]" if ":" in host else host
            port_fmt = f":{port}" if port else ""
            canonical = f"{norm_scheme}://{userinfo}@{host_fmt}{port_fmt}{path}"
            if query_norm:
                canonical += f"?{query_norm}"
        except Exception:
            canonical = core

    fp = hashlib.sha256(canonical.encode("utf-8", errors="ignore")).hexdigest()
    return fp, scheme, host, port


# ==============================================================================
# BASE SQLITE & MIGRATION INITIALE
# ==============================================================================
def apply_net_settings():
    cfg = get_settings()
    try:
        channel_discovery.WORKERS["n"] = max(1, min(100, int(cfg.get("discovery_workers", "40"))))
        proxy_engine.configure_net(cfg.get("proxy_url", ""), cfg.get("test_workers", "400"), cfg.get("via_proxy", "1") == "1")
    except Exception as e:
        proxy_engine.configure_net("", cfg.get("test_workers", "400"), False)
        add_log(f"Proxy ignoré : {e}", "warn")


def merge_case_duplicates(conn):
    """Telegram ignore les majuscules : fusionne @Canal / @canal, puis interdit leur retour (index unique)."""
    if conn.execute("SELECT 1 FROM sqlite_master WHERE name='idx_channels_nocase'").fetchone():
        return 0
    groups = {}
    for r in conn.execute("""SELECT * FROM channels WHERE lower(name) IN (SELECT lower(name) FROM channels GROUP BY lower(name) HAVING COUNT(*) > 1)
                             ORDER BY COALESCE(valid, -1) DESC, total_found DESC, scan_count DESC, name""").fetchall():
        groups.setdefault(r["name"].lower(), []).append(r)
    upd, drop, remap = [], [], []
    for rows in groups.values():
        k = rows[0]
        tot = lambda c: sum(r[c] for r in rows)
        upd.append((max((r["last_scanned_at"] or "" for r in rows)) or None, tot("total_found"), tot("scan_count"), tot("error_count"),
                    tot("n_mobile"), tot("n_resi"), tot("n_dc"), tot("n_vpn"), max(r["expanded"] for r in rows),
                    next((r["members"] for r in rows if r["members"]), ""), min(r["added_at"] for r in rows), k["name"]))
        for r in rows[1:]:
            drop.append((r["name"],))
            if r["total_found"]:
                remap.append((k["name"], r["name"]))
    conn.executemany("""UPDATE channels SET last_scanned_at=?, total_found=?, scan_count=?, error_count=?, n_mobile=?, n_resi=?, n_dc=?, n_vpn=?,
                        expanded=?, members=?, added_at=? WHERE name=?""", upd)
    conn.executemany("UPDATE seen_configs SET source_channel=? WHERE source_channel=?", remap)
    conn.executemany("DELETE FROM channels WHERE name=?", drop)
    conn.execute("CREATE UNIQUE INDEX idx_channels_nocase ON channels(name COLLATE NOCASE)")
    return len(drop)


def init_db():
    os.makedirs(EXTRACTIONS_DIR, exist_ok=True)
    with DB_WRITE_LOCK:
        with get_db() as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS batches (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    filename TEXT NOT NULL,
                    rel_path TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    node_count INTEGER NOT NULL DEFAULT 0,
                    duplicates_skipped INTEGER NOT NULL DEFAULT 0,
                    scanned_channels INTEGER NOT NULL DEFAULT 0,
                    productive_channels INTEGER NOT NULL DEFAULT 0,
                    duration_sec REAL NOT NULL DEFAULT 0,
                    protocols_json TEXT NOT NULL DEFAULT '{}',
                    is_legacy INTEGER NOT NULL DEFAULT 0,
                    note TEXT NOT NULL DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS seen_configs (
                    fingerprint TEXT PRIMARY KEY,
                    raw_uri TEXT NOT NULL,
                    protocol TEXT NOT NULL,
                    host TEXT NOT NULL DEFAULT '',
                    port TEXT NOT NULL DEFAULT '',
                    source_channel TEXT NOT NULL DEFAULT '',
                    batch_id INTEGER,
                    first_seen_at TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active'
                );
                -- mémoire anti-doublon : garde l'empreinte de tout ce qui a déjà été vu, même après suppression des configs
                CREATE TABLE IF NOT EXISTS known_fps (fp TEXT PRIMARY KEY) WITHOUT ROWID;
                CREATE TRIGGER IF NOT EXISTS trg_seen_known AFTER INSERT ON seen_configs
                    BEGIN INSERT OR IGNORE INTO known_fps (fp) VALUES (substr(NEW.fingerprint, 1, 16)); END;
                CREATE INDEX IF NOT EXISTS idx_seen_status ON seen_configs(status);
                CREATE INDEX IF NOT EXISTS idx_seen_batch ON seen_configs(batch_id);
                CREATE INDEX IF NOT EXISTS idx_seen_proto ON seen_configs(protocol);
                CREATE INDEX IF NOT EXISTS idx_seen_st_host ON seen_configs(status, host);
                CREATE INDEX IF NOT EXISTS idx_seen_st_proto ON seen_configs(status, protocol);
                CREATE INDEX IF NOT EXISTS idx_seen_date ON seen_configs(first_seen_at);

                CREATE TABLE IF NOT EXISTS channels (
                    name TEXT PRIMARY KEY,
                    source TEXT NOT NULL DEFAULT 'seed',
                    enabled INTEGER NOT NULL DEFAULT 1,
                    last_scanned_at TEXT,
                    last_new_count INTEGER NOT NULL DEFAULT 0,
                    total_found INTEGER NOT NULL DEFAULT 0,
                    scan_count INTEGER NOT NULL DEFAULT 0,
                    error_count INTEGER NOT NULL DEFAULT 0,
                    added_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS alt_sources (
                    url TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    kind TEXT NOT NULL DEFAULT 'sub_raw',
                    enabled INTEGER NOT NULL DEFAULT 1,
                    last_scanned_at TEXT,
                    last_new_count INTEGER NOT NULL DEFAULT 0,
                    total_found INTEGER NOT NULL DEFAULT 0,
                    scan_count INTEGER NOT NULL DEFAULT 0,
                    error_count INTEGER NOT NULL DEFAULT 0,
                    added_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS ovpn_files (
                    uri TEXT PRIMARY KEY,
                    content BLOB NOT NULL,
                    seen_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    level TEXT NOT NULL,
                    message TEXT NOT NULL
                );
                """
            )
            cols = {r[1] for r in conn.execute("PRAGMA table_info(channels)").fetchall()}
            if "valid" not in cols:
                conn.execute("ALTER TABLE channels ADD COLUMN valid INTEGER")
            if "expanded" not in cols:
                conn.execute("ALTER TABLE channels ADD COLUMN expanded INTEGER NOT NULL DEFAULT 0")
            if "hot" not in cols:
                conn.execute("ALTER TABLE channels ADD COLUMN hot INTEGER NOT NULL DEFAULT 0")
            if "members" not in cols:
                conn.execute("ALTER TABLE channels ADD COLUMN members TEXT NOT NULL DEFAULT ''")
            if not conn.execute("SELECT 1 FROM settings WHERE key='known_fps_ready'").fetchone():
                conn.execute("INSERT OR IGNORE INTO known_fps (fp) SELECT substr(fingerprint, 1, 16) FROM seen_configs")
                conn.execute("INSERT INTO settings (key, value) VALUES ('known_fps_ready', '1')")
            for k, v in DEFAULT_SETTINGS.items():
                conn.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))
            conn.commit()

    proxy_engine.configure(get_db, DB_WRITE_LOCK, add_log)
    proxy_engine.init_table()
    proxy_engine.init_vpn_tables()
    with DB_WRITE_LOCK:
        with get_db() as conn:
            merged = merge_case_duplicates(conn)
            conn.commit()
    if merged:
        add_log(f"{merged} canaux Telegram en double fusionnés.")
    seed_initial_data()
    apply_net_settings()


def get_settings() -> dict[str, str]:
    with get_db() as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
    cfg = dict(DEFAULT_SETTINGS)
    for r in rows:
        cfg[r["key"]] = r["value"]
    return cfg


def sync_batch_file(conn: sqlite3.Connection, batch_id: int | None):
    if not batch_id:
        return
    batch = conn.execute("SELECT * FROM batches WHERE id = ?", (batch_id,)).fetchone()
    if not batch or batch["is_legacy"]:
        return
    rows = conn.execute(
        "SELECT raw_uri, protocol FROM seen_configs WHERE batch_id = ? AND status = 'active' ORDER BY rowid ASC",
        (batch_id,),
    ).fetchall()
    proto_counts = {}
    for r in rows:
        proto_counts[r["protocol"]] = proto_counts.get(r["protocol"], 0) + 1
    dest = os.path.realpath(os.path.join(BASE_DIR, batch["rel_path"]))
    if dest.startswith(os.path.realpath(EXTRACTIONS_DIR) + os.sep):
        tmp = dest + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write("\n".join(r["raw_uri"] for r in rows))
            if rows:
                f.write("\n")
        os.replace(tmp, dest)
    conn.execute(
        "UPDATE batches SET node_count = ?, protocols_json = ? WHERE id = ?",
        (len(rows), json.dumps(proto_counts), batch_id),
    )


def update_settings(updates: dict):
    allowed = set(DEFAULT_SETTINGS.keys())
    with DB_WRITE_LOCK:
        with get_db() as conn:
            for k, v in updates.items():
                if k in allowed:
                    conn.execute(
                        "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                        (k, str(v)),
                    )
            conn.commit()


def seed_initial_data():
    ts = now_iso()
    seed_channels = [(ch, "seed") for ch in TELEGRAM_CHANNELS]
    if os.path.exists(CHANNELS_CACHE_FILE):
        try:
            with open(CHANNELS_CACHE_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
                if isinstance(saved, list):
                    for ch in saved:
                        if isinstance(ch, str) and ch.strip():
                            seed_channels.append((ch.strip(), "cache"))
        except Exception:
            pass

    with DB_WRITE_LOCK:
        with get_db() as conn:
            conn.executemany(
                "INSERT OR IGNORE INTO channels (name, source, enabled, added_at) VALUES (?, ?, 1, ?)",
                [(name, src, ts) for name, src in seed_channels],
            )
            conn.executemany(
                "INSERT OR IGNORE INTO alt_sources (url, name, kind, enabled, added_at) VALUES (?, ?, ?, 1, ?)",
                [(url, name, kind, ts) for name, url, kind in alt_extractors.CURATED_ALT_SOURCES + vpn_sites.SITES],
            )
            imported_flag = conn.execute(
                "SELECT value FROM settings WHERE key='legacy_pool_imported'"
            ).fetchone()
            already_imported = imported_flag and imported_flag["value"] == "1"

            if not already_imported and os.path.exists(LEGACY_POOL_FILE) and os.path.getsize(LEGACY_POOL_FILE) > 0:
                with open(LEGACY_POOL_FILE, "r", encoding="utf-8", errors="ignore") as f:
                    lines = [ln.strip() for ln in f if "://" in ln]
                unique_map = {}
                proto_counts = {}
                for raw in lines:
                    uri = clean_extracted_uri(raw)
                    if not uri:
                        continue
                    fp, proto, host, port = canonicalize_node(uri)
                    if fp not in unique_map:
                        unique_map[fp] = (fp, uri, proto, host, port, "telegram_pool.txt")
                        proto_counts[proto] = proto_counts.get(proto, 0) + 1

                if unique_map:
                    cur = conn.execute(
                        """
                        INSERT INTO batches (
                            filename, rel_path, created_at, node_count, duplicates_skipped,
                            scanned_channels, productive_channels, duration_sec, protocols_json, is_legacy, note
                        ) VALUES (?, ?, ?, ?, ?, 0, 0, 0, ?, 1, ?)
                        """,
                        (
                            "telegram_pool.txt",
                            "telegram_pool.txt",
                            ts,
                            len(unique_map),
                            max(0, len(lines) - len(unique_map)),
                            json.dumps(proto_counts),
                            "Import initial depuis telegram_pool.txt",
                        ),
                    )
                    batch_id = cur.lastrowid
                    conn.executemany(
                        """
                        INSERT OR IGNORE INTO seen_configs
                        (fingerprint, raw_uri, protocol, host, port, source_channel, batch_id, first_seen_at, status)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'active')
                        """,
                        [
                            (fp, uri, proto, host, port, src, batch_id, ts)
                            for fp, uri, proto, host, port, src in unique_map.values()
                        ],
                    )
                    conn.execute(
                        "INSERT OR REPLACE INTO settings (key, value) VALUES ('legacy_pool_imported', '1')"
                    )
                    conn.commit()
                    print(
                        f"[{ts}] [INFO] Import initial de {len(unique_map)} configs depuis telegram_pool.txt dans l'historique anti-doublons.",
                        flush=True,
                    )
            else:
                conn.execute(
                    "INSERT OR REPLACE INTO settings (key, value) VALUES ('legacy_pool_imported', '1')"
                )
            conn.commit()


# ==============================================================================
# EXTRACTION & DÉCODAGE (TELEGRAM + SOURCES ALTERNATIVES)
# ==============================================================================
def _is_plausible_handle(name: str) -> bool:
    if not name or len(name) < 5 or len(name) > 32:
        return False
    low = name.lower()
    if low in BAD_HANDLES or low.endswith("bot"):
        return False
    return bool(re.match(r"^[a-zA-Z][a-zA-Z0-9_]{4,31}$", name))


def fetch_directory_channels() -> set[str]:
    discovered = set()

    def _fetch_one(url: str) -> set[str]:
        if STOP_CYCLE_EVENT.is_set():
            return set()
        out = set()
        try:
            raw = fetch_url_text(url, timeout=12, max_bytes=4 * 1024 * 1024)
            if url.endswith((".py", ".php")):
                pattern = r'(?:t\.me/(?:s/)?|@|[\"\x27])([a-zA-Z][a-zA-Z0-9_]{4,31})(?:[\"\x27/?#])'
            else:
                pattern = r'(?:t\.me/(?:s/)?|@|\"|\x27|\b)([a-zA-Z][a-zA-Z0-9_]{4,31})(?=\"|\x27|\b|,|\s)'
            for match in re.findall(pattern, raw):
                if _is_plausible_handle(match):
                    out.add(match)
        except Exception:
            pass
        return out

    with ThreadPoolExecutor(max_workers=12) as ex:
        for res in ex.map(_fetch_one, CHANNEL_DIRECTORIES):
            discovered.update(res)
    return discovered


def decode_possible_base64(text: str) -> str:
    decoded_chunks = []
    stripped = text.strip()
    if "://" not in stripped and len(stripped) > 32:
        full_dec = _b64_decode_flexible(stripped)
        if full_dec and "://" in full_dec:
            decoded_chunks.append(full_dec)
    for b64_str in BASE64_BLOCK_REGEX.findall(text):
        dec = _b64_decode_flexible(b64_str)
        if dec and "://" in dec:
            decoded_chunks.append(dec)
    return "\n".join(decoded_chunks)


def extract_links_from_html(raw_html: str) -> tuple[list[str], set[str], set[str]]:
    clean_text = html.unescape(raw_html)
    clean_text = clean_text.replace("\\/", "/").replace("\\u0026", "&").replace("\\n", "\n")
    clean_text = re.sub(r"<br\s*/?>|</p>|</div>|</code>|</pre>", "\n", clean_text)
    clean_text = re.sub(r"<[^>]+>", " ", clean_text)

    extra_decoded = decode_possible_base64(clean_text)
    full_corpus = clean_text + "\n" + extra_decoded

    found = URI_REGEX.findall(full_corpus)
    valid = []
    for raw in found:
        link = clean_extracted_uri(raw)
        if len(link) > 18 and ("@" in link or link.startswith(("vmess://", "ssr://"))):
            valid.append(link)

    new_channels = set()
    has_configs = len(valid) > 0
    for candidate in TG_MENTION_REGEX.findall(clean_text):
        if not _is_plausible_handle(candidate):
            continue
        low = candidate.lower()
        if has_configs or any(kw in low for kw in RELEVANT_KEYWORDS):
            new_channels.add(candidate)

    paste_urls = set()
    for p_url in PASTE_URL_REGEX.findall(clean_text):
        paste_urls.add(clean_extracted_uri(p_url))

    return valid, new_channels, paste_urls


def fetch_telegram_channel(channel: str, pages_per_channel: int, patience: int = 3, is_known=None) -> tuple[str, list[str], set[str], set[str], bool]:
    results = []
    discovered = set()
    paste_urls = set()
    next_url = f"s/{channel}"
    had_error = False
    useless = 0  # pages d'affilée sans config nouvelle : inutile de remonter 100 pages d'un canal hors sujet ou déjà lu

    for _ in range(pages_per_channel):
        if not next_url or STOP_CYCLE_EVENT.is_set():
            break
        try:
            page_html = channel_discovery.tg_page(next_url)
            page_links, page_channels, page_pastes = extract_links_from_html(page_html)
            results.extend(page_links)
            discovered.update(page_channels)
            paste_urls.update(page_pastes)
            fresh = any(not is_known(l) for l in page_links) if is_known else bool(page_links)
            useless = 0 if fresh else useless + 1
            if useless >= patience:
                break

            before_match = re.search(r'data-before="(\d+)"', page_html)
            if before_match:
                next_url = f"s/{channel}?before={before_match.group(1)}"
            else:
                next_url = None
        except Exception:
            had_error = True
            break

    return channel, results, discovered, paste_urls, had_error


def _extract_by_content_type(url: str, body: str) -> tuple[list[str], set[str], set[str]]:
    low_url = url.lower()
    links = []
    chs = set()
    pastes = set()

    if low_url.endswith((".yaml", ".yml")) or ("proxies:" in body and "server:" in body and "://" not in body[:3000]):
        links.extend(alt_extractors.extract_from_clash_yaml(body))
    elif '"outbounds"' in body:
        links.extend(alt_extractors.extract_from_singbox_json(body))

    plain_links, plain_chs, plain_pastes = extract_links_from_html(body)
    links.extend(plain_links)
    chs.update(plain_chs)
    pastes.update(plain_pastes)
    return links, chs, pastes


def fetch_node_blog(url: str) -> tuple[list[str], set[str], set[str], bool]:
    """Récupère les derniers articles d'un blog/API de nœuds et télécharge leurs abonnements du jour."""
    try:
        body = fetch_url_text(url, timeout=12, max_bytes=2 * 1024 * 1024)
    except Exception:
        return [], set(), set(), True

    sub_urls = []
    if "wp-json" in url:
        clean_body = body.replace("\\/", "/")
        sub_urls = re.findall(r'https?://[^\s\"<>]+\.(?:txt|yaml|yml|json)', clean_body)
    else:
        hrefs = re.findall(r'href=[\"\x27]([^\"\x27]+)[\"\x27]', body)
        articles = [
            urllib.parse.urljoin(url, h)
            for h in hrefs
            if re.search(r'(?:free-node/\d|\d{4}/\d{2}/|/\d{8}\.html?)', h) and "/tags/" not in h
        ]
        for art_url in list(dict.fromkeys(articles))[:2]:
            if STOP_CYCLE_EVENT.is_set():
                break
            try:
                art_html = fetch_url_text(art_url, timeout=12, max_bytes=2 * 1024 * 1024)
                sub_urls.extend(re.findall(r'https?://[^\s\"<>]+\.(?:txt|yaml|yml|json)', art_html))
            except Exception:
                continue

    all_links = []
    all_chs = set()
    all_pastes = set()
    for s_url in list(dict.fromkeys(sub_urls))[:10]:
        if STOP_CYCLE_EVENT.is_set():
            break
        try:
            s_body = fetch_url_text(s_url, timeout=12, max_bytes=4 * 1024 * 1024)
            lks, chs, psts = _extract_by_content_type(s_url, s_body)
            all_links.extend(lks)
            all_chs.update(chs)
            all_pastes.update(psts)
        except Exception:
            continue

    return all_links, all_chs, all_pastes, False


def fetch_alt_source(url: str, kind: str) -> tuple[str, list[str], set[str], set[str], bool]:
    if kind in vpn_sites.KINDS:
        try:
            links = vpn_sites.fetch(url, kind, STOP_CYCLE_EVENT.is_set, alt_extractors.extract_from_clash_yaml)
            return url, links, set(), set(), False
        except Exception:
            return url, [], set(), set(), True

    if kind == "node_blog":
        links, chs, pastes, err = fetch_node_blog(url)
        return url, links, chs, pastes, err

    try:
        body = fetch_url_text(url, timeout=15, max_bytes=MAX_ALT_DOWNLOAD_BYTES)
    except Exception:
        return url, [], set(), set(), True

    if kind == "clash_yaml":
        links = alt_extractors.extract_from_clash_yaml(body)
        plain, chs, pastes = extract_links_from_html(body)
        return url, links + plain, chs, pastes, False

    if kind == "singbox_json":
        links = alt_extractors.extract_from_singbox_json(body)
        plain, chs, pastes = extract_links_from_html(body)
        return url, links + plain, chs, pastes, False

    links, chs, pastes = _extract_by_content_type(url, body)
    return url, links, chs, pastes, False


def fetch_paste_url(url: str) -> tuple[str, list[str], set[str]]:
    target = url
    if ("rentry.co/" in url or "rentry.org/" in url) and not url.rstrip("/").endswith("/raw"):
        target = url.rstrip("/") + "/raw"
    try:
        body = fetch_url_text(target, timeout=10, max_bytes=2 * 1024 * 1024)
        links, chs, _ = extract_links_from_html(body)
        return url, links, chs
    except Exception:
        return url, [], set()


# ==============================================================================
# CYCLE DE COLLECTE (CRÉE UN NOUVEAU FICHIER SANS JAMAIS REPRENDRE LES MÊMES)
# ==============================================================================
MAX_REPOS_PER_CYCLE = 30


def pick_channels(conn, limit):
    """Ordre de scan : canaux qui donnent déjà des configs, puis ceux qui en montrent dans leur aperçu,
    puis ceux au nom évocateur, et enfin les autres. Renvoie [(nom, pages vides tolérées)]."""
    rows = conn.execute("""SELECT name, total_found, hot FROM channels WHERE enabled = 1 AND COALESCE(valid, 1) = 1
                           ORDER BY COALESCE(last_scanned_at, '') ASC, total_found DESC, name ASC""").fetchall()
    groups = ([], [], [], [])
    for r in rows:
        g = 0 if r["total_found"] else 1 if r["hot"] else 2 if channel_discovery.TOPIC.search(r["name"]) else 3
        groups[g].append((r["name"], (4, 4, 3, 1)[g]))
    return [x for g in groups for x in g][:limit], len(groups[0])


def pick_alt_sources(rows):
    """Les grosses sources (dépôts entiers, listes paginées) tournent : 30 dépôts par cycle, 6 h entre deux lectures."""
    def older(r, hours):
        limit = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - hours * 3600))
        return (r["last_scanned_at"] or "").replace("T", " ") < limit
    out, repos = [], 0
    for r in rows:
        if r["kind"] == "vpn_repo":
            if repos >= MAX_REPOS_PER_CYCLE or not older(r, 6):
                continue
            repos += 1
        elif (r["kind"] == "vpn_pages" and not older(r, 6)) or (r["kind"] == "vpn_site" and not older(r, 1)):
            continue
        out.append((r["url"], r["name"], r["kind"]))
    return out


def run_scrape_cycle(trigger: str = "auto"):
    if not CYCLE_LOCK.acquire(blocking=False):
        return False

    STOP_CYCLE_EVENT.clear()
    start_time = time.time()
    cfg = get_settings()
    max_channels = max(1, int(cfg.get("max_channels_per_cycle", "2500")))
    pages_per_ch = max(1, int(cfg.get("pages_per_channel", "3")))
    max_workers = max(1, min(1500, int(cfg.get("max_workers", "45"))))
    create_empty = cfg.get("create_empty_batch", "0") == "1"
    include_alt = cfg.get("include_alt_sources", "1") == "1"
    follow_pastes = cfg.get("follow_paste_links", "1") == "1"

    with STATE_LOCK:
        STATE["running_cycle"] = True
        STATE["cycle_started_at"] = now_iso()
        STATE["cycle_phase"] = "directories"
        STATE["channels_total"] = 0
        STATE["channels_done"] = 0
        STATE["new_found_current"] = 0
        STATE["dups_skipped_current"] = 0

    try:
        add_log(f"Démarrage d'un nouveau cycle ({trigger})...")

        # 1. Enrichissement annuaires communautaires
        dir_channels = fetch_directory_channels()
        ts = now_iso()
        if dir_channels:
            with DB_WRITE_LOCK:
                with get_db() as conn:
                    conn.executemany(
                        "INSERT OR IGNORE INTO channels (name, source, enabled, added_at) VALUES (?, 'directory', 1, ?)",
                        [(ch, ts) for ch in dir_channels],
                    )
                    conn.commit()

        # 2. Rotation intelligente : canaux jamais scannés ou scannés le plus anciennement
        with get_db() as conn:
            existing_fps = {row[0] for row in conn.execute("SELECT fp FROM known_fps")}  # tout ce qui a déjà été vu, même supprimé
            target_channels, n_prod = pick_channels(conn, max_channels)
            total_known = conn.execute("SELECT COUNT(*) FROM channels").fetchone()[0]

            alt_rows = (
                conn.execute(
                    "SELECT url, name, kind, last_scanned_at FROM alt_sources WHERE enabled = 1 ORDER BY COALESCE(last_scanned_at, '') ASC"
                ).fetchall()
                if include_alt
                else []
            )
            target_alts = pick_alt_sources(alt_rows)

        with STATE_LOCK:
            STATE["cycle_phase"] = "scraping"
            STATE["channels_total"] = len(target_channels) + len(target_alts)

        add_log(
            f"Base : {total_known} canaux | Déjà vus : {len(existing_fps)} configs | Scan de {len(target_channels)} canaux Telegram + {len(target_alts)} sources alternatives..."
        )

        new_nodes = {}  # fp -> (uri, proto, host, port, source_label)
        newly_discovered = set()
        discovered_pastes = set()
        productive_channels = set()
        duplicates_skipped = 0
        channel_updates = []  # (name, found_new_count, had_error)
        alt_updates = []      # (url, found_new_count, had_error)

        def ingest_links(links: list[str], source_label: str) -> int:
            nonlocal duplicates_skipped
            added_cnt = 0
            for link in links:
                fp, proto, host, port = canonicalize_node(link)
                if fp[:16] in existing_fps or fp in new_nodes:
                    duplicates_skipped += 1
                else:
                    new_nodes[fp] = (link, proto, host, port, source_label)
                    added_cnt += 1
            return added_cnt

        ovpn_new = {}

        def on_end(ovpn, handles):
            ovpn_new.update(ovpn)
            newly_discovered.update(handles)

        # les canaux productifs d'abord, puis les autres sources, puis le reste des canaux
        tg = [("tg", ch, ch, pat) for ch, pat in target_channels]
        items = tg[:n_prod] + [("alt", u, name, k) for u, name, k in target_alts] + tg[n_prod:]
        for stype, key, label, new, dup, found_chs, pastes, had_error in cycle_workers.collect(
                items, max_workers, pages_per_ch, STOP_CYCLE_EVENT.is_set, on_end):
            newly_discovered.update(found_chs)
            discovered_pastes.update(pastes)
            added = 0
            src = label if stype == "tg" else f"alt:{label}"
            for fp, node in new.items():
                if fp in new_nodes:
                    dup += 1
                else:
                    new_nodes[fp] = (*node, src)
                    added += 1
            duplicates_skipped += dup
            if added:
                productive_channels.add(label)
            (channel_updates if stype == "tg" else alt_updates).append((key, added, 1 if had_error else 0))
            with STATE_LOCK:
                STATE["channels_done"] += 1
                STATE["new_found_current"] = len(new_nodes)
                STATE["dups_skipped_current"] = duplicates_skipped

        # 2b. Suivi des liens Telegraph / Rentry / Gist / Pastebin trouvés dans les posts
        if follow_pastes and discovered_pastes and not STOP_CYCLE_EVENT.is_set():
            paste_batch = list(discovered_pastes)[:MAX_PASTE_FOLLOW_PER_CYCLE]
            with STATE_LOCK:
                STATE["cycle_phase"] = "pastes"
                STATE["channels_total"] += len(paste_batch)
            with ThreadPoolExecutor(max_workers=15) as executor:
                for p_url, p_links, p_chs in executor.map(fetch_paste_url, paste_batch):
                    newly_discovered.update(p_chs)
                    host_lbl = urllib.parse.urlsplit(p_url).netloc or "paste"
                    ingest_links(p_links, f"paste:{host_lbl}")
                    with STATE_LOCK:
                        STATE["channels_done"] += 1
                        STATE["new_found_current"] = len(new_nodes)
                        STATE["dups_skipped_current"] = duplicates_skipped

        with STATE_LOCK:
            STATE["cycle_phase"] = "saving"

        elapsed = round(time.time() - start_time, 2)
        end_ts = now_iso()

        ovpn_new.update(vpn_sites.drain_ovpn())
        newly_discovered |= vpn_sites.drain_handles()

        # 3. Enregistrement en base + création d'un NOUVEAU fichier unique
        created_filename = None
        batch_id = None
        proto_counts = {}
        for _, proto, _, _, _ in new_nodes.values():
            proto_counts[proto] = proto_counts.get(proto, 0) + 1

        with DB_WRITE_LOCK:
            with get_db() as conn:
                if ovpn_new:
                    conn.executemany("INSERT OR REPLACE INTO ovpn_files (uri, content, seen_at) VALUES (?, ?, ?)",
                                     [(u, zlib.compress(t.encode("utf-8")), end_ts) for u, t in ovpn_new.items()])
                if newly_discovered:
                    conn.executemany(
                        "INSERT OR IGNORE INTO channels (name, source, enabled, added_at) VALUES (?, 'discovered', 1, ?)",
                        [(ch, end_ts) for ch in newly_discovered],
                    )
                for ch_name, ch_new, had_err in channel_updates:
                    conn.execute(
                        """
                        UPDATE channels
                        SET last_scanned_at = ?,
                            last_new_count = ?,
                            total_found = total_found + ?,
                            scan_count = scan_count + 1,
                            error_count = error_count + ?
                        WHERE name = ?
                        """,
                        (end_ts, ch_new, ch_new, had_err, ch_name),
                    )
                for alt_url, alt_new, had_err in alt_updates:
                    conn.execute(
                        """
                        UPDATE alt_sources
                        SET last_scanned_at = ?,
                            last_new_count = ?,
                            total_found = total_found + ?,
                            scan_count = scan_count + 1,
                            error_count = error_count + ?
                        WHERE url = ?
                        """,
                        (end_ts, alt_new, alt_new, had_err, alt_url),
                    )

                if new_nodes or create_empty:
                    os.makedirs(EXTRACTIONS_DIR, exist_ok=True)
                    next_num = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM batches").fetchone()[0]
                    file_ts = time.strftime("%Y-%m-%d_%H-%M-%S")
                    created_filename = f"configs_{next_num:04d}_{file_ts}.txt"
                    rel_path = f"extractions/{created_filename}"
                    dest_path = os.path.join(EXTRACTIONS_DIR, created_filename)
                    tmp_path = dest_path + ".tmp"
                    with open(tmp_path, "w", encoding="utf-8") as f:
                        f.write("\n".join(item[0] for item in new_nodes.values()))
                        if new_nodes:
                            f.write("\n")
                    os.replace(tmp_path, dest_path)

                    cur = conn.execute(
                        """
                        INSERT INTO batches (
                            filename, rel_path, created_at, node_count, duplicates_skipped,
                            scanned_channels, productive_channels, duration_sec, protocols_json, is_legacy, note
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                        """,
                        (
                            created_filename,
                            rel_path,
                            end_ts,
                            len(new_nodes),
                            duplicates_skipped,
                            len(channel_updates) + len(alt_updates),
                            len(productive_channels),
                            elapsed,
                            json.dumps(proto_counts),
                            f"Cycle {trigger}",
                        ),
                    )
                    batch_id = cur.lastrowid

                    if new_nodes:
                        conn.executemany(
                            """
                            INSERT OR IGNORE INTO seen_configs
                            (fingerprint, raw_uri, protocol, host, port, source_channel, batch_id, first_seen_at, status)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'active')
                            """,
                            [
                                (fp, uri, proto, host, port, src, batch_id, end_ts)
                                for fp, (uri, proto, host, port, src) in new_nodes.items()
                            ],
                        )
                conn.commit()

        summary = {
            "finished_at": end_ts,
            "duration_sec": elapsed,
            "new_count": len(new_nodes),
            "duplicates_skipped": duplicates_skipped,
            "scanned_channels": len(channel_updates) + len(alt_updates),
            "productive_channels": len(productive_channels),
            "filename": created_filename,
            "batch_id": batch_id,
            "stopped_early": STOP_CYCLE_EVENT.is_set(),
        }

        if created_filename:
            add_log(
                f"Terminé en {elapsed}s -> {len(new_nodes)} NOUVELLES configs dans extractions/{created_filename} | {duplicates_skipped} doublons ignorés | {len(productive_channels)} sources productives."
            )
        else:
            add_log(
                f"Terminé en {elapsed}s -> 0 nouvelle config ({duplicates_skipped} doublons ignorés), aucun fichier vide créé."
            )

        with STATE_LOCK:
            STATE["last_cycle_at"] = end_ts
            STATE["last_cycle_summary"] = summary

        cfg = get_settings()
        if new_nodes and cfg.get("gh_auto") == "1" and cfg.get("gh_repo"):
            links = [node[0] for node in new_nodes.values()]
            threading.Thread(target=github_send, args=("links", links, f"cycle {end_ts[:16]}"), daemon=True).start()

        return True
    except Exception as e:
        add_log(f"Erreur durant le cycle : {e}", "error")
        return False
    finally:
        with STATE_LOCK:
            STATE["running_cycle"] = False
            STATE["cycle_phase"] = "idle"
        CYCLE_LOCK.release()


_STATUS_CACHE = {"t": 0, "payload": None, "every": 6}
_STATUS_LOCK = threading.Lock()


def refresh_status():
    """Recalcule les totaux en arrière-plan : le tableau de bord répond toujours tout de suite."""
    if not _STATUS_LOCK.acquire(blocking=False):
        return

    def job():
        t = time.time()
        try:
            c = http.client.HTTPConnection("127.0.0.1", HTTP_PORT, timeout=120)
            c.request("GET", "/api/status?fresh=1")
            c.getresponse().read()
        except Exception:
            pass
        finally:
            _STATUS_CACHE["every"] = max(6, min(60, 5 * (time.time() - t)))
            _STATUS_LOCK.release()
    threading.Thread(target=job, daemon=True).start()
_VCAT_CACHE = {"t": 0, "v": {}, "chan": {}, "hosts": 0}
DISCOVER_LOCK = threading.Lock()


def run_discovery():
    if not DISCOVER_LOCK.acquire(blocking=False):
        return
    try:
        with STATE_LOCK:
            STATE["discovering"] = True
        tok = get_settings().get("github_token", "")
        handles, srcs = set(), []
        steps = [
            ("GitHub", lambda: (channel_discovery.discover_github(tok, log=add_log), [])),
            ("Sites VPN et dépôts", lambda: discover_vpn_sites(tok)),
            ("GitLab", lambda: channel_discovery.discover_gitlab(log=add_log)),
            ("Gists", lambda: channel_discovery.discover_gists(log=add_log)),
            ("Annuaires", lambda: (fetch_directory_channels(), [])),
        ]
        def web():
            hs, urls = channel_discovery.discover_web(log=add_log)
            hs2, ss = channel_discovery.crawl_pages(urls, log=add_log)
            return hs | hs2, ss
        steps.append(("Moteurs de recherche", web))
        for label, fn in steps:
            try:
                add_log(f"Découverte : {label}...")
                hs, ss = fn()
                handles |= set(hs)
                srcs += list(ss)
            except Exception as e:
                add_log(f"Découverte {label} en erreur : {e}", "warn")
        try:
            with get_db() as conn:
                known_urls = [r[0] for r in conn.execute("SELECT url FROM alt_sources").fetchall()]
            srcs += channel_discovery.expand_siblings(known_urls + [u for _, u, _ in srcs], tok, log=add_log)
        except Exception as e:
            add_log(f"Expansion dépôts en erreur : {e}", "warn")
        srcs += channel_discovery.drain_sources()
        srcs += channel_discovery.social_sources()
        ts = now_iso()
        with DB_WRITE_LOCK:
            with get_db() as conn:
                b = conn.execute("SELECT COUNT(*) FROM channels").fetchone()[0]
                conn.executemany("INSERT OR IGNORE INTO channels (name, source, enabled, added_at) VALUES (?, 'web', 1, ?)",
                                 [(c, ts) for c in handles])
                a = conn.execute("SELECT COUNT(*) FROM channels").fetchone()[0]
                ba = conn.execute("SELECT COUNT(*) FROM alt_sources").fetchone()[0]
                conn.executemany("INSERT OR IGNORE INTO alt_sources (url, name, kind, enabled, added_at) VALUES (?, ?, ?, 1, ?)",
                                 [(u, n, k, ts) for n, u, k in srcs])
                aa = conn.execute("SELECT COUNT(*) FROM alt_sources").fetchone()[0]
                conn.commit()
        add_log(f"Découverte terminée : +{a - b} canaux candidats, +{aa - ba} sources alternatives.")
    finally:
        with STATE_LOCK:
            STATE.pop("discovering", None)
        DISCOVER_LOCK.release()


def discover_vpn_sites(tok):
    """Sites type VPN Gate + dépôts GitHub, chacun testé avant d'être ajouté."""
    with get_db() as conn:
        known = [r[0] for r in conn.execute("SELECT url FROM alt_sources").fetchall()]
    clash = alt_extractors.extract_from_clash_yaml
    sites = [u for u in known if "raw.githubusercontent" not in u and "//github.com" not in u and "/api/" not in u]
    srcs = vpn_sites.discover_sites(sites, clash, add_log, workers=channel_discovery.w(24))
    srcs += vpn_sites.discover_repos(tok, known, clash, add_log)
    return vpn_sites.drain_handles(), srcs


def run_sites_discovery():
    if not DISCOVER_LOCK.acquire(blocking=False):
        return
    try:
        with STATE_LOCK:
            STATE["discovering"] = True
        handles, srcs = set(), []
        tok = get_settings().get("github_token", "")
        for label, fn in (("sites VPN et dépôts GitHub", lambda: discover_vpn_sites(tok)),
                          ("GitLab", lambda: channel_discovery.discover_gitlab(log=add_log)),
                          ("Gists", lambda: channel_discovery.discover_gists(log=add_log))):
            try:
                add_log(f"Recherche de sources : {label}...")
                hs, ss = fn()
                handles |= set(hs)
                srcs += list(ss)
            except Exception as e:
                add_log(f"Recherche {label} en erreur : {e}", "warn")
        ts = now_iso()
        with DB_WRITE_LOCK:
            with get_db() as conn:
                b, ba = (conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("channels", "alt_sources"))
                conn.executemany("INSERT OR IGNORE INTO channels (name, source, enabled, added_at) VALUES (?, 'web', 1, ?)", [(c, ts) for c in handles])
                conn.executemany("INSERT OR IGNORE INTO alt_sources (url, name, kind, enabled, added_at) VALUES (?, ?, ?, 1, ?)", [(u, n, k, ts) for n, u, k in srcs])
                a, aa = (conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("channels", "alt_sources"))
                conn.commit()
        add_log(f"Recherche terminée : +{aa - ba} sources VPN testées, +{a - b} canaux Telegram à valider.")
    finally:
        with STATE_LOCK:
            STATE.pop("discovering", None)
        DISCOVER_LOCK.release()


def github_send(what, links=None, label=""):
    """Envoie vers GitHub en arrière-plan : « links » (3 fichiers) ou « code » (le projet)."""
    cfg = get_settings()
    token = cfg.get("gh_push_token") or cfg.get("github_token", "")
    repo = cfg.get("gh_repo", "")
    with STATE_LOCK:
        STATE["github"] = {"state": "running", "message": "Envoi vers GitHub…", "urls": (STATE.get("github") or {}).get("urls")}
    try:
        if not repo:
            raise github_sync.GitHubError("Indique ton dépôt GitHub dans Paramètres.")
        if what == "code":
            r = github_sync.publish_code(token, repo, BASE_DIR)
            msg = f"Code du projet envoyé sur GitHub ({r['files']} fichiers)." if r["changed"] else "Code déjà à jour sur GitHub."
            urls = (STATE.get("github") or {}).get("urls")
        else:
            if links is None:
                with get_db() as conn:
                    row = conn.execute("SELECT MAX(batch_id) FROM seen_configs").fetchone()
                    links = [x[0] for x in conn.execute(
                        "SELECT raw_uri FROM seen_configs WHERE batch_id = ? AND status = 'active'", (row[0],))] if row and row[0] else []
                label = label or "dernier lot"
            if not links:
                raise github_sync.GitHubError("Aucun lien à envoyer : lance d'abord un cycle.")
            r = github_sync.publish_links(token, repo, links, label)
            urls = r["urls"]
            msg = f"GitHub mis à jour : {r['kept']} liens répartis dans 3 fichiers"
            msg += f" ({r['skipped']} en trop pour 3 × 15 Mo, non envoyés)." if r["skipped"] else "."
        if getattr(github_sync.USED_DIRECT, "v", False):
            msg += " (le proxy coupait : envoi fini en direct)"
        add_log(msg)
        with STATE_LOCK:
            STATE["github"] = {"state": "ok", "message": msg, "urls": urls}
    except github_sync.GitHubError as e:
        add_log(f"Envoi GitHub impossible : {e}", "error")
        with STATE_LOCK:
            STATE["github"] = {"state": "error", "message": str(e), "urls": (STATE.get("github") or {}).get("urls")}
    except Exception as e:
        add_log(f"Envoi GitHub en erreur : {e}", "error")
        with STATE_LOCK:
            STATE["github"] = {"state": "error", "message": f"Erreur : {e}", "urls": None}


def wipe_extracted():
    """Supprime tout ce qui a été extrait (configs, lots, fichiers, tests d'IP, fichiers OpenVPN, proxys).
    Garde les canaux, les sources, les réglages et la mémoire anti-doublon : rien de déjà vu ne reviendra."""
    if not CYCLE_LOCK.acquire(blocking=False):
        return
    try:
        with DB_WRITE_LOCK:
            with get_db() as conn:
                n = conn.execute("SELECT COUNT(*) FROM seen_configs").fetchone()[0]
                for t in ("seen_configs", "batches", "host_info", "ovpn_files", "proxies"):
                    conn.execute(f"DELETE FROM {t}")
                conn.execute("UPDATE channels SET n_mobile=0, n_resi=0, n_dc=0, n_vpn=0")
                conn.execute("UPDATE alt_sources SET n_mobile=0, n_resi=0, n_dc=0, n_vpn=0")
                conn.commit()
            files = 0
            for f in os.listdir(EXTRACTIONS_DIR):
                if re.fullmatch(r"configs_\d+_[\d_-]+\.txt(\.tmp)?", f):
                    os.remove(os.path.join(EXTRACTIONS_DIR, f))
                    files += 1
            with get_db() as conn:
                conn.execute("VACUUM")   # rend la place sur le disque
        with STATE_LOCK:
            STATE["last_cycle_summary"] = None
        _STATUS_CACHE["t"] = 0
        _VCAT_CACHE["t"] = 0
        add_log(f"Vidage : {n} configs et {files} fichiers supprimés. Canaux, sources et mémoire anti-doublon gardés.", "warn")
    except Exception as e:
        add_log(f"Vidage en erreur : {e}", "error")
    finally:
        CYCLE_LOCK.release()


def run_proxy_discovery():
    if not DISCOVER_LOCK.acquire(blocking=False):
        return
    try:
        with STATE_LOCK:
            STATE["discovering"] = True
        add_log("Découverte canaux proxy (mobile / résidentiel / datacenter)...")
        found = channel_discovery.discover_proxy_channels(log=add_log)
        ts = now_iso()
        with DB_WRITE_LOCK:
            with get_db() as conn:
                b = conn.execute("SELECT COUNT(*) FROM channels").fetchone()[0]
                for h, cat in found.items():
                    cat = channel_discovery.guess_category(h) or cat
                    conn.execute("INSERT OR IGNORE INTO channels (name, source, enabled, added_at, category) VALUES (?, 'proxy-web', 1, ?, ?)", (h, ts, cat))
                    conn.execute("UPDATE channels SET category=? WHERE name=? AND category='vpn'", (cat, h))
                # étiquetage heuristique des canaux déjà connus
                for (n,) in conn.execute("SELECT name FROM channels WHERE category='vpn'").fetchall():
                    g = channel_discovery.guess_category(n)
                    if g and re.search(r"proxy|proxies|socks|mobile|resi|4g|lte|datacenter", n, re.I):
                        conn.execute("UPDATE channels SET category=? WHERE name=?", (g, n))
                a = conn.execute("SELECT COUNT(*) FROM channels").fetchone()[0]
                conn.commit()
        add_log(f"Canaux proxy : +{a - b} nouveaux candidats.")
    finally:
        with STATE_LOCK:
            STATE.pop("discovering", None)
        DISCOVER_LOCK.release()


SNOW_LOCK = threading.Lock()
SNOW_STOP = threading.Event()


def _expand_channel(name):
    try:
        body = channel_discovery.tg_page(f"s/{name}", timeout=8)
        # un canal hors sujet ne sert pas à en trouver d'autres : sinon la croissance dérive vers n'importe quoi
        return name, channel_discovery.extract_handles(body) if channel_discovery.on_topic(name, body) else set()
    except Exception:
        return name, None


SNOW_BUDGET_SEC = 600  # la croissance auto s'arrête d'elle-même après 10 minutes


def run_snowball(rounds: int = 6, validate_per_round: int = 6000, expand_per_round: int = 4000):
    """Boucle de croissance : valide les candidats, explore les canaux valides, ajoute les canaux cités."""
    if not SNOW_LOCK.acquire(blocking=False):
        return
    SNOW_STOP.clear()
    unlimited = rounds <= 0
    idle_rounds = 0
    deadline = time.time() + SNOW_BUDGET_SEC
    stop_fn = lambda: SNOW_STOP.is_set() or time.time() > deadline
    try:
        r = 0
        while unlimited or r < rounds:
            r += 1
            if stop_fn():
                if time.time() > deadline:
                    add_log("Croissance : limite de 10 minutes atteinte, arrêt.")
                break
            with STATE_LOCK:
                STATE["snowball"] = {"round": r, "rounds": ("∞" if unlimited else rounds), "step": "validation"}
            run_validation(validate_per_round, False, should_stop=stop_fn)
            if stop_fn():
                if time.time() > deadline:
                    add_log("Croissance : limite de 10 minutes atteinte, arrêt.")
                break
            with STATE_LOCK:
                STATE["snowball"] = {"round": r, "rounds": ("∞" if unlimited else rounds), "step": "exploration"}
            with get_db() as conn:
                names = [x[0] for x in conn.execute(
                    "SELECT name FROM channels WHERE valid=1 AND expanded=0 ORDER BY total_found DESC LIMIT ?", (expand_per_round,)).fetchall()]
            if not names:
                add_log(f"Croissance tour {r} : aucun canal valide à explorer.")
                with get_db() as conn:
                    pending = conn.execute("SELECT COUNT(*) FROM channels WHERE valid IS NULL").fetchone()[0]
                idle_rounds = idle_rounds + 1 if pending == 0 else 0
                if idle_rounds >= 1:
                    add_log("Croissance terminée : plus rien à valider ni à explorer.")
                    break
                continue
            new_found, done = set(), []
            from concurrent.futures import as_completed
            with ThreadPoolExecutor(max_workers=channel_discovery.w(100)) as ex:
                futs = [ex.submit(_expand_channel, n) for n in names]
                for f in as_completed(futs):
                    n, hs = f.result()
                    if hs is not None:
                        done.append(n)
                        new_found |= hs
                    if stop_fn():
                        for ff in futs:
                            ff.cancel()
                        break
            ts = now_iso()
            with DB_WRITE_LOCK:
                with get_db() as conn:
                    b = conn.execute("SELECT COUNT(*) FROM channels").fetchone()[0]
                    conn.executemany("INSERT OR IGNORE INTO channels (name, source, enabled, added_at) VALUES (?, 'snowball', 1, ?)",
                                     [(c, ts) for c in new_found])
                    conn.executemany("UPDATE channels SET expanded=1 WHERE name=?", [(n,) for n in done])
                    conn.executemany("UPDATE channels SET hot=1 WHERE name=?", [(n,) for n in list(channel_discovery.HOT)])
                    conn.commit()
                    a = conn.execute("SELECT COUNT(*) FROM channels").fetchone()[0]
                    v = conn.execute("SELECT COUNT(*) FROM channels WHERE valid=1").fetchone()[0]
            add_log(f"Croissance tour {r}/{'∞' if unlimited else rounds} : {len(done)} canaux explorés, +{a - b} nouveaux candidats, {v} canaux valides au total.")
            idle_rounds = idle_rounds + 1 if (a - b) == 0 else 0
            if idle_rounds >= 2:
                add_log("Croissance terminée : 2 tours sans nouveau canal.")
                break
        _VCAT_CACHE["t"] = 0
    finally:
        with STATE_LOCK:
            STATE.pop("snowball", None)
        SNOW_LOCK.release()


VALIDATE_LOCK = threading.Lock()


def run_validation(limit: int = 3000, recheck: bool = False, should_stop=lambda: False):
    if not VALIDATE_LOCK.acquire(blocking=False):
        return
    try:
        with get_db() as conn:
            q = "SELECT name FROM channels WHERE " + ("1=1" if recheck else "valid IS NULL") + " ORDER BY (category = 'vpn'), total_found DESC"
            names = [r[0] for r in conn.execute(q).fetchall()]
            names = sorted(names, key=lambda n: not channel_discovery.TOPIC.search(n))[:limit]  # noms évocateurs d'abord
        if not names:
            add_log("Validation : rien à vérifier.")
            return
        add_log(f"Validation de {len(names)} canaux (aperçu public t.me/s)...")
        with STATE_LOCK:
            STATE["validating"] = {"done": 0, "total": len(names)}
        def prog(d, t):
            with STATE_LOCK:
                STATE["validating"] = {"done": d, "total": t}
        res = channel_discovery.validate_channels(names, workers=0, progress=prog, should_stop=should_stop)
        ok = bad = 0
        with DB_WRITE_LOCK:
            with get_db() as conn:
                for n, (valid, members) in res.items():
                    if valid is None:
                        continue
                    if valid:
                        ok += 1
                        conn.execute("UPDATE channels SET valid=1, members=? WHERE name=?", (members, n))
                    else:
                        bad += 1
                        conn.execute("UPDATE channels SET valid=0, enabled=0 WHERE name=?", (n,))
                conn.executemany("UPDATE channels SET hot=1 WHERE name=?", [(n,) for n in list(channel_discovery.HOT)])
                conn.commit()
        add_log(f"Validation terminée : {ok} valides, {bad} invalides (désactivés).")
    finally:
        with STATE_LOCK:
            STATE.pop("validating", None)
        VALIDATE_LOCK.release()


def background_worker():
    while True:
        cfg = get_settings()
        auto_enabled = cfg.get("auto_enabled", "1") == "1"
        interval = max(30, int(cfg.get("scrape_interval_sec", "900")))

        if auto_enabled:
            run_scrape_cycle(trigger="auto")
            _VCAT_CACHE["t"] = 0
            proxy_engine.run_vpn_classify(30000)  # classement auto des nouvelles configs
            cfg = get_settings()
            interval = max(30, int(cfg.get("scrape_interval_sec", "900")))

        with STATE_LOCK:
            STATE["next_run_ts"] = time.time() + interval if get_settings().get("auto_enabled", "1") == "1" else None

        WAKEUP_EVENT.clear()
        WAKEUP_EVENT.wait(timeout=interval)


# ==============================================================================
# SERVEUR HTTP + API REST POUR LE PANEL HTML
# ==============================================================================
class PanelHTTPServer(http.server.ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


class PanelHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _send_cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _send_json(self, data, status: int = 200):
        if getattr(self, "_status_capture", False):
            self._status_capture = False
            _STATUS_CACHE["payload"] = data
            _STATUS_CACHE["t"] = time.time()
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self._send_cors()
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_text(self, text: str | bytes, content_type: str = "text/plain; charset=utf-8", download_name: str | None = None):
        body = text if isinstance(text, bytes) else text.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self._send_cors()
        if download_name:
            safe_name = re.sub(r'[^a-zA-Z0-9._-]', "_", download_name)
            self.send_header("Content-Disposition", f'attachment; filename="{safe_name}"')
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(min(length, 10 * 1024 * 1024))
        return json.loads(raw.decode("utf-8"))

    def do_OPTIONS(self):
        self.send_response(204)
        self._send_cors()
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if path in ("/", "/panel.html"):
            if not os.path.exists(PANEL_FILE):
                self._send_text("panel.html introuvable", "text/plain; charset=utf-8")
                return
            with open(PANEL_FILE, "r", encoding="utf-8") as f:
                self._send_text(f.read(), "text/html; charset=utf-8")
            return

        if path == "/latest.txt":
            with get_db() as conn:
                row = conn.execute(
                    "SELECT filename, rel_path FROM batches WHERE is_legacy = 0 ORDER BY id DESC LIMIT 1"
                ).fetchone()
                if not row:
                    row = conn.execute("SELECT filename, rel_path FROM batches ORDER BY id DESC LIMIT 1").fetchone()
            if not row:
                self._send_text("", "text/plain; charset=utf-8")
                return
            target = os.path.join(BASE_DIR, row["rel_path"])
            if not os.path.exists(target):
                self._send_json({"error": "Dernier fichier introuvable"}, 404)
                return
            with open(target, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
            if qs.get("format", [""])[0] == "base64":
                content = base64.b64encode(content.encode("utf-8")).decode("ascii")
            dl = row["filename"] if qs.get("download", ["0"])[0] == "1" else None
            self._send_text(content, download_name=dl)
            return

        if path == "/ovpn.zip":
            import io
            import zipfile
            since = time.strftime("%Y-%m-%d", time.localtime(time.time() - 3 * 86400))
            with get_db() as conn:
                rows = conn.execute("""SELECT o.uri, o.content, h.country FROM ovpn_files o
                    LEFT JOIN host_info h ON h.host = substr(o.uri, 11, instr(substr(o.uri, 11), ':') - 1)
                    WHERE o.seen_at >= ? AND COALESCE(h.alive, 1) = 1 ORDER BY o.seen_at DESC LIMIT 5000""", (since,)).fetchall()
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                for r in rows:
                    m = re.match(r"openvpn://([^:/]+):(\d+)\?proto=(\w+)", r["uri"])
                    if m:
                        cc = re.sub(r"[^A-Za-z]", "", r["country"] or "") or "XX"
                        z.writestr(f"{cc}_{m.group(1)}_{m.group(3)}_{m.group(2)}.ovpn", zlib.decompress(r["content"]))
            self._send_text(buf.getvalue(), "application/zip", "serveurs_openvpn.zip")
            return

        if path == "/all.txt":
            proto = qs.get("protocol", [""])[0].strip().lower()
            vcat = qs.get("category", [""])[0].strip()
            with get_db() as conn:
                if vcat:
                    cond = "h.is_vpn=1" if vcat == "vpn" else "h.category=?"
                    prm = [] if vcat == "vpn" else [vcat]
                    if proto:
                        prm.append(proto)
                    rows = conn.execute(
                        f"SELECT s.raw_uri FROM seen_configs s JOIN host_info h ON h.host=s.host WHERE s.status='active' AND h.alive=1 AND {cond}"
                        + (" AND s.protocol=?" if proto else "") + " ORDER BY s.rowid DESC",
                        prm,
                    ).fetchall()
                elif proto:
                    rows = conn.execute(
                        "SELECT raw_uri FROM seen_configs WHERE status='active' AND protocol=? ORDER BY rowid DESC",
                        (proto,),
                    ).fetchall()
                else:
                    rows = conn.execute(
                        "SELECT raw_uri FROM seen_configs WHERE status='active' ORDER BY rowid DESC"
                    ).fetchall()
            content = "\n".join(r["raw_uri"] for r in rows)
            if qs.get("format", [""])[0] == "base64":
                content = base64.b64encode(content.encode("utf-8")).decode("ascii")
            dl = "all_configs.txt" if qs.get("download", ["0"])[0] == "1" else None
            self._send_text(content, download_name=dl)
            return

        if path == "/telegram_pool.txt":
            if os.path.exists(LEGACY_POOL_FILE):
                with open(LEGACY_POOL_FILE, "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read()
                if qs.get("format", [""])[0] == "base64":
                    content = base64.b64encode(content.encode("utf-8")).decode("ascii")
                dl = "telegram_pool.txt" if qs.get("download", ["0"])[0] == "1" else None
                self._send_text(content, download_name=dl)
            else:
                self._send_json({"error": "telegram_pool.txt introuvable"}, 404)
            return

        if path.startswith("/extractions/"):
            fname = urllib.parse.unquote(path[len("/extractions/"):])
            safe_name = os.path.basename(fname)
            full_path = os.path.realpath(os.path.join(EXTRACTIONS_DIR, safe_name))
            if not full_path.startswith(os.path.realpath(EXTRACTIONS_DIR) + os.sep) or not os.path.isfile(full_path):
                self._send_json({"error": "Fichier introuvable"}, 404)
                return
            with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
            if qs.get("format", [""])[0] == "base64":
                content = base64.b64encode(content.encode("utf-8")).decode("ascii")
            dl = safe_name if qs.get("download", ["0"])[0] == "1" else None
            self._send_text(content, download_name=dl)
            return

        if path == "/api/status":
            sc = _STATUS_CACHE
            if sc["payload"] and "fresh" not in qs:
                if time.time() - sc["t"] > sc["every"] and not STATE.get("running_cycle"):  # totaux recalculés après le cycle, jamais pendant
                    refresh_status()
                pl = dict(sc["payload"])
                with STATE_LOCK:
                    st = dict(STATE)
                nt = st.get("next_run_ts")
                st["next_run_in_sec"] = max(0, int(nt - time.time())) if nt else None
                pl["state"] = st
                _fs = get_settings()
                _fs["github_token"] = "set" if _fs.get("github_token") else ""; _fs["gh_push_token"] = "set" if _fs.get("gh_push_token") else ""
                _fs["proxy_url"] = "set" if _fs.get("proxy_url") else ""
                pl["settings"] = _fs
                pl["proxy_progress"] = dict(proxy_engine.PROGRESS)
                pl["vpn_progress"] = dict(proxy_engine.VPN_PROGRESS)
                with get_db() as conn:
                    pl["logs"] = [dict(r) for r in conn.execute(
                        "SELECT id, created_at, level, message FROM logs ORDER BY id DESC LIMIT 80").fetchall()]
                self._send_json(pl)
                return
            self._status_capture = True
            cfg = get_settings()
            cfg["github_token"] = "set" if cfg.get("github_token") else ""
            cfg["gh_push_token"] = "set" if cfg.get("gh_push_token") else ""
            cfg["proxy_url"] = "set" if cfg.get("proxy_url") else ""
            with get_db() as conn:
                total_seen = conn.execute("SELECT COUNT(*) FROM seen_configs").fetchone()[0]
                total_active = conn.execute("SELECT COUNT(*) FROM seen_configs WHERE status='active'").fetchone()[0]
                total_blocked = conn.execute("SELECT COUNT(*) FROM seen_configs WHERE status!='active'").fetchone()[0]
                total_batches = conn.execute("SELECT COUNT(*) FROM batches").fetchone()[0]
                new_batches = conn.execute("SELECT COUNT(*) FROM batches WHERE is_legacy=0").fetchone()[0]
                total_channels = conn.execute("SELECT COUNT(*) FROM channels").fetchone()[0]
                enabled_channels = conn.execute("SELECT COUNT(*) FROM channels WHERE enabled=1").fetchone()[0]
                productive_channels = conn.execute("SELECT COUNT(*) FROM channels WHERE total_found > 0").fetchone()[0]
                scanned_channels = conn.execute("SELECT COUNT(*) FROM channels WHERE last_scanned_at IS NOT NULL").fetchone()[0]
                valid_channels = conn.execute("SELECT COUNT(*) FROM channels WHERE valid = 1").fetchone()[0]
                invalid_channels = conn.execute("SELECT COUNT(*) FROM channels WHERE valid = 0").fetchone()[0]
                total_alts = conn.execute("SELECT COUNT(*) FROM alt_sources").fetchone()[0]
                enabled_alts = conn.execute("SELECT COUNT(*) FROM alt_sources WHERE enabled=1").fetchone()[0]
                productive_alts = conn.execute("SELECT COUNT(*) FROM alt_sources WHERE total_found > 0").fetchone()[0]
                proto_rows = conn.execute(
                    "SELECT protocol, COUNT(*) AS cnt FROM seen_configs WHERE status='active' GROUP BY protocol ORDER BY cnt DESC"
                ).fetchall()
                logs = [
                    dict(r)
                    for r in conn.execute(
                        "SELECT id, created_at, level, message FROM logs ORDER BY id DESC LIMIT 80"
                    ).fetchall()
                ]

            with get_db() as conn:
                px = {r[0] or "inconnu": r[1] for r in conn.execute("SELECT category, COUNT(*) FROM proxies WHERE alive=1 GROUP BY category").fetchall()}
                px_total = conn.execute("SELECT COUNT(*) FROM proxies").fetchone()[0]
                px_checked = conn.execute("SELECT COUNT(*) FROM proxies WHERE last_checked IS NOT NULL").fetchone()[0]
                chcat = {r[0]: {"total": r[1], "valid": r[2]} for r in conn.execute(
                    "SELECT category, COUNT(*), SUM(valid=1) FROM channels GROUP BY category").fetchall()}
            now_t = time.time()
            if now_t - _VCAT_CACHE["t"] > 120:
                with get_db() as conn:
                    v = {"vpn": 0}
                    for cat, vpn, n in conn.execute(
                            "SELECT h.category, h.is_vpn, SUM(s.n) FROM (SELECT host, COUNT(*) n FROM seen_configs WHERE status='active' GROUP BY host) s "
                            "CROSS JOIN host_info h ON h.host=s.host WHERE h.alive=1 GROUP BY 1, 2").fetchall():
                        v[cat or "inconnu"] = v.get(cat or "inconnu", 0) + n
                        v["vpn"] += n if vpn == 1 else 0
                    _VCAT_CACHE["v"] = v
                    _VCAT_CACHE["chan"] = {
                        "vpn": conn.execute("SELECT COUNT(*) FROM channels WHERE n_vpn>0").fetchone()[0] + conn.execute("SELECT COUNT(*) FROM alt_sources WHERE n_vpn>0").fetchone()[0],
                        "mobile": conn.execute("SELECT COUNT(*) FROM channels WHERE n_mobile>0").fetchone()[0] + conn.execute("SELECT COUNT(*) FROM alt_sources WHERE n_mobile>0").fetchone()[0],
                        "residential": conn.execute("SELECT COUNT(*) FROM channels WHERE n_resi>0").fetchone()[0] + conn.execute("SELECT COUNT(*) FROM alt_sources WHERE n_resi>0").fetchone()[0],
                        "datacenter": conn.execute("SELECT COUNT(*) FROM channels WHERE n_dc>0").fetchone()[0] + conn.execute("SELECT COUNT(*) FROM alt_sources WHERE n_dc>0").fetchone()[0]}
                    _VCAT_CACHE["hosts"] = conn.execute("SELECT COUNT(*) FROM host_info").fetchone()[0]
                _VCAT_CACHE["t"] = now_t
            with STATE_LOCK:
                st = dict(STATE)
                next_ts = st.get("next_run_ts")
                st["next_run_in_sec"] = max(0, int(next_ts - time.time())) if next_ts else None

            self._send_json(
                {
                    "state": st,
                    "settings": cfg,
                    "stats": {
                        "total_seen": total_seen,
                        "total_active": total_active,
                        "total_blocked": total_blocked,
                        "total_batches": total_batches,
                        "new_batches": new_batches,
                        "total_channels": total_channels,
                        "enabled_channels": enabled_channels,
                        "productive_channels": productive_channels,
                        "scanned_channels": scanned_channels,
                        "valid_channels": valid_channels,
                        "invalid_channels": invalid_channels,
                        "total_alt_sources": total_alts,
                        "enabled_alt_sources": enabled_alts,
                        "productive_alt_sources": productive_alts,
                        "protocols": {r["protocol"]: r["cnt"] for r in proto_rows},
                        "sources_valid": valid_channels + productive_alts,
                        "vpn_alive": _VCAT_CACHE["v"],
                        "vpn_sources": _VCAT_CACHE["chan"],
                        "vpn_hosts_checked": _VCAT_CACHE["hosts"],
                        "proxies_alive": px,
                        "proxies_total": px_total,
                        "proxies_checked": px_checked,
                        "channels_by_category": chcat,
                    },
                    "proxy_progress": dict(proxy_engine.PROGRESS),
                    "vpn_progress": dict(proxy_engine.VPN_PROGRESS),
                    "logs": logs,
                }
            )
            return

        if path == "/api/batches":
            with get_db() as conn:
                rows = conn.execute("SELECT * FROM batches ORDER BY id DESC").fetchall()
            items = []
            for r in rows:
                d = dict(r)
                target = os.path.join(BASE_DIR, d["rel_path"])
                d["file_exists"] = os.path.isfile(target)
                d["file_size"] = os.path.getsize(target) if d["file_exists"] else 0
                try:
                    d["protocols"] = json.loads(d.get("protocols_json") or "{}")
                except Exception:
                    d["protocols"] = {}
                d["url"] = f"/{d['rel_path']}"
                items.append(d)
            self._send_json({"batches": items})
            return

        if path == "/api/configs":
            limit = max(1, min(500, int(qs.get("limit", ["100"])[0])))
            offset = max(0, int(qs.get("offset", ["0"])[0]))
            proto = qs.get("protocol", [""])[0].strip().lower()
            q = qs.get("q", [""])[0].strip()
            batch_id = qs.get("batch_id", [""])[0].strip()
            status = qs.get("status", ["active"])[0].strip()
            vcat = qs.get("category", [""])[0].strip()

            where = ["1=1"]
            params = []
            if status in ("active", "blocked"):
                where.append("s.status = ?")
                params.append(status)
            if proto:
                where.append("s.protocol = ?")
                params.append(proto)
            if batch_id.isdigit():
                where.append("s.batch_id = ?")
                params.append(int(batch_id))
            if q:
                where.append("(s.raw_uri LIKE ? OR s.host LIKE ? OR s.source_channel LIKE ?)")
                like_q = f"%{q}%"
                params.extend([like_q, like_q, like_q])

            if vcat == "vpn":
                where.append("s.host IN (SELECT host FROM host_info WHERE alive=1 AND is_vpn = 1)")
            elif vcat:
                where.append("s.host IN (SELECT host FROM host_info WHERE alive=1 AND category = ?)")
                params.append(vcat)
            where_sql = " AND ".join(where)
            with get_db() as conn:
                total = conn.execute(
                    f"SELECT COUNT(*) FROM seen_configs s WHERE {where_sql}", params
                ).fetchone()[0]
                rows = conn.execute(
                    f"""
                    SELECT s.rowid AS id, s.fingerprint, s.raw_uri, s.protocol, s.host, s.port,
                           s.source_channel, s.batch_id, s.first_seen_at, s.status,
                           COALESCE(b.filename, '') AS batch_filename,
                           h.category AS vcat, h.country AS country, h.isp AS isp, h.alive AS alive, h.is_vpn AS is_vpn
                    FROM seen_configs s
                    LEFT JOIN batches b ON b.id = s.batch_id
                    LEFT JOIN host_info h ON h.host = s.host
                    WHERE {where_sql}
                    ORDER BY s.rowid DESC
                    LIMIT ? OFFSET ?
                    """,
                    [*params, limit, offset],
                ).fetchall()
            self._send_json({"total": total, "items": [dict(r) for r in rows]})
            return

        if path == "/api/channels":
            limit = max(1, min(500, int(qs.get("limit", ["100"])[0])))
            offset = max(0, int(qs.get("offset", ["0"])[0]))
            q = qs.get("q", [""])[0].strip()
            flt = qs.get("filter", ["all"])[0].strip()

            where = ["1=1"]
            params = []
            if q:
                where.append("name LIKE ?")
                params.append(f"%{q}%")
            if flt == "productive":
                where.append("total_found > 0")
            elif flt == "unscanned":
                where.append("last_scanned_at IS NULL")
            elif flt.startswith("vcat:"):
                where.append({"vpn": "n_vpn > 0", "mobile": "n_mobile > 0", "residential": "n_resi > 0", "datacenter": "n_dc > 0"}.get(flt[5:], "1=0"))
            elif flt.startswith("cat:"):
                where.append("category = ?")
                params.append(flt[4:])
            elif flt == "valid":
                where.append("valid = 1")
            elif flt == "invalid":
                where.append("valid = 0")
            elif flt == "unchecked":
                where.append("valid IS NULL")
            elif flt == "enabled":
                where.append("enabled = 1")
            elif flt == "disabled":
                where.append("enabled = 0")

            where_sql = " AND ".join(where)
            with get_db() as conn:
                total = conn.execute(f"SELECT COUNT(*) FROM channels WHERE {where_sql}", params).fetchone()[0]
                rows = conn.execute(
                    f"""
                    SELECT name, source, enabled, last_scanned_at, last_new_count,
                           total_found, scan_count, error_count, added_at, valid, members, category, n_mobile, n_resi, n_dc, n_vpn
                    FROM channels
                    WHERE {where_sql}
                    ORDER BY total_found DESC, COALESCE(last_scanned_at, '') DESC, name ASC
                    LIMIT ? OFFSET ?
                    """,
                    [*params, limit, offset],
                ).fetchall()
            self._send_json({"total": total, "items": [dict(r) for r in rows]})
            return

        if path == "/api/proxies":
            limit = max(1, min(500, int(qs.get("limit", ["100"])[0])))
            offset = max(0, int(qs.get("offset", ["0"])[0]))
            where, params = ["alive = 1"], []
            for key, col in (("category", "category"), ("type", "type"), ("country", "country")):
                v = qs.get(key, [""])[0].strip()
                if v:
                    where.append(f"{col} = ?")
                    params.append(v)
            q = qs.get("q", [""])[0].strip()
            if q:
                where.append("(host LIKE ? OR isp LIKE ?)")
                params += [f"%{q}%", f"%{q}%"]
            w = " AND ".join(where)
            with get_db() as conn:
                total = conn.execute(f"SELECT COUNT(*) FROM proxies WHERE {w}", params).fetchone()[0]
                rows = conn.execute(f"SELECT host, port, type, category, country, isp, latency_ms, source, last_checked FROM proxies WHERE {w} ORDER BY latency_ms ASC LIMIT ? OFFSET ?", [*params, limit, offset]).fetchall()
            self._send_json({"total": total, "items": [dict(r) for r in rows]})
            return

        if path == "/proxies.txt":
            where, params = ["alive = 1"], []
            for key in ("category", "type", "country"):
                v = qs.get(key, [""])[0].strip()
                if v:
                    where.append(f"{key} = ?")
                    params.append(v)
            with get_db() as conn:
                rows = conn.execute(f"SELECT host, port, type FROM proxies WHERE {' AND '.join(where)} ORDER BY latency_ms ASC", params).fetchall()
            fmt_uri = qs.get("format", ["uri"])[0] == "uri"
            content = "\n".join((f"{r['type']}://{r['host']}:{r['port']}" if fmt_uri else f"{r['host']}:{r['port']}") for r in rows)
            dl = "proxies.txt" if qs.get("download", ["0"])[0] == "1" else None
            self._send_text(content, download_name=dl)
            return

        if path == "/api/alt-sources":
            q = qs.get("q", [""])[0].strip()
            kind = qs.get("kind", [""])[0].strip()
            where = ["1=1"]
            params = []
            if q:
                where.append("(name LIKE ? OR url LIKE ?)")
                params.extend([f"%{q}%", f"%{q}%"])
            if kind:
                where.append("kind = ?")
                params.append(kind)
            where_sql = " AND ".join(where)
            with get_db() as conn:
                rows = conn.execute(
                    f"""
                    SELECT url, name, kind, enabled, last_scanned_at, last_new_count,
                           total_found, scan_count, error_count, added_at, n_mobile, n_resi, n_dc, n_vpn
                    FROM alt_sources
                    WHERE {where_sql}
                    ORDER BY total_found DESC, kind ASC, name ASC
                    """,
                    params,
                ).fetchall()
            self._send_json({"total": len(rows), "items": [dict(r) for r in rows]})
            return

        self._send_json({"error": "Route introuvable"}, 404)

    def do_POST(self):
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path

        if path == "/api/scrape/start":
            if CYCLE_LOCK.locked():
                self._send_json({"started": False, "message": "Un cycle est déjà en cours."}, 409)
                return
            def _manual():
                run_scrape_cycle(trigger="manuel")
                _VCAT_CACHE["t"] = 0
                proxy_engine.run_vpn_classify(30000)
            t = threading.Thread(target=_manual, daemon=True)
            t.start()
            self._send_json({"started": True, "message": "Cycle manuel démarré."})
            return

        if path == "/api/scrape/stop":
            if not CYCLE_LOCK.locked():
                self._send_json({"stopped": False, "message": "Aucun cycle actif."})
                return
            STOP_CYCLE_EVENT.set()
            add_log("Arrêt anticipé demandé depuis le panel.", "warn")
            self._send_json({"stopped": True, "message": "Arrêt en cours..."})
            return

        if path == "/api/channels/discover":
            if DISCOVER_LOCK.locked():
                self._send_json({"ok": False, "message": "Découverte déjà en cours."}, 409)
                return
            threading.Thread(target=run_discovery, daemon=True).start()
            self._send_json({"ok": True, "message": "Découverte lancée : GitHub, GitLab, Gists, moteurs de recherche, réseaux sociaux…"})
            return

        if path == "/api/alt-sources/find-sites":
            if DISCOVER_LOCK.locked():
                self._send_json({"ok": False, "message": "Une découverte est déjà en cours."}, 409)
                return
            threading.Thread(target=run_sites_discovery, daemon=True).start()
            self._send_json({"ok": True, "message": "Recherche lancée : sites type VPN Gate, dépôts GitHub, GitLab, Gists. Suis l'avancée dans le Journal."})
            return

        if path == "/api/alt-sources/expand":
            def _exp():
                with get_db() as conn:
                    ku = [r[0] for r in conn.execute("SELECT url FROM alt_sources").fetchall()]
                found = channel_discovery.expand_siblings(ku, get_settings().get("github_token", ""), log=add_log)
                ts = now_iso()
                with DB_WRITE_LOCK:
                    with get_db() as conn:
                        b = conn.execute("SELECT COUNT(*) FROM alt_sources").fetchone()[0]
                        conn.executemany("INSERT OR IGNORE INTO alt_sources (url, name, kind, enabled, added_at) VALUES (?, ?, ?, 1, ?)",
                                         [(u, n, k, ts) for n, u, k in found])
                        conn.commit()
                        a = conn.execute("SELECT COUNT(*) FROM alt_sources").fetchone()[0]
                add_log(f"Expansion : +{a - b} nouvelles sources alternatives.")
            threading.Thread(target=_exp, daemon=True).start()
            self._send_json({"ok": True, "message": "Expansion des dépôts lancée."})
            return

        if path == "/api/channels/snowball":
            if SNOW_LOCK.locked():
                self._send_json({"ok": False, "message": "Boucle déjà en cours."}, 409)
                return
            body = self._read_json_body()
            rounds = int(body.get("rounds", 0) or 0)
            rounds = 0 if rounds <= 0 else min(1000, rounds)
            threading.Thread(target=run_snowball, args=(rounds,), daemon=True).start()
            self._send_json({"ok": True, "message": ("Boucle de croissance lancée en illimité : elle s'arrête seule quand plus rien de nouveau n'apparaît." if rounds == 0 else f"Boucle de croissance lancée ({rounds} tours : valider puis explorer).")})
            return

        if path == "/api/channels/snowball-stop":
            SNOW_STOP.set()
            self._send_json({"ok": True, "message": "Arrêt de la boucle demandé."})
            return

        if path == "/api/vpn/classify":
            if proxy_engine.VPN_LOCK.locked():
                self._send_json({"ok": False, "message": "Classification déjà en cours."}, 409)
                return
            body = self._read_json_body()
            mh = max(500, min(150000, int(body.get("max_hosts", 40000) or 40000)))
            threading.Thread(target=proxy_engine.run_vpn_classify, args=(mh,), daemon=True).start()
            _VCAT_CACHE["t"] = 0
            self._send_json({"ok": True, "message": f"Classification de jusqu'à {mh} serveurs VPN lancée."})
            return

        if path == "/api/proxies/collect":
            if proxy_engine.LOCK.locked():
                self._send_json({"ok": False, "message": "Pipeline proxys déjà en cours."}, 409)
                return
            body = self._read_json_body()
            max_check = max(500, min(200000, int(body.get("max_check", 30000) or 30000)))
            with get_db() as conn:
                names = [r[0] for r in conn.execute(
                    "SELECT name FROM channels WHERE category != 'vpn' AND enabled=1 AND COALESCE(valid,1)=1 LIMIT 1500").fetchall()]
            threading.Thread(target=proxy_engine.run_pipeline, kwargs={"max_check": max_check, "channel_names": names}, daemon=True).start()
            self._send_json({"ok": True, "message": f"Collecte + test + classification lancés ({len(names)} canaux proxy inclus)."})
            return

        if path == "/api/channels/discover-proxy":
            if DISCOVER_LOCK.locked():
                self._send_json({"ok": False, "message": "Découverte déjà en cours."}, 409)
                return
            threading.Thread(target=run_proxy_discovery, daemon=True).start()
            self._send_json({"ok": True, "message": "Découverte de canaux proxy (mobile / résidentiel / datacenter) lancée."})
            return

        if path == "/api/channels/validate":
            if VALIDATE_LOCK.locked():
                self._send_json({"ok": False, "message": "Validation déjà en cours."}, 409)
                return
            body = self._read_json_body()
            limit = max(10, min(20000, int(body.get("limit", 3000) or 3000)))
            recheck = bool(body.get("recheck"))
            threading.Thread(target=run_validation, args=(limit, recheck), daemon=True).start()
            self._send_json({"ok": True, "message": f"Validation de jusqu'à {limit} canaux lancée."})
            return

        if path == "/api/channels/purge-invalid":
            with DB_WRITE_LOCK:
                with get_db() as conn:
                    n = conn.execute("DELETE FROM channels WHERE valid = 0").rowcount
                    conn.commit()
            add_log(f"{n} canaux invalides supprimés.")
            self._send_json({"ok": True, "deleted": n})
            return

        if path == "/api/channels/refresh-directories":
            def _refresh():
                chs = fetch_directory_channels()
                if chs:
                    ts = now_iso()
                    with DB_WRITE_LOCK:
                        with get_db() as conn:
                            conn.executemany(
                                "INSERT OR IGNORE INTO channels (name, source, enabled, added_at) VALUES (?, 'directory', 1, ?)",
                                [(c, ts) for c in chs],
                            )
                            conn.commit()
                add_log(f"Actualisation annuaires terminée ({len(chs)} canaux trouvés).")
            threading.Thread(target=_refresh, daemon=True).start()
            self._send_json({"ok": True, "message": "Actualisation des annuaires lancée."})
            return

        if path == "/api/auto/toggle":
            body = self._read_json_body()
            cfg = get_settings()
            new_val = (
                "1" if body.get("enabled") else "0"
            ) if "enabled" in body else ("0" if cfg.get("auto_enabled") == "1" else "1")
            update_settings({"auto_enabled": new_val})
            WAKEUP_EVENT.set()
            add_log(f"Collecte automatique {'activée' if new_val == '1' else 'mise en pause'}.")
            self._send_json({"auto_enabled": new_val == "1"})
            return

        if path == "/api/settings":
            body = self._read_json_body()
            clean = {}
            if "scrape_interval_sec" in body:
                clean["scrape_interval_sec"] = str(max(30, min(86400, int(body["scrape_interval_sec"]))))
            if "max_channels_per_cycle" in body:
                clean["max_channels_per_cycle"] = str(max(10, min(20000, int(body["max_channels_per_cycle"]))))
            if "pages_per_channel" in body:
                clean["pages_per_channel"] = str(max(1, min(200, int(body["pages_per_channel"]))))
            if "max_workers" in body:
                clean["max_workers"] = str(max(1, min(1500, int(body["max_workers"]))))
            if "create_empty_batch" in body:
                clean["create_empty_batch"] = "1" if body["create_empty_batch"] else "0"
            if "proxy_url" in body:
                raw_p = str(body["proxy_url"]).strip()[:300]
                if raw_p:
                    try:
                        proxy_engine.parse_proxy(raw_p)
                    except ValueError as e:
                        self._send_json({"ok": False, "error": str(e)}, 400)
                        return
                clean["proxy_url"] = raw_p
            if "test_workers" in body:
                clean["test_workers"] = str(max(250, min(1500, int(body["test_workers"]))))
            if "discovery_workers" in body:
                clean["discovery_workers"] = str(max(1, min(100, int(body["discovery_workers"]))))
            if "via_proxy" in body:
                clean["via_proxy"] = "1" if body["via_proxy"] else "0"
            if "github_token" in body:
                clean["github_token"] = str(body["github_token"]).strip()[:200]
            if "gh_push_token" in body:
                clean["gh_push_token"] = str(body["gh_push_token"]).strip()[:300]
            if "gh_auto" in body:
                clean["gh_auto"] = "1" if body["gh_auto"] else "0"
            if "gh_repo" in body:
                try:
                    clean["gh_repo"] = github_sync.clean_repo(body["gh_repo"]) if str(body["gh_repo"]).strip() else ""
                except github_sync.GitHubError as e:
                    self._send_json({"ok": False, "error": str(e)}, 400)
                    return
            if "auto_enabled" in body:
                clean["auto_enabled"] = "1" if body["auto_enabled"] else "0"
            if "include_alt_sources" in body:
                clean["include_alt_sources"] = "1" if body["include_alt_sources"] else "0"
            if "follow_paste_links" in body:
                clean["follow_paste_links"] = "1" if body["follow_paste_links"] else "0"
            update_settings(clean)
            apply_net_settings()
            _STATUS_CACHE["t"] = 0
            WAKEUP_EVENT.set()
            add_log("Paramètres mis à jour depuis le panel." + (" Proxy actif." if proxy_engine.NET["proxy"] else ""))
            _s = get_settings(); _s["proxy_url"] = "set" if _s.get("proxy_url") else ""; _s["github_token"] = "set" if _s.get("github_token") else ""; _s["gh_push_token"] = "set" if _s.get("gh_push_token") else ""
            self._send_json({"ok": True, "settings": _s})
            return

        if path == "/api/channels":
            body = self._read_json_body()
            raw = str(body.get("channels", ""))
            added = []
            ts = now_iso()
            candidates = re.split(r"[\s,;]+", raw.strip())
            for item in candidates:
                m = re.search(r"(?:t\.me/(?:s/)?|@)?([a-zA-Z][a-zA-Z0-9_]{4,31})$", item.strip())
                if m and _is_plausible_handle(m.group(1)):
                    added.append(m.group(1))
            if added:
                with DB_WRITE_LOCK:
                    with get_db() as conn:
                        conn.executemany(
                            "INSERT OR IGNORE INTO channels (name, source, enabled, added_at) VALUES (?, 'manuel', 1, ?)",
                            [(ch, ts) for ch in added],
                        )
                        conn.commit()
                add_log(f"{len(added)} canal(aux) ajouté(s) manuellement.")
            self._send_json({"added_count": len(added), "channels": added})
            return

        if path == "/api/alt-sources":
            body = self._read_json_body()
            raw_urls = str(body.get("urls", "")).strip()
            kind = str(body.get("kind", "sub_raw")).strip()
            if kind not in ("sub_raw", "clash_yaml", "singbox_json", "node_blog", "social_api", *vpn_sites.KINDS):
                kind = "sub_raw"
            custom_name = str(body.get("name", "")).strip()
            urls = [u.strip() for u in re.split(r"[\s,]+", raw_urls) if u.strip().startswith(("http://", "https://"))]
            ts = now_iso()
            if urls:
                with DB_WRITE_LOCK:
                    with get_db() as conn:
                        for u in urls:
                            label = custom_name or (urllib.parse.urlsplit(u).netloc + urllib.parse.urlsplit(u).path[:36])
                            conn.execute(
                                "INSERT OR REPLACE INTO alt_sources (url, name, kind, enabled, added_at) VALUES (?, ?, ?, 1, ?)",
                                (u, label, kind, ts),
                            )
                        conn.commit()
                add_log(f"{len(urls)} source(s) alternative(s) ajoutée(s) ({kind}).")
            self._send_json({"added_count": len(urls)})
            return

        if path == "/api/configs/import":
            body = self._read_json_body()
            raw_text = str(body.get("text", ""))
            mode = body.get("mode", "active")
            status = "blocked" if mode == "blocked" else "active"
            links = [clean_extracted_uri(m) for m in URI_REGEX.findall(raw_text)]
            ts = now_iso()
            inserted = 0
            duplicates = 0
            unique_rows = {}
            proto_counts = {}

            with DB_WRITE_LOCK:
                with get_db() as conn:
                    existing = {r[0] for r in conn.execute("SELECT fp FROM known_fps").fetchall()}
                    for uri in links:
                        fp, proto, host, port = canonicalize_node(uri)
                        if fp[:16] in existing or fp in unique_rows:
                            duplicates += 1
                        else:
                            unique_rows[fp] = (fp, uri, proto, host, port)
                            proto_counts[proto] = proto_counts.get(proto, 0) + 1

                    batch_id = None
                    created_filename = None
                    if unique_rows:
                        if status == "active":
                            os.makedirs(EXTRACTIONS_DIR, exist_ok=True)
                            next_num = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM batches").fetchone()[0]
                            created_filename = f"configs_{next_num:04d}_{time.strftime('%Y-%m-%d_%H-%M-%S')}.txt"
                            rel_path = f"extractions/{created_filename}"
                            dest_path = os.path.join(EXTRACTIONS_DIR, created_filename)
                            with open(dest_path, "w", encoding="utf-8") as f:
                                f.write("\n".join(v[1] for v in unique_rows.values()) + "\n")
                            cur = conn.execute(
                                """
                                INSERT INTO batches (
                                    filename, rel_path, created_at, node_count, duplicates_skipped,
                                    scanned_channels, productive_channels, duration_sec, protocols_json, is_legacy, note
                                ) VALUES (?, ?, ?, ?, ?, 0, 0, 0, ?, 0, ?)
                                """,
                                (
                                    created_filename,
                                    rel_path,
                                    ts,
                                    len(unique_rows),
                                    duplicates,
                                    json.dumps(proto_counts),
                                    "Import manuel",
                                ),
                            )
                            batch_id = cur.lastrowid

                        conn.executemany(
                            """
                            INSERT OR IGNORE INTO seen_configs
                            (fingerprint, raw_uri, protocol, host, port, source_channel, batch_id, first_seen_at, status)
                            VALUES (?, ?, ?, ?, ?, 'import_manuel', ?, ?, ?)
                            """,
                            [
                                (fp, uri, proto, host, port, batch_id, ts, status)
                                for fp, uri, proto, host, port in unique_rows.values()
                            ],
                        )
                        inserted = len(unique_rows)
                    conn.commit()
            add_log(f"Import manuel ({status}) : {inserted} ajoutés, {duplicates} doublons ignorés.")
            self._send_json({"inserted": inserted, "duplicates": duplicates, "filename": created_filename})
            return

        if path in ("/api/github/links", "/api/github/code"):
            if github_sync.LOCK.locked():
                self._send_json({"ok": False, "message": "Un envoi GitHub est déjà en cours."}, 409)
                return
            what = "code" if path.endswith("code") else "links"
            threading.Thread(target=github_send, args=(what,), daemon=True).start()
            self._send_json({"ok": True, "message": "Envoi vers GitHub lancé…"})
            return

        if path == "/api/configs/wipe":
            body = self._read_json_body()
            if body.get("confirm") != "VIDER":
                self._send_json({"error": "Confirmation requise"}, 400)
                return
            if CYCLE_LOCK.locked():
                self._send_json({"ok": False, "message": "Un cycle tourne : arrête-le d'abord."}, 409)
                return
            threading.Thread(target=wipe_extracted, daemon=True).start()
            self._send_json({"ok": True, "message": "Suppression lancée. Les canaux, les sources et la mémoire anti-doublon sont gardés."})
            return

        if path == "/api/history/reset":
            body = self._read_json_body()
            if body.get("confirm") != "RESET":
                self._send_json({"error": "Confirmation requise"}, 400)
                return
            with DB_WRITE_LOCK:
                with get_db() as conn:
                    conn.execute("DELETE FROM seen_configs")
                    conn.execute("DELETE FROM known_fps")
                    conn.execute("DELETE FROM batches")
                    conn.execute("UPDATE channels SET last_scanned_at = NULL, last_new_count = 0, total_found = 0, scan_count = 0")
                    conn.execute("UPDATE alt_sources SET last_scanned_at = NULL, last_new_count = 0, total_found = 0, scan_count = 0")
                    conn.commit()
            add_log("Historique anti-doublons réinitialisé par l'utilisateur.", "warn")
            self._send_json({"ok": True})
            return

        self._send_json({"error": "Route introuvable"}, 404)

    def do_PATCH(self):
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path

        if path == "/api/channels":
            body = self._read_json_body()
            name = body.get("name")
            enabled = 1 if body.get("enabled") else 0
            with DB_WRITE_LOCK:
                with get_db() as conn:
                    conn.execute("UPDATE channels SET enabled = ? WHERE name = ?", (enabled, name))
                    conn.commit()
            self._send_json({"ok": True})
            return

        if path == "/api/alt-sources":
            body = self._read_json_body()
            url = body.get("url")
            enabled = 1 if body.get("enabled") else 0
            with DB_WRITE_LOCK:
                with get_db() as conn:
                    conn.execute("UPDATE alt_sources SET enabled = ? WHERE url = ?", (enabled, url))
                    conn.commit()
            self._send_json({"ok": True})
            return

        if path.startswith("/api/configs/"):
            cid = path.split("/")[-1]
            if not cid.isdigit():
                self._send_json({"error": "ID invalide"}, 400)
                return
            body = self._read_json_body()
            status = body.get("status", "active")
            if status not in ("active", "blocked"):
                self._send_json({"error": "Statut invalide"}, 400)
                return
            with DB_WRITE_LOCK:
                with get_db() as conn:
                    row = conn.execute("SELECT batch_id FROM seen_configs WHERE rowid = ?", (int(cid),)).fetchone()
                    conn.execute("UPDATE seen_configs SET status = ? WHERE rowid = ?", (status, int(cid)))
                    if row and row["batch_id"]:
                        sync_batch_file(conn, row["batch_id"])
                    conn.commit()
            self._send_json({"ok": True})
            return

        self._send_json({"error": "Route introuvable"}, 404)

    def do_DELETE(self):
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if path.startswith("/api/batches/"):
            bid = path.split("/")[-1]
            if not bid.isdigit():
                self._send_json({"error": "ID batch invalide"}, 400)
                return
            forget = qs.get("forget_configs", ["0"])[0] == "1"
            with DB_WRITE_LOCK:
                with get_db() as conn:
                    row = conn.execute("SELECT * FROM batches WHERE id = ?", (int(bid),)).fetchone()
                    if not row:
                        self._send_json({"error": "Fichier introuvable"}, 404)
                        return
                    if not row["is_legacy"]:
                        target = os.path.realpath(os.path.join(BASE_DIR, row["rel_path"]))
                        if target.startswith(os.path.realpath(EXTRACTIONS_DIR) + os.sep) and os.path.isfile(target):
                            os.remove(target)
                    if forget:
                        conn.execute("DELETE FROM seen_configs WHERE batch_id = ?", (int(bid),))
                    else:
                        conn.execute(
                            "UPDATE seen_configs SET batch_id = NULL, status = 'blocked' WHERE batch_id = ?",
                            (int(bid),),
                        )
                    conn.execute("DELETE FROM batches WHERE id = ?", (int(bid),))
                    conn.commit()
            add_log(
                f"Batch '{row['filename']}' supprimé ({'historique oublié' if forget else 'anti-doublons conservé'})."
            )
            self._send_json({"ok": True})
            return

        if path.startswith("/api/configs/"):
            cid = path.split("/")[-1]
            if not cid.isdigit():
                self._send_json({"error": "ID invalide"}, 400)
                return
            forget = qs.get("forget", ["0"])[0] == "1"
            with DB_WRITE_LOCK:
                with get_db() as conn:
                    row = conn.execute("SELECT batch_id FROM seen_configs WHERE rowid = ?", (int(cid),)).fetchone()
                    if forget:
                        conn.execute("DELETE FROM seen_configs WHERE rowid = ?", (int(cid),))
                    else:
                        conn.execute("UPDATE seen_configs SET status = 'blocked' WHERE rowid = ?", (int(cid),))
                    if row and row["batch_id"]:
                        sync_batch_file(conn, row["batch_id"])
                    conn.commit()
            self._send_json({"ok": True})
            return

        if path == "/api/channels":
            name = qs.get("name", [""])[0].strip()
            if not name:
                self._send_json({"error": "Nom manquant"}, 400)
                return
            with DB_WRITE_LOCK:
                with get_db() as conn:
                    conn.execute("DELETE FROM channels WHERE name = ?", (name,))
                    conn.commit()
            self._send_json({"ok": True})
            return

        if path == "/api/alt-sources":
            url = qs.get("url", [""])[0].strip()
            if not url:
                self._send_json({"error": "URL manquante"}, 400)
                return
            with DB_WRITE_LOCK:
                with get_db() as conn:
                    conn.execute("DELETE FROM alt_sources WHERE url = ?", (url,))
                    conn.commit()
            self._send_json({"ok": True})
            return

        self._send_json({"error": "Route introuvable"}, 404)


def start_backend(host: str = "127.0.0.1"):
    init_db()
    threading.Thread(target=background_worker, daemon=True).start()
    httpd = PanelHTTPServer((host, HTTP_PORT), PanelHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


if __name__ == "__main__":
    start_backend()
    print(f"Panel : http://127.0.0.1:{HTTP_PORT}/", flush=True)
    while True:
        time.sleep(3600)
