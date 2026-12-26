"""VPN EX — application de bureau (fenêtre native + moteur de collecte intégré)."""
import multiprocessing

if __name__ == "__main__":
    multiprocessing.freeze_support()   # les processus de collecte de l'exe démarrent ici, sans ouvrir de fenêtre

import socket
import sys
import urllib.request
import webbrowser

import webview

import social_v2ray_scraper as core

URL = f"http://127.0.0.1:{core.HTTP_PORT}/"


class Api:
    def open_url(self, url):
        if url.startswith("https://"):
            webbrowser.open(url)

    def save_url(self, path, name):
        try:
            data = urllib.request.urlopen(URL.rstrip("/") + path, timeout=60).read()
            win = webview.windows[0]
            dest = win.create_file_dialog(webview.SAVE_DIALOG, save_filename=name)
            if not dest:
                return "Annulé"
            dest = dest if isinstance(dest, str) else dest[0]
            with open(dest, "wb") as f:
                f.write(data)
            return f"Enregistré : {dest}"
        except Exception as e:
            return f"Erreur : {e}"


def port_busy(port):
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) == 0


LOADING = """<html><body style="margin:0;background:#0a0d14;color:#e8eef9;font-family:Segoe UI,sans-serif;display:grid;place-items:center;height:100vh">
<div style="text-align:center"><div style="font-size:44px">🛰️</div><h2 style="margin:8px 0">VPN EX</h2>
<div style="color:#8393b2">Démarrage du moteur… (jusqu'à 30 s avec une grosse base)</div></div></body></html>"""


def boot(window):
    try:
        core.start_backend("127.0.0.1")
        window.load_url(URL)
    except Exception as e:
        window.load_html(f"<body style='background:#0a0d14;color:#fca5a5;font-family:Segoe UI;padding:30px'><h2>Erreur au démarrage</h2><pre>{e}</pre></body>")


def main():
    if port_busy(core.HTTP_PORT):
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, "VPN EX est déjà ouvert (vérifie la barre des tâches ou le Gestionnaire des tâches).", "VPN EX", 0x40)
        sys.exit(0)
    win = webview.create_window("VPN EX — Collecteur", html=LOADING, width=1320, height=860, min_size=(1000, 650),
                                background_color="#0a0d14", js_api=Api())
    webview.start(boot, win)


if __name__ == "__main__":
    main()
