"""Repair pass: after the daily search, look again at sites that opened but showed no jobs.

The local AI (Ollama only) sees the page title, a little of its text and a numbered list of buttons,
links and boxes, and picks ONE step at a time (click / type a search word / pick from a list / scroll).
When a path reaches a job list, the steps are saved as a "recipe" and the next daily search follows
them without AI. If a recipe stops working, the site comes back here.

It never solves CAPTCHAs, never signs in, never types personal details, and respects robots.txt.

    python -m jobfinder.repair      (normally started automatically after a search)
"""
import json
import os
import signal
import subprocess
import sys
import time
from datetime import datetime

from jobfinder import ai, readers, settings as settings_mod

DATA = settings_mod.DATA
RECIPES = DATA / "recipes.json"
QUEUE = DATA / "repair_queue.json"
REPAIR_LOG = DATA / "repair_log.json"
LOCK = DATA / "repair.lock"
TEXT_LOG = DATA / "last_repair.log"

MAX_SITES, MAX_STEPS, TIME_CAP = 10, 8, 25 * 60


def _read(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _write(path, data):
    DATA.mkdir(exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def load_recipes():
    return _read(RECIPES, {})


def save_recipes(r):
    _write(RECIPES, r)


def save_queue(q):
    _write(QUEUE, q)


def running():
    return LOCK.exists() and time.time() - LOCK.stat().st_mtime < 2 * 3600


def start_in_background():
    S = settings_mod.load()
    if not _read(QUEUE, []) or running() or not ai.thinker_available(S["ai"]):
        return
    exe = sys.executable
    if sys.platform == "win32" and exe.lower().endswith("python.exe"):
        exe = exe[:-10] + "pythonw.exe"  # no console window
    flags = 0x00000008 | 0x00000200 if sys.platform == "win32" else 0
    subprocess.Popen([exe, "-m", "jobfinder.repair"], cwd=str(settings_mod.ROOT), start_new_session=sys.platform != "win32", creationflags=flags)


def stop_if_running():
    if not running():
        return
    try:
        kill_pid(int(LOCK.read_text().split()[0]))
    except Exception:
        pass
    LOCK.unlink(missing_ok=True)


def kill_pid(pid):
    """End a Job Finder process and the browser it started."""
    try:
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True,
                           creationflags=0x08000000)
        else:
            os.kill(pid, signal.SIGTERM)
    except Exception:
        pass


def _describe(el):
    bits = [f"[{el['i']}] {el['tag']}"]
    if el.get("type") and el["tag"] == "input":
        bits.append(f"type={el['type']}")
    if el.get("text"):
        bits.append(f'"{el["text"]}"')
    if el.get("placeholder"):
        bits.append(f'placeholder="{el["placeholder"]}"')
    if el.get("options"):
        bits.append("options=" + " | ".join(el["options"][:12]))
    return " ".join(bits)


def _ask(page, els, tried, aiS, context=""):
    text = page.inner_text("body")[:1500].replace("\n", " ")
    prompt = (
        "You are helping find the list of job openings on a company careers website.\n"
        "Goal: reach a page that lists individual job openings (job titles), ideally for India.\n"
        "Rules: never sign in, never create an account, never fill in personal details, never try to solve a CAPTCHA. "
        "You may only type short search words (like 'India' or 'regulatory') into search boxes.\n\n"
        + (context + "\n\n" if context else "")
        + f"PAGE TITLE: {page.title()}\nURL: {page.url}\nTEXT (start): {text}\n\n"
        "ELEMENTS:\n" + "\n".join(_describe(e) for e in els) + "\n\n"
        + ("STEPS ALREADY TRIED:\n" + "\n".join(tried) + "\n\n" if tried else "")
        + "Choose ONE next step. Reply with JSON only:\n"
        '{"action": "click" | "type" | "select" | "scroll" | "done" | "give_up", "element": <number or null>, '
        '"text": "<search words or option, if any>", "reason": "<short>"}\n'
        'Use "done" if this page already lists job openings. Use "give_up" if it needs signing in or there is no way forward.'
    )
    return ai.ask_json(prompt, aiS, local_only=ai.local_only(aiS))


def repair_site(ctx, site, aiS, log, max_steps=MAX_STEPS, context=""):
    """Returns (outcome, steps, notes). outcome: fixed / blocked / login / robots / gave_up / error."""
    page = ctx.new_page()
    payloads = readers.watch_json(page)
    steps, notes = [], []
    try:
        page.goto(site["url"], wait_until="domcontentloaded", timeout=60000)
        readers.settle(page, 1500)
        for n in range(max_steps):
            prob = readers.page_problem(page)
            if prob:
                return prob, steps, notes + [f"Stopped: page shows a {'bot check' if prob == 'blocked' else 'sign-in'}"]
            if not readers.robots_allows(page.url):
                return "robots", steps, notes + [f"Stopped: robots.txt disallows {page.url}"]
            found, method = readers.extract(page, payloads, site["name"])
            if found:
                return "fixed", steps, notes + [f"Job list reached ({len(found)} jobs via {method}) at {page.url}"]
            els = readers.page_elements(page)
            choice = _ask(page, els, notes, aiS, context)
            if not isinstance(choice, dict) or "action" not in choice:
                return "error", steps, notes + ["The local AI gave no usable answer"]
            act = str(choice.get("action")).lower()
            reason = str(choice.get("reason", ""))[:120]
            if act in ("done", "give_up"):
                return ("gave_up" if act == "give_up" else "error"), steps, notes + [f"AI: {act} ({reason})"]
            el = None
            if act != "scroll":
                try:
                    el = next(e for e in els if e["i"] == int(choice.get("element")))
                except Exception:
                    notes.append(f"Step {n + 1}: AI picked an element that doesn't exist")
                    continue
                if act == "type" and (el["tag"] not in ("input", "textarea") or el.get("type") in ("password", "email", "tel")):
                    notes.append(f"Step {n + 1}: refused to type into {el['tag']} {el.get('type')}")
                    continue
            label = el and (el.get("text") or el.get("placeholder") or el.get("name"))
            desc = f"Step {n + 1}: {act} {label or ''} {repr(choice.get('text')) if act in ('type', 'select') else ''} - {reason}".strip()
            log("    " + desc)
            try:
                readers.do_action(page, el["i"] if el else 0, act, choice.get("text", ""))
                sig = {k: el.get(k, "") for k in ("tag", "text", "placeholder", "name")} if el else {}
                steps.append({"action": act, "element": sig, "text": str(choice.get("text", ""))[:40] if act in ("type", "select") else ""})
                notes.append(desc + f" -> now at {page.url}")
            except Exception as e:
                notes.append(desc + f" -> failed ({str(e).splitlines()[0][:80]})")
        return "gave_up", steps, notes + [f"No job list after {max_steps} steps"]
    except Exception as e:
        return "error", steps, notes + [f"Error: {str(e).splitlines()[0][:150]}"]
    finally:
        page.close()


def main():
    S = settings_mod.load()
    aiS = S["ai"]
    queue = _read(QUEUE, [])[:MAX_SITES]
    if not queue or running():
        return
    LOCK.write_text(f"{os.getpid()} {time.time()}")
    logf = open(TEXT_LOG, "w", encoding="utf-8")

    def log(msg):
        logf.write(f"{datetime.now():%H:%M:%S} {msg}\n")
        logf.flush()

    ai.reset()
    ai.set_logger(log)
    recipes, history = load_recipes(), _read(REPAIR_LOG, {})
    today, t_end = datetime.now().strftime("%Y-%m-%d"), time.time() + TIME_CAP
    try:
        if not ai.thinker_available(aiS):
            log("No AI available (Ollama isn't running); repair skipped.")
            return
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=not S.get("show_browser"), executable_path=os.environ.get("JOBFINDER_CHROME") or None)
            ctx = browser.new_context(locale="en-IN", timezone_id="Asia/Kolkata", viewport={"width": 1366, "height": 900})
            for site in queue:
                if time.time() > t_end:
                    log("Time limit reached; the rest will be tried after the next search.")
                    break
                log(f"- {site['name']}: {site['problem']}")
                outcome, steps, notes = repair_site(ctx, site, aiS, log)
                log(f"    result: {outcome}")
                if outcome == "fixed":
                    recipes[site["name"]] = {"url": site["url"], "steps": steps, "saved": today, "fails": 0}
                entry = {"date": today, "problem": site["problem"], "outcome": outcome, "notes": notes}
                history[site["name"]] = ([entry] + history.get(site["name"], []))[:5]
                save_recipes(recipes)
                _write(REPAIR_LOG, history)
                done = [q for q in _read(QUEUE, []) if q["name"] != site["name"]]
                save_queue(done)
                time.sleep(3)
            browser.close()
    finally:
        LOCK.unlink(missing_ok=True)
        logf.close()


if __name__ == "__main__":
    main()
