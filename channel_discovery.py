"""Découverte massive + validation de canaux Telegram publics (aperçu t.me/s/).

- discover_github(): cherche des dépôts GitHub liés aux configs V2Ray/proxy, lit leurs
  fichiers de listes (channels*, sources*, telegram*, README...) et en extrait les @handles.
- discover_search_pages(): extrait les handles cités dans des pages publiques (annuaires web).
- validate_channels(): vérifie qu'un canal existe vraiment et possède un aperçu public.
"""
import base64
import http.client
import ssl
import threading
import json
import re
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

WORKERS = {"n": 40}      # réglage « vitesse de découverte » (1–100)
SOURCES_FOUND = []       # (nom, url, type) repérées pendant la découverte


def w(cap=100):
    return max(1, min(cap, WORKERS["n"]))


def drain_sources():
    out = list(SOURCES_FOUND)
    SOURCES_FOUND.clear()
    return out


UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36"}

GITHUB_QUERIES = [
    "v2ray telegram channels", "v2ray collector", "telegram config collector",
    "vless telegram scraper", "free v2ray configs", "proxy telegram channels list",
    "shadowsocks telegram channels", "xray configs telegram", "mtproto proxy channels",
    "hysteria2 configs telegram", "v2rayng subscription", "clash free nodes telegram",
    "sing-box subscription telegram", "reality configs collector", "tg v2ray",
]
GITHUB_TOPICS = ["v2ray", "vless", "telegram-channels", "v2ray-config", "xray", "proxy-list", "free-vpn"]

FILE_HINT = re.compile(r"(channel|source|telegram|tg|list|readme|config|collector|sub)", re.I)
FILE_EXT = (".txt", ".json", ".csv", ".md", ".py", ".lst", ".yaml", ".yml", ".php", ".js", ".ts")

HANDLE_LINK = re.compile(r"(?:https?://)?t(?:elegram)?\.me/(?:s/)?([A-Za-z][A-Za-z0-9_]{4,31})(?![A-Za-z0-9_])")
HANDLE_AT = re.compile(r"(?<![A-Za-z0-9_/.])@([A-Za-z][A-Za-z0-9_]{4,31})(?![A-Za-z0-9_.@])")
HANDLE_JSON = re.compile(r"[\"']([A-Za-z][A-Za-z0-9_]{4,31})[\"']\s*[,\]]")

BAD = {
    "joinchat", "addstickers", "addtheme", "setlanguage", "share", "proxy", "socks", "login",
    "contact", "iv", "username", "telegram", "botfather", "channel", "example", "gmail",
    "github", "twitter", "import", "return", "string", "false", "none", "class", "print",
    "channels", "config", "configs", "default", "version", "source", "sources",
}


