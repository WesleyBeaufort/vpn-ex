"""Processus de collecte : téléchargent et analysent hors du programme principal, pour utiliser
plusieurs cœurs et laisser l'interface fluide. Seules les configs nouvelles sont renvoyées."""
import multiprocessing as mp
import os
import queue
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor


def worker(tasks, results, stop, threads, pages):
    import social_v2ray_scraper as core
    import vpn_sites
    parent = mp.parent_process()

    def watch():
        while True:
            if stop.is_set():
                core.STOP_CYCLE_EVENT.set()
            if parent is not None and not parent.is_alive():
                os._exit(0)
            time.sleep(0.5)
    try:
        threading.Thread(target=watch, daemon=True).start()
        core.apply_net_settings()
        vpn_sites._REPO_SLOTS = threading.Semaphore(2)
        vpn_sites._SITE_SLOTS = threading.Semaphore(6)
        c = sqlite3.connect(core.DB_FILE, timeout=60)
        known = {int(r[0], 16) for r in c.execute("SELECT fp FROM known_fps")}  # tout ce qui a déjà été vu
        c.close()

        def is_known(link):
            return int(core.canonicalize_node(link)[0][:16], 16) in known

        def run(task):
            kind, key, label, extra = task
            try:
                if kind == "tg":
                    _, links, chs, pastes, err = core.fetch_telegram_channel(key, pages, extra, is_known)
                else:
                    _, links, chs, pastes, err = core.fetch_alt_source(key, extra)
                new, dup = {}, 0
                for link in links:
                    fp, proto, host, port = core.canonicalize_node(link)
                    if fp in new or int(fp[:16], 16) in known:
                        dup += 1
                    else:
                        new[fp] = (link, proto, host, port)
                if kind == "alt":
                    results.put(("extra", vpn_sites.drain_ovpn(), vpn_sites.drain_handles()))
                results.put((kind, key, label, new, dup, chs, pastes, bool(err)))
            except Exception:
                results.put((kind, key, label, {}, 0, set(), set(), True))

        slots = threading.Semaphore(threads)   # ne prend une tâche que si un thread est libre : garde l'ordre de priorité
        with ThreadPoolExecutor(threads) as ex:
            while not stop.is_set():
                slots.acquire()
                task = tasks.get()
                if task is None:
                    break
                ex.submit(run, task).add_done_callback(lambda _: slots.release())
        results.put(("end", None, None))
    except Exception as e:
        results.put(("fail", repr(e)[:200], set()))


def collect(items, threads, pages, should_stop, on_end):
    """Répartit les tâches (type, clé, libellé, option) ; renvoie les résultats au fil de l'eau."""
    ctx = mp.get_context("spawn")
    n = max(1, min(6, (os.cpu_count() or 4) // 3, threads // 40 or 1))
    tasks, results, stop = ctx.Queue(), ctx.Queue(), ctx.Event()
    procs = [ctx.Process(target=worker, args=(tasks, results, stop, max(1, threads // n), pages), daemon=True) for _ in range(n)]
    for p in procs:
        p.start()
    for it in items:
        tasks.put(it)
    for _ in procs:
        tasks.put(None)
    ended, stop_at, errors = 0, None, []
    try:
        while ended < n:
            if stop_at is None and should_stop():
                stop.set()
                stop_at = time.time()
            if stop_at and time.time() - stop_at > 5:
                break
            try:
                r = results.get(timeout=0.5)
            except queue.Empty:
                if not any(p.is_alive() for p in procs):
                    break
                continue
            if r[0] == "end":
                ended += 1
            elif r[0] == "extra":
                on_end(r[1], r[2])
            elif r[0] == "fail":
                ended += 1
                errors.append(r[1])
            else:
                yield r
    finally:
        stop.set()
        tasks.cancel_join_thread()
        end = time.time() + 2
        for p in procs:
            p.join(max(0, end - time.time()))
            if p.is_alive():
                p.terminate()
    if errors and len(errors) == n:
        raise RuntimeError(errors[0])
