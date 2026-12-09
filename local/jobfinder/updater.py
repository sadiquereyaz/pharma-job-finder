"""Self-update from GitHub. Replaces only the app's own files; never touches data\\ (settings, jobs,
saved repair paths) or .venv\\ (installed Python packages).

    python -m jobfinder.updater          check and update now (shows progress)
"""
import io
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile

from jobfinder import settings as settings_mod

REPO = "sadiquereyaz/pharma-job-finder"
BRANCH = "main"
SUBDIR = "local"  # the laptop app lives in this folder of the repo
BASE = os.environ.get("JOBFINDER_UPDATE_BASE")  # for testing only
ROOT = settings_mod.ROOT
KEEP = {"data", ".venv", ".git"}  # never replaced
CACHE = settings_mod.DATA / "update_check.json"


def local_version():
    try:
        return (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    except Exception:
        return "0"


def _get(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "job-finder-updater", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def remote_version():
    url = (BASE or f"https://raw.githubusercontent.com/{REPO}/{BRANCH}") + f"/{SUBDIR}/VERSION?t={int(time.time())}"
    return _get(url, 15).decode().strip()


def newer(a, b):
    """True if version a is newer than b (versions like 2026.12.09.2)."""
    def key(v):
        return [int(x) if x.isdigit() else 0 for x in v.split(".")]
    return key(a) > key(b)


def check(use_cache=True):
    """Returns {"local", "remote", "available"}; remote is None when offline."""
    if use_cache and CACHE.exists():
        try:
            c = json.loads(CACHE.read_text())
            if time.time() - c["at"] < 3600 and c.get("local") == local_version():
                return c
        except Exception:
            pass
    loc = local_version()
    try:
        rem = remote_version()
    except Exception:
        rem = None
    c = {"local": loc, "remote": rem, "available": bool(rem and newer(rem, loc)), "at": time.time()}
    try:
        settings_mod.DATA.mkdir(exist_ok=True)
        CACHE.write_text(json.dumps(c))
    except Exception:
        pass
    return c


def update(log=print, force=False):
    """Download and install the newest version. Returns True if files were updated."""
    info = check(use_cache=False)
    if info["remote"] is None:
        log("Couldn't reach GitHub to check for updates (no internet?).")
        return False
    if not info["available"] and not force:
        log(f"Already up to date (version {info['local']}).")
        return False
    log(f"Updating from version {info['local']} to {info['remote']}...")
    url = (BASE + "/archive.zip") if BASE else f"https://codeload.github.com/{REPO}/zip/refs/heads/{BRANCH}"
    z = zipfile.ZipFile(io.BytesIO(_get(url, 120)))
    top = z.namelist()[0].split("/")[0]
    prefix = f"{top}/{SUBDIR}/"
    files = [n for n in z.namelist() if n.startswith(prefix) and not n.endswith("/")]
    if not any(n.endswith("jobfinder/collect.py") for n in files):
        log("The download didn't look right; nothing was changed.")
        return False

    old_req = (ROOT / "requirements.txt").read_text(encoding="utf-8") if (ROOT / "requirements.txt").exists() else ""
    staging = ROOT / ".update_tmp"
    shutil.rmtree(staging, ignore_errors=True)
    for n in files:
        rel = n[len(prefix):]
        if rel.split("/")[0] in KEEP:
            continue
        dest = staging / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(z.read(n))

    # Swap in app folders whole (so deleted files go away), then single files. data\ and .venv\ are untouched.
    old = ROOT / ".update_old"
    shutil.rmtree(old, ignore_errors=True)
    old.mkdir()
    for item in staging.iterdir():
        target = ROOT / item.name
        if item.is_dir():
            try:
                if target.exists():
                    os.replace(target, old / item.name)
                os.replace(item, target)
            except OSError:  # a file is in use (Windows): copy over the old folder instead
                shutil.copytree(item, target, dirs_exist_ok=True)
        else:
            shutil.copy2(item, target)
    shutil.rmtree(staging, ignore_errors=True)
    shutil.rmtree(old, ignore_errors=True)

    new_req = (ROOT / "requirements.txt").read_text(encoding="utf-8") if (ROOT / "requirements.txt").exists() else ""
    if new_req != old_req:
        log("Installing updated components...")
        py = sys.executable.replace("pythonw.exe", "python.exe")
        flags = 0x08000000 if sys.platform == "win32" else 0
        subprocess.run([py, "-m", "pip", "install", "-q", "-r", str(ROOT / "requirements.txt")], creationflags=flags)
        subprocess.run([py, "-m", "playwright", "install", "chromium"], creationflags=flags)
    try:
        CACHE.unlink()
    except Exception:
        pass
    log(f"Updated to version {local_version()}.")
    return True


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        if s is not None and hasattr(s, "reconfigure"):
            s.reconfigure(errors="replace")
    update(force="--force" in sys.argv)
    if sys.stdin and sys.stdin.isatty() and "--no-pause" not in sys.argv:
        input("Press Enter to close")