def _get(url, timeout=15, max_bytes=3_000_000, headers=None):
    req = urllib.request.Request(url, headers={**UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(max_bytes).decode("utf-8", errors="ignore")


def plausible(h: str) -> bool:
    if not h or len(h) < 5 or len(h) > 32:
        return False
    low = h.lower()
    return low not in BAD and not low.endswith("bot") and not low.startswith(("http", "www"))


def extract_handles(text: str, loose_json: bool = False) -> set:
    out = {m for m in HANDLE_LINK.findall(text)}
    out |= {m for m in HANDLE_AT.findall(text)}
    if loose_json:
        out |= {m for m in HANDLE_JSON.findall(text)}
    return {h for h in out if plausible(h)}


def discover_github(token: str = "", max_repos: int = 0, log=lambda m: None, should_stop=lambda: False) -> set:
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    max_repos = max_repos or (300 if token else 100)
    repos = []
    queries = [f"q={urllib.parse.quote(q)}&sort=updated&per_page=30" for q in GITHUB_QUERIES]
    queries += [f"q=topic:{t}&sort=updated&per_page=30" for t in GITHUB_TOPICS]
    if token:
        queries += [f"q={urllib.parse.quote(q)}&sort=stars&per_page=30&page=2" for q in GITHUB_QUERIES]
        queries += [f"q=topic:{t}&sort=stars&per_page=30&page=2" for t in GITHUB_TOPICS]
    for qs in queries:
        if should_stop() or len(repos) >= max_repos * 3:
            break
        try:
            data = json.loads(_get(f"https://api.github.com/search/repositories?{qs}", headers=headers))
            repos += [(i["full_name"], i.get("default_branch", "main")) for i in data.get("items", [])]
        except Exception as e:
            log(f"GitHub search limité: {e}")
            break
    seen, uniq = set(), []
    for r in repos:
        if r[0] not in seen:
            seen.add(r[0])
            uniq.append(r)
    uniq = uniq[:max_repos]

    found = set()

    def one(repo):
        full, branch = repo
        res = set()
        try:
            tree = json.loads(_get(f"https://api.github.com/repos/{full}/git/trees/{urllib.parse.quote(branch)}?recursive=1",
                                   headers=headers))
            files = [t for t in tree.get("tree", []) if t.get("type") == "blob"
                     and t["path"].lower().endswith(FILE_EXT) and FILE_HINT.search(t["path"])
                     and t.get("size", 0) < 2_000_000]
            files.sort(key=lambda t: 0 if re.search(r"channel|telegram|source", t["path"], re.I) else 1)
            for t in files[:14]:
                try:
                    raw_url = f"https://raw.githubusercontent.com/{full}/{branch}/{urllib.parse.quote(t['path'])}"
                    txt = _get(raw_url)
                    if len(URI_RE.findall(txt)) >= 5:
                        SOURCES_FOUND.append((f"gh:{full}/{t['path']}"[:70], raw_url, "sub_raw"))
                    loose = bool(re.search(r"channel|telegram|tg", t["path"], re.I))
                    res |= extract_handles(txt, loose_json=loose)
                except Exception:
                    continue
        except Exception:
            pass
        return res

    with ThreadPoolExecutor(max_workers=w(16)) as ex:
        for r in ex.map(one, uniq):
            found |= r
    log(f"GitHub: {len(uniq)} dépôts analysés, {len(found)} handles candidats.")
    return found


# --- pages t.me : une connexion gardée ouverte par thread (au lieu d'une nouvelle à chaque page)
_CTX = ssl.create_default_context()
ssl._create_default_https_context = lambda *a, **k: _CTX   # évite de relire les certificats Windows à chaque connexion
_CONN = threading.local()


def tg_page(path, timeout=12):
    """Contenu de https://t.me/<path> ; "" si pas d'aperçu public (redirection) ; exception si erreur réseau."""
    import proxy_engine
    p = proxy_engine.NET["proxy"]
    for attempt in (0, 1):
        c = getattr(_CONN, "c", None)
        if c is None or _CONN.proxy is not p:
            if c is not None:
                c.close()
            if p:
                c = http.client.HTTPSConnection(p["host"], int(p["port"]), timeout=timeout, context=_CTX)
                auth = {"Proxy-Authorization": "Basic " + base64.b64encode(f"{p['user']}:{p['pass']}".encode()).decode()} if p["user"] else {}
                c.set_tunnel("t.me", 443, auth)
            else:
                c = http.client.HTTPSConnection("t.me", timeout=timeout, context=_CTX)
            _CONN.c, _CONN.proxy = c, p
        try:
            c.request("GET", "/" + path, headers={**UA, "Accept-Language": "en-US,en;q=0.9"})
            r = c.getresponse()
            body = r.read()
        except Exception:
            c.close()
            _CONN.c = None
            if attempt:
                raise
            continue
        if r.status == 200:
            return body.decode("utf-8", "ignore")
        if 300 <= r.status < 400 or r.status == 404:
            return ""
        raise OSError(f"t.me a répondu {r.status}")


HOT = set()     # canaux dont l'aperçu contient des configs
TOPIC = re.compile(r"v2ray|vless|vmess|trojan|shadowsocks|xray|hysteria|hiddify|sing-?box|nekobox|outline|wireguard|openvpn|vpn|mtproto|proxy|proxies|"
                   r"впн|прокси|فیلترشکن|فیلتر|پروکسی|کانفیگ|节点|代理|翻墙|机场|梯子", re.I)
NODE = re.compile(r"(?:vless|vmess|trojan|ss|ssr|hy2|hysteria2|tuic|wireguard)://[A-Za-z0-9]")


def on_topic(name, page):
    """Vrai si le canal parle vraiment de VPN/proxy (nom, configs, ou au moins 3 mentions)."""
    if NODE.search(page):
        HOT.add(name)
        return True
    return bool(TOPIC.search(name)) or len(TOPIC.findall(page)) >= 3


def validate_one(name: str, timeout: int = 6):
    """Retourne (valid, members_str) – valid=True si le canal a un aperçu public avec des messages."""
    try:
        html_ = tg_page(f"s/{name}", timeout=timeout)
    except Exception:
        return None, ""  # erreur réseau : inconnu
    if "tgme_widget_message" in html_:
        on_topic(name, html_)
        m = re.search(r'tgme_channel_info_counter">\s*<span class="counter_value">([^<]+)</span>\s*<span class="counter_type">subscribers', html_)
        return True, (m.group(1) if m else "")
    return False, ""


def validate_channels(names, workers: int = 0, should_stop=lambda: False, progress=lambda d, t: None):
    results = {}
    names = list(names)
    done = 0
    with ThreadPoolExecutor(max_workers=workers or w(100)) as ex:
        futs = {}
        for n in names:
            futs[ex.submit(validate_one, n)] = n
        from concurrent.futures import as_completed
        for f in as_completed(futs):
            results[futs[f]] = f.result()
            done += 1
            if done % 25 == 0:
                progress(done, len(names))
            if should_stop():
                for ff in futs:
                    ff.cancel()
                break
    return results


# ==============================================================================
# DÉCOUVERTE WEB LARGE : moteurs de recherche, GitLab, Gist, réseaux sociaux fédérés
# ==============================================================================
import base64
import html as _html
import itertools

URI_RE = re.compile(r"(?:vless|vmess|trojan|ss|ssr|hy2|hysteria2|tuic)://[A-Za-z0-9\-._~:/?#\[\]@!$&'()*+,;=%]{12,}")
LINK_RE = re.compile(r'href="(https?://[^"#]+)"')

TERMS = ["v2ray", "vless", "vmess", "trojan", "shadowsocks", "hysteria2", "xray reality", "sing-box",
         "free vpn configs", "free proxy telegram", "mtproto proxy", "clash subscription", "v2rayng configs",
         "free v2ray daily", "filter shekan vpn", "bypass censorship vpn config", "هیدیفای کانفیگ", "کانفیگ رایگان v2ray",
         "бесплатные vless ключи", "бесплатный vpn конфиг", "免费节点 v2ray", "免费翻墙 订阅", "vless ключи telegram"]
SITES = ["", "site:t.me", "site:github.com", "site:gitlab.com", "site:telegra.ph", "site:rentry.co",
         "site:pastebin.com", "site:gist.github.com", "site:reddit.com", "site:medium.com", "site:blogspot.com"]


def _bing(q: str, page: int):
    url = f"https://www.bing.com/search?q={urllib.parse.quote(q)}&first={1 + page * 10}&count=50"
    return _get(url, timeout=15, max_bytes=800_000)


def _unwrap_bing(u: str) -> str:
    m = re.search(r"[?&]u=a1([A-Za-z0-9_\-]+)", u)
    if m:
        try:
            raw = m.group(1)
            return base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)).decode()
        except Exception:
            return u
    return u


