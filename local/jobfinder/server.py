"""The job page on this laptop: http://127.0.0.1:8765

    python -m jobfinder.server --open
"""
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from jobfinder import ai, settings as settings_mod

PORT = 8765
URL = f"http://127.0.0.1:{PORT}/"
WEB = settings_mod.ROOT / "web"
_run_proc = None
_update = {"state": "idle", "log": []}  # idle | working | restarting | done | failed


def running():
    return (_run_proc is not None and _run_proc.poll() is None) or (settings_mod.DATA / "running.lock").exists()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype + ("; charset=utf-8" if "json" in ctype or "html" in ctype or "text" in ctype else ""))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            return self._send(200, (WEB / "index.html").read_bytes(), "text/html")
        if path == "/api/data":
            jobs = {"jobs": [], "sources": [], "updated": None}
            if settings_mod.JOBS.exists():
                try:
                    jobs = json.loads(settings_mod.JOBS.read_text(encoding="utf-8"))
                except Exception:
                    pass
            from jobfinder import repair
            return self._send(200, {**jobs, "settings": settings_mod.load(), "running": running(),
                                    "recipes": repair.load_recipes(), "repair_log": repair._read(repair.REPAIR_LOG, {}),
                                    "repair_queue": repair._read(repair.QUEUE, []), "repairing": repair.running(),
                                    "retries": _retries(), "pack": _pack_info()})
        if path == "/api/status":
            log = settings_mod.LOG.read_text(encoding="utf-8")[-6000:] if settings_mod.LOG.exists() else ""
            S = settings_mod.load()
            from jobfinder import repair
            return self._send(200, {"running": running(), "log": log, "repairing": repair.running(),
                                    "ollama": ai.ollama_available(S["ai"]), "gemini": bool(S["ai"].get("gemini_api_key")),
                                    "stopping": (settings_mod.DATA / "stop.flag").exists(),
                                    "retries": _retries()})
        if path == "/api/version":
            from jobfinder import updater
            return self._send(200, {**updater.check(use_cache="fresh" not in self.path), "update": _update})
        return self._send(404, {"error": "not found"})

    def do_POST(self):
        global _run_proc
        # Only accept requests from this page (blocks other websites from changing her settings).
        origin = self.headers.get("Origin") or ""
        if origin and not origin.startswith(f"http://127.0.0.1:{PORT}") and not origin.startswith(f"http://localhost:{PORT}"):
            return self._send(403, {"error": "forbidden"})
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}")
        if self.path == "/api/settings":
            S = settings_mod.load()
            for k in ("keywords", "companies", "ai", "adzuna_app_id", "adzuna_app_key", "jooble_key", "show_browser", "open_page_after_daily_run", "auto_update"):
                if k in body:
                    S[k] = body[k] if not isinstance(body[k], dict) or not isinstance(S.get(k), dict) else {**S[k], **body[k]}
            settings_mod.save(S)
            return self._send(200, {"ok": True})
        if self.path == "/api/run":
            if not running():
                _run_proc = subprocess.Popen([sys.executable, "-m", "jobfinder.collect"], cwd=str(settings_mod.ROOT),
                                             start_new_session=sys.platform != "win32", creationflags=0x08000000 if sys.platform == "win32" else 0)  # no console window
            return self._send(200, {"ok": True})
        if self.path == "/api/retry":
            from jobfinder import repair, retry
            name = str(body.get("name", ""))
            if not any(c["name"] == name for c in settings_mod.load()["companies"]):
                return self._send(200, {"ok": False, "error": "Unknown company."})
            if running():
                return self._send(200, {"ok": False, "error": "A search is running. Retry after it finishes."})
            if any(retry.busy(n) for n in retry.read_status()):
                return self._send(200, {"ok": False, "error": "Another retry is running. One at a time, please."})
            repair.stop_if_running()  # her retry comes first; the nightly repair picks up again after the next search
            retry.set_status(name, state="working", step="Starting…", summary="", result="")
            subprocess.Popen([sys.executable, "-m", "jobfinder.retry", name], cwd=str(settings_mod.ROOT),
                             start_new_session=sys.platform != "win32", creationflags=0x08000000 if sys.platform == "win32" else 0)
            return self._send(200, {"ok": True})
        if self.path == "/api/stop":
            return self._send(200, stop_everything())
        if self.path == "/api/update":
            from jobfinder import repair
            if running():
                return self._send(200, {"ok": False, "error": "A search is running. Update after it finishes."})
            if _update["state"] in ("working", "restarting"):
                return self._send(200, {"ok": True})
            repair.stop_if_running()
            _update.update(state="working", log=[])
            threading.Thread(target=_do_update, args=(self.server,), daemon=True).start()
            return self._send(200, {"ok": True})
        return self._send(404, {"error": "not found"})


