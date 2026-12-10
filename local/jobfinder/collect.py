"""Daily run: visit every careers site in settings, filter and score jobs, save data/jobs.json.

    python -m jobfinder.collect            (run now)
    python -m jobfinder.collect --daily    (what the 10 AM task runs; opens the page if there are new jobs)
"""
import json
import os
import random
import re
import subprocess
import sys
import time
import traceback
from datetime import datetime, timedelta

from jobfinder import ai, filters, readers, settings as settings_mod

LOCK = settings_mod.DATA / "running.lock"
STOP = settings_mod.DATA / "stop.flag"  # the page's Stop button creates this


class Stopped(BaseException):
    """Raised inside a site read when she presses Stop (BaseException so readers' error handling lets it through)."""


_armed = [False]  # only interrupt while a site is being read
_stopped = [False]


def stop_requested():
    return STOP.exists()


def classify(e):
    kind = getattr(e, "kind", None)
    if kind:
        return kind
    m = str(e).lower()
    if any(x in m for x in ("timeout", "err_name", "err_connection", "err_tunnel", "err_address", "name or service", "getaddrinfo", "err_internet")):
        return "down"
    if any(x in m for x in ("403", "429", "blocking", "forbidden")):
        return "blocked"
    return "error"


def norm_key(job):
    t = re.sub(r"[^a-z0-9]+", " ", job["title"].lower()).strip()
    c = re.sub(r"[^a-z0-9]+", " ", (job.get("company") or "").lower()).strip()
    return f"{c}|{t}"


def make_wanted(must):
    def wanted(job):  # cheap title check before downloading a full description
        t = job["title"]
        if not filters.location_ok(job.get("location", ""), must) or filters.is_sales(t) or filters.is_too_senior_title(t):
            return False
        if filters.OFF_FIELD_RE.search(t):
            return False
        hits, _ = filters.categorise(t)
        return bool(hits) or bool(filters.FRESHER_RE.search(t))
    return wanted


def run(daily=False):
    for stream in (sys.stdout, sys.stderr):  # Windows consoles can't print every character
        if stream is not None and hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    S = settings_mod.load()
    settings_mod.DATA.mkdir(exist_ok=True)
    logf = open(settings_mod.LOG, "w", encoding="utf-8")

    def log(msg):
        line = f"{datetime.now():%H:%M:%S} {msg}"
        print(line, flush=True)
        logf.write(line + "\n")
        logf.flush()
        if _armed[0] and STOP.exists():
            _armed[0] = False
            raise Stopped()

    if LOCK.exists() and time.time() - LOCK.stat().st_mtime < 3 * 3600:
        log("Another search is already running.")
        return 0
    from jobfinder import repair
    repair.stop_if_running()  # a new search takes priority over fixing sites
    STOP.unlink(missing_ok=True)
    _stopped[0] = False
    LOCK.write_text(f"{time.time()} {os.getpid()}")
    try:
        result = _run(S, log, daily)
    except Exception:
        log("Search stopped with an error:\n" + traceback.format_exc())
        result = 0
    finally:
        _armed[0] = False
        LOCK.unlink(missing_ok=True)
        STOP.unlink(missing_ok=True)
        logf.close()
    if _stopped[0]:
        return result  # she stopped it: don't start fixing sites in the background either
    repair.start_in_background()  # fix failed sites now that the search is done
    return result