def discover_web(log=lambda m: None, should_stop=lambda: False, max_queries: int = 160, pages: int = 2):
    """Retourne (handles, pages_candidates) via moteurs de recherche (Bing, DuckDuckGo)."""
    import random
    combos = [f"{t} {s}".strip() for t, s in itertools.product(TERMS, SITES)]
    random.shuffle(combos)
    combos = combos[:max_queries]
    try:  # Bing sert parfois des résultats sans rapport aux robots : inutile de lancer 160 requêtes dans ce cas
        probe = _html.unescape(_bing("v2ray vless vmess", 0))
        hits = [_unwrap_bing(x) for x in LINK_RE.findall(probe)]
        if not any(re.search(r"v2ray|vless|vmess|xray|github", h, re.I) for h in hits):
            log("Bing renvoie des résultats hors sujet : recherche web ignorée cette fois.")
            return set(), set()
    except Exception:
        return set(), set()
    handles, page_urls = set(), set()

    def one(q):
        hs, us = set(), set()
        if should_stop():
            return hs, us
        for p in range(pages):
            try:
                body = _bing(q, p)
            except Exception:
                break
            hs |= extract_handles(_html.unescape(re.sub(r"<[^>]+>", " ", body)))
            for l in LINK_RE.findall(body):
                l = _unwrap_bing(_html.unescape(l))
                if re.match(r"https?://", l) and not re.search(r"(bing|microsoft|msn|google|facebook|youtube|w3\.org|schema\.org)\.", l):
                    us.add(l)
        return hs, us

    with ThreadPoolExecutor(max_workers=w(10)) as ex:
        for hs, us in ex.map(one, combos):
            handles |= hs
            page_urls |= us
    log(f"Recherche web : {len(combos)} requêtes, {len(handles)} handles, {len(page_urls)} pages à explorer.")
    return handles, page_urls


