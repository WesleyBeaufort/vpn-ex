"""Envoi vers GitHub : 3 fichiers de liens VPN (15 Mo max chacun), remplacés à chaque cycle,
et le code du projet. Passe par l'API GitHub (pas besoin de git), avec le proxy de l'application."""
import base64
import json
import os
import re
import threading
import time
import http.client
import urllib.error
import urllib.request

FILES = ("vpn_1.txt", "vpn_2.txt", "vpn_3.txt")
MAX_BYTES = 15_000_000          # 15 Mo par fichier, marge comprise
API = "https://api.github.com"
LOCK = threading.Lock()         # un seul envoi à la fois
CODE_FILES = ("app.py", "social_v2ray_scraper.py", "channel_discovery.py", "alt_extractors.py",
              "proxy_engine.py", "vpn_sites.py", "cycle_workers.py", "github_sync.py",
              "extraire_configs.py", "panel.html", "icon.ico")
GITIGNORE = "*.db\n*.db-*\n*.exe\nextractions/\nbuild/\ndist/\n__pycache__/\n*.spec\nsauvegarde_*\n"


class GitHubError(Exception):
    pass


def clean_repo(value):
    """Accepte « owner/nom » ou une adresse github.com/owner/nom."""
    v = str(value or "").strip()
    m = re.search(r"(?:github\.com[/:])?([A-Za-z0-9-]{1,39})/([A-Za-z0-9._-]{1,100}?)(?:\.git)?/?$", v)
    if not m:
        raise GitHubError("Dépôt invalide : écris-le comme ton-pseudo/nom-du-depot.")
    return f"{m.group(1)}/{m.group(2)}"


def split_links(links):
    """Répartit les liens à tour de rôle dans 3 fichiers, sans dépasser 15 Mo par fichier."""
    parts, sizes, kept = [[], [], []], [0, 0, 0], 0
    for link in links:
        link = link.strip()
        if not link:
            continue
        size = len(link.encode("utf-8")) + 1
        i = min(range(3), key=lambda k: sizes[k])      # le fichier le moins rempli
        if sizes[i] + size > MAX_BYTES:
            continue
        parts[i].append(link)
        sizes[i] += size
        kept += 1
    return ["\n".join(p) + ("\n" if p else "") for p in parts], kept


DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}))
USED_DIRECT = threading.local()


def _call(token, method, path, body=None, ok_missing=False):
    """Appel à l'API GitHub. Si le proxy coupe la connexion, on réessaie (5 fois),
    puis on passe en direct : c'est ton propre compte GitHub, ton IP n'y change rien."""
    data = json.dumps(body).encode() if body is not None else None
    last = None
    for attempt in range(7):
        req = urllib.request.Request(API + path, data=data, method=method, headers={
            "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "vpn-ex-app",
            **({"Content-Type": "application/json"} if data else {})})
        direct = attempt >= 5
        try:
            with (DIRECT.open if direct else urllib.request.urlopen)(req, timeout=180) as r:
                out = json.loads(r.read() or b"{}")
            if direct:
                USED_DIRECT.v = True
            return out
        except urllib.error.HTTPError as e:
            if ok_missing and e.code in (404, 409):
                return None
            if e.code >= 500 or e.code == 429:
                last = f"GitHub {e.code}"
                time.sleep(2 + attempt * 2)
                continue
            msg = ""
            try:
                msg = json.loads(e.read()).get("message", "")
            except Exception:
                pass
            hints = {401: "token refusé (invalide ou expiré)",
                     403: "le token n'a pas le droit d'écrire (donne-lui Contents : Read and write)",
                     404: "dépôt introuvable, ou le token n'y a pas accès"}
            raise GitHubError(f"GitHub {e.code} : {hints.get(e.code, msg or 'erreur')}") from None
        except (urllib.error.URLError, OSError, http.client.HTTPException) as e:
            last = getattr(e, "reason", e)
            time.sleep(1 + attempt)
    raise GitHubError(f"GitHub injoignable après 7 essais : {last}")


def push(token, repo, files, message):
    """Envoie {chemin: octets} en un seul commit. Renvoie (branche, changé ?)."""
    if not token:
        raise GitHubError("Aucun token GitHub d'envoi enregistré.")
    repo = clean_repo(repo)
    USED_DIRECT.v = False
    with LOCK:
        info = _call(token, "GET", f"/repos/{repo}")
        if not info.get("permissions", {}).get("push", True):
            raise GitHubError("Le token n'a pas le droit d'écrire dans ce dépôt.")
        branch = info.get("default_branch") or "main"
        ref = _call(token, "GET", f"/repos/{repo}/git/ref/heads/{branch}", ok_missing=True)
        if ref is None:   # dépôt vide : premier fichier pour créer la branche
            _call(token, "PUT", f"/repos/{repo}/contents/.gitignore", {
                "message": "Création du dépôt", "branch": branch,
                "content": base64.b64encode(GITIGNORE.encode()).decode()})
            ref = _call(token, "GET", f"/repos/{repo}/git/ref/heads/{branch}")
        head = ref["object"]["sha"]
        base_tree = _call(token, "GET", f"/repos/{repo}/git/commits/{head}")["tree"]["sha"]
        tree = []
        for path, content in files.items():
            blob = _call(token, "POST", f"/repos/{repo}/git/blobs", {
                "content": base64.b64encode(content).decode(), "encoding": "base64"})
            tree.append({"path": path, "mode": "100644", "type": "blob", "sha": blob["sha"]})
        new_tree = _call(token, "POST", f"/repos/{repo}/git/trees", {"base_tree": base_tree, "tree": tree})["sha"]
        if new_tree == base_tree:
            return branch, False
        commit = _call(token, "POST", f"/repos/{repo}/git/commits",
                       {"message": message, "tree": new_tree, "parents": [head]})["sha"]
        _call(token, "PATCH", f"/repos/{repo}/git/refs/heads/{branch}", {"sha": commit})
        return branch, True


def raw_urls(repo, branch="main"):
    repo = clean_repo(repo)
    return [f"https://raw.githubusercontent.com/{repo}/{branch}/{f}" for f in FILES]


def publish_links(token, repo, links, label):
    texts, kept = split_links(links)
    files = {name: text.encode("utf-8") for name, text in zip(FILES, texts)}
    branch, changed = push(token, repo, files, f"Mise à jour des liens VPN : {kept} liens ({label})")
    return {"kept": kept, "skipped": len(links) - kept, "changed": changed, "urls": raw_urls(repo, branch)}


def publish_code(token, repo, folder):
    files = {".gitignore": GITIGNORE.encode()}
    for name in CODE_FILES:
        p = os.path.join(folder, name)
        if os.path.isfile(p):
            with open(p, "rb") as f:
                files[name] = f.read()
    files["README.md"] = (
        "# VPN EX\n\nCollecteur de configurations VPN / V2Ray (Telegram, GitHub, sites publics).\n\n"
        "Les fichiers `vpn_1.txt`, `vpn_2.txt` et `vpn_3.txt` sont remplacés après chaque cycle "
        "par les nouveaux liens trouvés (15 Mo max chacun).\n\n"
        "Lancer : `python app.py` (Python 3.12, `pip install pywebview`).\n\n"
        "Les serveurs gratuits sont publics et gérés par des inconnus : à utiliser pour des tests, "
        "pas pour des données sensibles.\n").encode("utf-8")
    branch, changed = push(token, repo, files, "Mise à jour du code de VPN EX")
    return {"files": len(files), "changed": changed, "branch": branch}