def stop_everything():
    """Stop button: a search stops after the current site and saves what it found; a retry or the
    background repair is ended right away (repair results are saved after each site)."""
    from jobfinder import collect, repair, retry
    stopping = False
    if running():
        stopping = True
        collect.STOP.write_text(str(time.time()))
        threading.Thread(target=_force_stop_later, daemon=True).start()
    if repair.running():
        repair.stop_if_running()
        stopping = True
    for name, r in retry.read_status().items():
        if r.get("state") == "working":
            if r.get("pid"):
                repair.kill_pid(int(r["pid"]))
            retry.set_status(name, state="stopped", step="", summary="")
            stopping = True
    return {"ok": True, "stopping": stopping}


def _force_stop_later():
    """If the search hasn't wrapped up within 2 minutes (a site that hangs), end it."""
    from jobfinder import collect, repair
    lock = settings_mod.DATA / "running.lock"
    for _ in range(120):
        if not lock.exists():
            return
        time.sleep(1)
    try:
        repair.kill_pid(int(lock.read_text().split()[1]))
    except Exception:
        pass
    if _run_proc is not None and _run_proc.poll() is None:
        _run_proc.kill()
    lock.unlink(missing_ok=True)
    collect.STOP.unlink(missing_ok=True)


def _pack_info():
    from jobfinder import packs
    S = settings_mod.load()
    p = packs.get(S.get("pack", "pharma"))
    return {"name": p.NAME, "tagline": p.TAGLINE, "max_years": S.get("max_years", p.MAX_YEARS)}


def _retries():
    from jobfinder import retry
    st = retry.read_status()
    for n, v in st.items():  # a retry whose process died shows as failed, not "working" forever
        if v.get("state") == "working" and not retry.busy(n):
            v.update(state="failed", summary=v.get("summary") or "The retry stopped unexpectedly. Try again.")
    return st


def _do_update(srv):
    from jobfinder import updater
    try:
        changed = updater.update(log=_update["log"].append)
    except Exception as e:
        _update["log"].append(f"Update failed: {e}. Nothing important was lost; try again later.")
        _update["state"] = "failed"
        return
    if not changed:
        _update["state"] = "done"
        return
    # Start the new version of this page server, then step aside so it can take the port.
    _update["state"] = "restarting"
    flags = 0x00000008 | 0x00000200 if sys.platform == "win32" else 0  # DETACHED_PROCESS | NEW_PROCESS_GROUP
    subprocess.Popen([sys.executable, "-m", "jobfinder.server", "--wait-port"], cwd=str(settings_mod.ROOT), start_new_session=sys.platform != "win32", creationflags=flags)
    time.sleep(1.5)  # let the page see "restarting"
    srv.shutdown()
    srv.server_close()
    os._exit(0)


def already_running():
    try:
        with urllib.request.urlopen(URL + "api/status", timeout=2):
            return True
    except Exception:
        return False


def main():
    from jobfinder import schedule
    schedule.remove_old()  # older versions searched daily at 10 AM; now only on "Search now"
    if "--wait-port" in sys.argv:  # started by an update: wait for the old server to exit
        for _ in range(60):
            if not already_running():
                break
            time.sleep(0.5)
    if already_running():
        if "--open" in sys.argv:
            webbrowser.open(URL)
        return
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError:
        print(f"Port {PORT} is busy."); return
    print(f"Job Finder is running at {URL}  (close this window to stop it)")
    if "--open" in sys.argv:
        threading.Timer(0.8, lambda: webbrowser.open(URL)).start()
    srv.serve_forever()


if __name__ == "__main__":
    main()