def crawl_pages(urls, log=lambda m: None, should_stop=lambda: False, limit: int = 2500):
    """Explore des pages web : extrait handles t.me + repère celles qui contiennent des configs.
    Retourne (handles, sources[(name,url,kind)])."""
    handles, sources = set(), []
    urls = list(urls)[:limit]

    def one(u):
        if should_stop():
            return set(), None
        try:
            body = _get(u, timeout=12, max_bytes=1_500_000)
        except Exception:
            return set(), None
        hs = extract_handles(body)
        src = None
        n_uri = len(URI_RE.findall(body))
        if n_uri >= 3:
            host = urllib.parse.urlsplit(u)
            kind = "sub_raw" if (host.netloc.startswith(("raw.", "gist.githubusercontent", "rentry", "pastebin", "telegra")) or u.endswith((".txt", ".json"))) else "node_blog"
            src = (f"web:{host.netloc}{host.path[:30]}", u, kind)
        return hs, src

    with ThreadPoolExecutor(max_workers=w(100)) as ex:
        for hs, src in ex.map(one, urls):
            handles |= hs
            if src:
                sources.append(src)
    log(f"Pages explorées : {len(urls)}, {len(handles)} handles, {len(sources)} sources de configs.")
    return handles, sources


def discover_gitlab(log=lambda m: None, max_projects: int = 200):
    handles, sources, projs = set(), [], {}
    qs = ["v2ray", "vless", "vmess", "telegram channels proxy", "free-vpn", "xray config", "proxy subscription", "clash", "shadowsocks", "hysteria",
          "trojan", "sing-box", "openvpn", "vpngate", "ovpn", "wireguard", "sstp", "节点", "免费", "翻墙", "vpn config", "v2rayng", "nekobox", "outline vpn", "subscription"]

    def search(a):
        try:
            return json.loads(_get(f"https://gitlab.com/api/v4/projects?search={urllib.parse.quote(a[0])}&per_page=100&page={a[1]}&order_by=last_activity_at"))
        except Exception:
            return []
    import random
    import time
    for q in random.sample(qs, 9):  # GitLab bloque au-delà d'une dizaine de recherches par minute
        for p in search((q, 1)):
            projs[p["id"]] = (p.get("last_activity_at", ""), p["path_with_namespace"], p.get("default_branch") or "main")
        time.sleep(2)
    if not projs:
        log("GitLab limite les recherches pour le moment (blocage d'une heure de leur part) : ignoré cette fois.")
        return handles, sources
    todo = sorted(projs.items(), key=lambda x: x[1][0], reverse=True)[:max_projects]

    def one(it):
        pid, (_, path, br) = it
        hs, ss = set(), []
        try:
            tree = json.loads(_get(f"https://gitlab.com/api/v4/projects/{pid}/repository/tree?recursive=true&per_page=100"))
        except Exception:
            return hs, ss
        files = [t["path"] for t in tree if t.get("type") == "blob" and (t["path"].lower().endswith((".ovpn",)) or
                 (t["path"].lower().endswith(FILE_EXT) and FILE_HINT.search(t["path"])) or "." not in t["path"].rsplit("/", 1)[-1])][:10]
        for f in files:
            url = f"https://gitlab.com/{path}/-/raw/{br}/{urllib.parse.quote(f)}"
            try:
                body = _get(url)
            except Exception:
                continue
            hs |= extract_handles(body, loose_json=bool(re.search(r"channel|telegram|tg", f, re.I)))
            if count_nodes(body) >= 3 or (f.lower().endswith(".ovpn") and "<ca>" in body):
                ss.append((f"gitlab:{path}/{f}"[:70], url, "vpn_list"))
        return hs, ss
    with ThreadPoolExecutor(max_workers=w(12)) as ex:
        for hs, ss in ex.map(one, todo):
            handles |= hs
            sources += ss
    log(f"GitLab : {len(projs)} projets, {len(todo)} lus, {len(handles)} canaux cités, {len(sources)} fichiers avec serveurs.")
    return handles, sources