def _run(S, log, daily):
    now = datetime.now()
    today = now.strftime("%Y-%m-%d")
    previous, previous_sources = {}, []
    if settings_mod.JOBS.exists():
        try:
            _prev_data = json.loads(settings_mod.JOBS.read_text(encoding="utf-8"))
            previous = {j["id"]: j for j in _prev_data["jobs"]}
            previous_sources = _prev_data.get("sources", [])
        except Exception:
            pass

    kw = S["keywords"]
    filters.use_settings(S)
    must = S.get("location_must_contain", [])
    aiS = S["ai"]
    ai.reset()
    ai.set_logger(log)
    log(f"AI: Gemini {'on' if aiS.get('gemini_api_key') else 'off (no key)'} (reads difficult sites), "
        f"Ollama {aiS.get('ollama_model')} {'ready' if ai.ollama_available(aiS) else 'not available'} (fit check{'' if ai.local_only(aiS) else ', Gemini may help'})")

    wanted = make_wanted(must)

    kept, status, failed = {}, [], set()
    from jobfinder import repair
    recipes = repair.load_recipes()
    repair_queue = []

    def take(name, kind, raw, t0):
        reasons, n = {}, 0
        # Company websites list cities without "India" ("Vadodara"); only filter location on global sources.
        loc_rule = [] if kind == "Website" else must
        for job in raw:
            ok, why = filters.evaluate(job, loc_rule)
            reasons[why] = reasons.get(why, 0) + 1
            if ok:
                kept[job["id"]] = job
                n += 1
        status.append({"source": name, "kind": kind, "ok": True, "fetched": len(raw), "kept": n})
        log(f"  OK  {name}: {len(raw)} jobs found, {n} match ({time.time() - t0:.0f}s)")

    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=not S.get("show_browser"), executable_path=os.environ.get("JOBFINDER_CHROME") or None)
        ctx = browser.new_context(locale="en-IN", timezone_id="Asia/Kolkata", viewport={"width": 1366, "height": 900})
        companies = [c for c in S["companies"] if c.get("url") and c.get("enabled", True)]
        log(f"Checking {len(companies)} careers sites…")
        checked = set()
        for c in companies:
            if stop_requested():
                _stopped[0] = True
                break
            name, url = c["name"], c["url"].strip()
            kind = readers.detect(url)
            t0 = time.time()
            log(f"- {name} ({kind})")
            if not readers.robots_allows(url):
                status.append({"source": name, "kind": kind, "ok": False, "url": url, "problem": "robots",
                               "error": "This site asks automated tools not to visit this page (robots.txt). Open it yourself."})
                failed.add(name)
                log("    skipped: robots.txt asks tools not to visit")
                continue
            recipe = recipes.get(name) if kind == "Website" else None
            try:
                fn = readers.READERS[kind]
                _armed[0] = True
                raw = fn(ctx, name, url, wanted, log, aiS, recipe) if kind == "Website" else fn(ctx, name, url, wanted, log)
                _armed[0] = False
                take(name, kind, raw, t0)
                checked.add(name)
                if recipe:
                    recipe.update({"last_ok": today, "fails": 0})
                    status[-1]["fixed"] = recipe.get("saved")
            except Stopped:
                _stopped[0] = True
                break
            except Exception as e:
                _armed[0] = False
                checked.add(name)
                msg = str(e).splitlines()[0][:200]
                prob = classify(e)
                status.append({"source": name, "kind": kind, "ok": False, "url": url, "problem": prob, "error": msg})
                failed.add(name)
                log(f"    needs a look ({prob}): {msg}")
                if prob == "recipe_broke":
                    recipes.pop(name, None)
                if kind == "Website" and prob in ("no_jobs", "recipe_broke"):
                    repair_queue.append({"name": name, "url": url, "problem": prob})
            time.sleep(random.uniform(4, 8))  # slow and polite
        browser.close()
    if _stopped[0]:
        # Sites not reached keep their earlier status and jobs.
        rest = {c["name"] for c in companies} - checked
        failed |= rest
        status.extend(p for p in previous_sources if p.get("source") in rest)
        log(f"Stopped by you after {len(checked)} of {len(companies)} sites. Saving the jobs found so far…")
    repair.save_recipes(recipes)
    repair.save_queue(repair_queue)
    if repair_queue:
        log(f"{len(repair_queue)} site(s) opened but showed no jobs; they'll be looked at after this search.")

    allkw = kw.get("include", [])
    for label, key_ok, fn in () if _stopped[0] else (
        ("Adzuna (job boards)", S.get("adzuna_app_id") and S.get("adzuna_app_key"), lambda: readers.read_adzuna(S["adzuna_app_id"], S["adzuna_app_key"], allkw)),
        ("Jooble (job boards)", S.get("jooble_key"), lambda: readers.read_jooble(S["jooble_key"], allkw)),
    ):
        if not key_ok:
            status.append({"source": label, "kind": "API", "ok": False, "skipped": True, "error": "Not set up (add a free key in Settings)"})
            continue
        t0 = time.time()
        log(f"- {label}")
        try:
            take(label, "API", fn(), t0)
        except Exception as e:
            status.append({"source": label, "kind": "API", "ok": False, "error": str(e)[:200]})
            log(f"    failed: {e}")

    # Keep earlier jobs from sites that failed today (re-checked against today's keywords).
    cutoff = (now - timedelta(days=S.get("max_age_days", 45))).strftime("%Y-%m-%d")
    for jid, old in previous.items():
        if jid not in kept and old.get("company") in failed and old.get("last_seen", "") >= cutoff:
            if filters.evaluate(old, must)[0]:
                kept[jid] = old

    by_key = {}
    for jid, job in kept.items():
        old = previous.get(jid, {})
        job["first_seen"] = old.get("first_seen", today)
        job.setdefault("last_seen", today)
        if job.get("company") not in failed:
            job["last_seen"] = today
        for k in ("ai_fit", "ai_reason"):
            if k in old:
                job[k] = old[k]
        k = norm_key(job)
        if k not in by_key or job["source"].startswith("Company site"):
            by_key[k] = job

    jobs = sorted(by_key.values(), key=lambda j: -j["score"])

    def save():
        for j in jobs:
            j["description"] = (j.get("description") or "")[:400]
        out = {"updated": now.isoformat(timespec="minutes"), "sources": status, "jobs": jobs, "new_today": new_today}
        tmp = settings_mod.JOBS.with_suffix(".tmp")
        tmp.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
        tmp.replace(settings_mod.JOBS)

    new_today = sum(1 for j in jobs if j["first_seen"] == today and j["id"] not in previous)
    save()  # the page is ready now; the AI fit check below only adds scores
    log(f"Found {len(jobs)} jobs, {new_today} new today. Page updated.")

    # AI fit check for jobs not scored yet: best matches first, a limited number per run, at most ~15 minutes, on this laptop only (Ollama).
    if aiS.get("fit_check") and ai.thinker_available(aiS) and not _stopped[0]:
        todo = [j for j in jobs if "ai_fit" not in j][: int(aiS.get("fit_check_max_per_run", 25))]
        if todo:
            log(f"AI fit check for {len(todo)} jobs...")
            t_end, done = time.time() + 900, 0
            for j in todo:
                if not ai.thinker_available(aiS) or time.time() > t_end or stop_requested():
                    break
                try:
                    res = ai.fit_check(j, aiS)
                except Exception:
                    res = None
                if res:
                    j["ai_fit"], j["ai_reason"] = res
                    done += 1
            if stop_requested():
                _stopped[0] = True
                log("AI fit check stopped by you.")
            log(f"AI fit check done: {done} of {len(todo)} scored." + ("" if done == len(todo) else " The rest will be tried next time."))
            save()

    if daily and new_today and S.get("open_page_after_daily_run"):
        flags = 0x00000008 | 0x00000200 if sys.platform == "win32" else 0  # DETACHED_PROCESS | NEW_PROCESS_GROUP
        subprocess.Popen([sys.executable, "-m", "jobfinder.server", "--open"], cwd=str(settings_mod.ROOT), start_new_session=sys.platform != "win32", creationflags=flags)
    return new_today


def auto_update():
    """Before the daily search: get the newest version from GitHub. Returns True if a new
    process (running the new code) has taken over the search."""
    if not settings_mod.load().get("auto_update", True):
        return False
    try:
        from jobfinder import updater
        lines = []
        if not updater.update(log=lines.append):
            return False
        settings_mod.DATA.mkdir(exist_ok=True)
        (settings_mod.DATA / "last_update.log").write_text("\n".join(lines), encoding="utf-8")
    except Exception:
        return False
    subprocess.Popen([sys.executable, "-m", "jobfinder.collect", "--daily", "--no-update"], cwd=str(settings_mod.ROOT),
                     start_new_session=sys.platform != "win32", creationflags=0x08000000 if sys.platform == "win32" else 0)
    return True


if __name__ == "__main__":
    daily = "--daily" in sys.argv
    if daily and "--no-update" not in sys.argv and auto_update():
        sys.exit(0)
    run(daily=daily)