def count_nodes(body):
    """Nombre de liens VPN, y compris dans un abonnement encodé en base64."""
    n = len(URI_RE.findall(body))
    if n:
        return n
    s = "".join(body.split())
    if 60 < len(s) < 3_000_000 and re.fullmatch(r"[A-Za-z0-9+/=_\-]+", s):
        try:
            return len(URI_RE.findall(base64.b64decode(s.replace("-", "+").replace("_", "/") + "==").decode("utf-8", "ignore")))
        except Exception:
            pass
    return 0


def discover_gists(log=lambda m: None):
    handles, sources, links = set(), [], set()
    qs = ["vless://", "vmess://", "trojan://", "hysteria2://", "ss://", "tuic://", "t.me v2ray", "v2ray subscription", "vless reality", "clash proxies",
          "ovpn remote", "vpngate", "openvpn client config", "wireguard config peer", "free vpn", "免费节点", "节点订阅", "xray config", "sing-box outbounds", "outline ss"]

    def search(a):
        try:
            return re.findall(r'href="(/[A-Za-z0-9\-]+/[0-9a-f]{20,32})"', _get(f"https://gist.github.com/search?o=desc&s=updated&q={urllib.parse.quote(a[0])}&p={a[1]}"))
        except Exception:
            return []
    with ThreadPoolExecutor(max_workers=w(3)) as ex:
        for ls in ex.map(search, [(q, p) for q in qs for p in (1, 2, 3, 4)]):
            links |= set(ls)

    def one(l):
        try:
            url = f"https://gist.github.com{l}/raw"
            body = _get(url, timeout=12, max_bytes=2_000_000)
            ok = count_nodes(body) >= 2 or ("<ca>" in body and re.search(r"^remote ", body, re.M))
            return extract_handles(body), ((f"gist:{l[1:40]}", url, "vpn_list") if ok else None)
        except Exception:
            return set(), None
    with ThreadPoolExecutor(max_workers=w(12)) as ex:
        for hs, src in ex.map(one, list(links)[:700]):
            handles |= hs
            if src:
                sources.append(src)
    log(f"Gists : {len(links)} trouvés, {len(handles)} canaux cités, {len(sources)} avec serveurs.")
    return handles, sources


MASTODON = ["mastodon.social", "fosstodon.org", "mstdn.social", "infosec.exchange", "mas.to", "mastodon.online",
            "techhub.social", "universeodon.com", "mastodon.world", "sigmoid.social", "hachyderm.io", "social.vivaldi.net"]
TAGS = ["v2ray", "vless", "vmess", "xray", "shadowsocks", "trojan", "hysteria2", "singbox", "freevpn", "vpn", "proxy",
        "censorship", "internetfreedom", "iran", "v2rayng", "telegram"]
LEMMY = ["lemmy.ml", "lemmy.world", "lemm.ee", "sh.itjust.works", "programming.dev", "feddit.de", "lemmy.dbzer0.com", "beehaw.org"]
LQ = ["v2ray", "vless", "vmess", "shadowsocks", "free vpn config", "xray", "hysteria2", "t.me vpn"]


def social_sources():
    out = []
    for h in MASTODON:
        for t in TAGS:
            out.append((f"Mastodon {h} #{t}", f"https://{h}/api/v1/timelines/tag/{t}?limit=40", "social_api"))
    for h in LEMMY:
        for q in LQ:
            out.append((f"Lemmy {h} {q}", f"https://{h}/api/v3/search?q={urllib.parse.quote(q)}&type_=Posts&sort=New&limit=30", "social_api"))
    for q in ["v2ray", "vless", "vmess", "shadowsocks", "free vpn telegram", "xray reality", "hysteria2"]:
        out.append((f"HackerNews {q}", f"https://hn.algolia.com/api/v1/search_by_date?query={urllib.parse.quote(q)}&hitsPerPage=50", "social_api"))
    for q in ["v2ray", "vless", "vmess", "free vpn config"]:
        out.append((f"Nitter {q}", f"https://nitter.net/search?f=tweets&q={urllib.parse.quote(q + ' t.me')}", "social_api"))
        out.append((f"Marginalia {q}", f"https://search.marginalia.nu/search?query={urllib.parse.quote(q + ' telegram')}", "node_blog"))
    return out


# ==============================================================================
# CANAUX PAR CATÉGORIE (proxy mobile / résidentiel / datacenter)
# ==============================================================================
CAT_QUERIES = {
    "mobile": ["mobile operator vless configs telegram", "mci irancell rightel hamrah aval v2ray config telegram", "mtn vodafone orange mobile vpn configs telegram t.me", "کانفیگ همراه اول ایرانسل v2ray", "ключи vless мегафон мтс билайн telegram", "cellular 4g vpn vless configs channel t.me", "mobile proxy telegram channel", "4G LTE mobile proxies t.me", "mobile proxies free list telegram", "rotating mobile proxy telegram",
               "прокси мобильные 4g telegram канал", "мобильные прокси t.me", "پروکسی موبایل تلگرام", "移动代理 telegram 频道", "proxy 4g 5g sim t.me"],
    "residential": ["residential vpn vless configs telegram", "home isp vpn v2ray configs channel t.me", "residential ip vless vmess configs telegram channel", "кключи vless резидентные ip telegram".replace("кк","к"), "کانفیگ v2ray آیپی ریزیدنشال تلگرام", "residential proxy telegram channel", "residential proxies t.me", "rotating residential proxy telegram", "резидентные прокси telegram канал",
                    "резидентные прокси t.me", "پروکسی رزیدنتال تلگرام", "住宅代理 telegram", "premium residential proxies channel t.me", "isp proxies telegram"],
    "datacenter": ["datacenter vless reality configs telegram", "vps vless vmess configs daily telegram t.me", "free v2ray configs hetzner ovh digitalocean telegram", "کانفیگ دیتاسنتر v2ray تلگرام", "datacenter proxy telegram channel", "free socks5 proxy list telegram t.me", "free http proxy list telegram channel", "серверные прокси telegram канал",
                   "socks5 proxy list t.me daily", "free proxy list telegram", "proxy scraper telegram channel", "ip:port proxy list telegram",
                   "پروکسی socks5 رایگان تلگرام", "бесплатные socks5 прокси telegram", "elite anonymous proxy telegram t.me", "mtproto proxy list t.me"],
}
SUFFIX = ["", "site:t.me", "site:github.com", "site:telegra.ph", "site:reddit.com", "site:blogspot.com"]
NAME_HINTS = {
    "mobile": re.compile(r"mobile|4g|5g|lte|sim|modem|cell", re.I),
    "residential": re.compile(r"resi|residential|isp|rotat|premium", re.I),
    "datacenter": re.compile(r"proxy|proxies|socks|http|dc|datacenter|server|ip", re.I),
}


def guess_category(name: str):
    for cat in ("mobile", "residential", "datacenter"):
        if NAME_HINTS[cat].search(name):
            return cat
    return None


def discover_proxy_channels(log=lambda m: None, should_stop=lambda: False):
    """Retourne {handle: categorie} via moteurs de recherche + exploration des pages résultats."""
    result = {}
    jobs = [(cat, f"{q} {suf}".strip()) for cat, qs in CAT_QUERIES.items() for q in qs for suf in SUFFIX]

    def one(job):
        cat, q = job
        hs, us = set(), set()
        if should_stop():
            return cat, hs, us
        for p in range(2):
            try:
                body = _bing(q, p)
            except Exception:
                break
            hs |= extract_handles(_html.unescape(re.sub(r"<[^>]+>", " ", body)))
            for l in LINK_RE.findall(body):
                l = _unwrap_bing(_html.unescape(l))
                if re.match(r"https?://", l) and not re.search(r"(bing|microsoft|msn|google|facebook|youtube|w3\.org)\.", l):
                    us.add(l)
        return cat, hs, us

    pages = {}
    with ThreadPoolExecutor(max_workers=w(10)) as ex:
        for cat, hs, us in ex.map(one, jobs):
            for h in hs:
                result.setdefault(h, cat)
            for u in us:
                pages.setdefault(u, cat)

    def crawl(item):
        u, cat = item
        try:
            return cat, extract_handles(_get(u, timeout=12, max_bytes=1_500_000))
        except Exception:
            return cat, set()
    with ThreadPoolExecutor(max_workers=w(100)) as ex:
        for cat, hs in ex.map(crawl, list(pages.items())[:700]):
            for h in hs:
                result.setdefault(h, cat)
    log(f"Canaux proxy : {len(result)} handles candidats ({len(pages)} pages parcourues).")
    return result


# ==============================================================================
# EXPANSION DES SOURCES ALTERNATIVES : fichiers « voisins » dans les dépôts déjà productifs
# ==============================================================================
SIB_HINT = re.compile(r"(sub|config|vless|vmess|trojan|shadowsocks|ssr?|hy2|hysteria|tuic|mix|all|base64|v2ray|xray|proxy|node|server|clash|singbox|"
                      r"reality|ws|grpc|tcp|tls|iran|russia|china|ru|ir|cn|us|de|nl|uk|fr|sg|jp|tr|ae)", re.I)


def expand_siblings(urls, token: str = "", log=lambda m: None, max_repos: int = 200, per_repo: int = 150):
    """À partir d'URLs raw.githubusercontent.com déjà connues, liste les autres fichiers de config des mêmes dépôts."""
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    repos = {}
    for u in urls:
        m = re.match(r"https://raw\.githubusercontent\.com/([^/]+)/([^/]+)/(?:refs/heads/)?([^/]+)/", u)
        if m:
            repos.setdefault((m.group(1), m.group(2)), m.group(3))
    items = list(repos.items())[:max_repos]
    known = set(urls)
    out = []

    def one(item):
        (owner, repo), br = item
        res = []
        try:
            tree = json.loads(_get(f"https://api.github.com/repos/{owner}/{repo}/git/trees/{urllib.parse.quote(br)}?recursive=1", headers=headers))
        except Exception:
            return res
        files = [t for t in tree.get("tree", []) if t.get("type") == "blob" and 300 < t.get("size", 0) < 8_000_000
                 and not re.search(r"\.(py|js|md|png|jpg|ico|html|css|yml\.disabled|exe|zip|gz|sh|bat|lock|toml|svg|gif)$", t["path"], re.I)
                 and not re.search(r"(^|/)(\.github|node_modules|docs?|test|tests|src|scripts?)/", t["path"], re.I)
                 and SIB_HINT.search(t["path"])]
        for t in files[:per_repo]:
            raw = f"https://raw.githubusercontent.com/{owner}/{repo}/{br}/{urllib.parse.quote(t['path'])}"
            if raw in known:
                continue
            kind = "clash_yaml" if t["path"].lower().endswith((".yaml", ".yml")) else "sub_raw"
            res.append((f"gh:{owner}/{repo}/{t['path']}"[:70], raw, kind))
        return res

    with ThreadPoolExecutor(max_workers=w(8)) as ex:
        for r in ex.map(one, items):
            out += r
    log(f"Expansion dépôts : {len(items)} dépôts explorés, {len(out)} fichiers voisins candidats.")
    return out
