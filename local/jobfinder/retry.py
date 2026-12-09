"""Retry one failed careers site now, with the local AI (Ollama) guiding each step.

    python -m jobfinder.retry "Company name"      (started by the Retry button on the page)

1. Read the site the normal way again (sites are sometimes just slow or busy).
2. If the page opens but shows no job list, the local AI looks at the page and picks one step at a time
   (click "Search jobs", type "India" in a location box, ...), with more steps than the nightly repair.
   A path that reaches the job list is saved and used on every later search.
3. Jobs found are added to the page right away.
4. If it still fails, the local AI writes a short plain-language summary of why.

Same rules as the repair pass: no CAPTCHAs, no signing in, no personal details, robots.txt respected.
"""
import json
import os
import sys
import time
from datetime import datetime

from jobfinder import ai, filters, readers, repair, settings as settings_mod
from jobfinder.collect import make_wanted, norm_key

STATUS = settings_mod.DATA / "retry_status.json"
RETRY_STEPS = 12


def read_status():
    return repair._read(STATUS, {})


def set_status(name, **kw):
    st = read_status()
    st[name] = {**st.get(name, {}), **kw, "at": datetime.now().isoformat(timespec="seconds")}
    repair._write(STATUS, st)


def busy(name):
    s = read_status().get(name)
    if not s or s.get("state") != "working":
        return False
    try:  # a retry that crashed long ago doesn't count
        return time.time() - datetime.fromisoformat(s["at"]).timestamp() < 20 * 60
    except Exception:
        return False


def explain(name, url, problem, notes, aiS):
    """Short plain-language reason it failed, written by the local AI (or a plain fallback)."""
    prompt = (
        "A tool tried to read the job openings on a company careers website and failed.\n"
        f"Company: {name}\nCareers page: {url}\nProblem type: {problem}\n"
        "What it tried:\n" + "\n".join(f"- {n}" for n in notes[-14:]) + "\n\n"
        "Explain to a job seeker (not technical) in 2 or 3 short sentences why it failed, "
        "and what she can do instead (for example open the careers page herself, or paste a more specific link). "
        'Reply with JSON only: {"summary": "<text>"}'
    )
    res = ai.ask_json(prompt, aiS, local_only=True) if ai.ollama_available(aiS) else None
    if isinstance(res, dict) and str(res.get("summary", "")).strip():
        return str(res["summary"]).strip()[:600]
    plain = {
        "robots": "The site asks automated tools not to visit this page, so Job Finder doesn't read it. Open the careers page yourself.",
        "blocked": "The site showed a bot check (CAPTCHA), which Job Finder never tries to get past. Open the careers page yourself.",
        "login": "The site wants you to sign in before it shows jobs. Open it yourself and sign in there.",
        "down": "The site didn't load. It may be down or very slow; try again later.",
    }
    return plain.get(problem, "Job Finder couldn't find a job list on this page. Open the careers page yourself, or paste a link "
                              "to its job search results (filtered to India) using Edit.")


def merge_jobs(name, kind, raw, S, today):
    """Add this site's jobs to the page and mark the site OK."""
    must = [] if kind == "Website" else S.get("location_must_contain", [])
    kw = S["keywords"]
    filters.set_custom_keywords(kw.get("include", []), kw.get("exclude", []))
    data = repair._read(settings_mod.JOBS, {"jobs": [], "sources": []})
    jobs = data.get("jobs", [])
    old = {j["id"]: j for j in jobs}
    keys = {norm_key(j) for j in jobs if j.get("company") != name}
    jobs = [j for j in jobs if j.get("company") != name]
    kept, new = 0, 0
    for job in raw:
        ok, _ = filters.evaluate(job, must)
        if not ok or norm_key(job) in keys:
            continue
        prev = old.get(job["id"], {})
        job["first_seen"] = prev.get("first_seen", today)
        job["last_seen"] = today
        job["description"] = (job.get("description") or "")[:400]
        for k in ("ai_fit", "ai_reason"):
            if k in prev:
                job[k] = prev[k]
        new += job["id"] not in old
        jobs.append(job)
        kept += 1
    data["jobs"] = sorted(jobs, key=lambda j: -j.get("score", 0))
    src = [s for s in data.get("sources", []) if s.get("source") != name]
    src.append({"source": name, "kind": kind, "ok": True, "fetched": len(raw), "kept": kept, "retried": today})
    data["sources"] = src
    repair._write(settings_mod.JOBS, data)
    return kept, new


def mark_failed(name, kind, url, problem, msg):
    data = repair._read(settings_mod.JOBS, {"jobs": [], "sources": []})
    src = [s for s in data.get("sources", []) if s.get("source") != name]
    src.append({"source": name, "kind": kind, "ok": False, "url": url, "problem": problem, "error": msg[:200]})
    data["sources"] = src
    repair._write(settings_mod.JOBS, data)


def retry(name):
    S = settings_mod.load()
    aiS = S["ai"]
    site = next((c for c in S["companies"] if c["name"] == name), None)
    if not site or not site.get("url"):
        set_status(name, state="failed", step="", summary="This company has no careers link. Add one with Edit.")
        return
    url = site["url"].strip()
    kind = readers.detect(url)
    today = datetime.now().strftime("%Y-%m-%d")
    notes = []

    def log(msg):
        msg = str(msg).strip()
        if msg:
            notes.append(msg[:200])
            set_status(name, state="working", step=msg[:120])

    ai.reset()
    ai.set_logger(lambda m: None)
    set_status(name, state="working", step="Opening the careers page…", summary="", pid=os.getpid())
    problem, msg, raw = "no_jobs", "", None
    recipes = repair.load_recipes()
    if not readers.robots_allows(url):
        problem, msg = "robots", "robots.txt asks tools not to visit this page"
        notes.append("Stopped: " + msg)
    else:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=not S.get("show_browser"), executable_path=os.environ.get("JOBFINDER_CHROME") or None)
            ctx = browser.new_context(locale="en-IN", timezone_id="Asia/Kolkata", viewport={"width": 1366, "height": 900})
            wanted = make_wanted([] if kind == "Website" else S.get("location_must_contain", []))
            # 1. The normal way (with the saved path, if any).
            try:
                fn = readers.READERS[kind]
                rec = recipes.get(name) if kind == "Website" else None
                raw = fn(ctx, name, url, wanted, log, aiS, rec) if kind == "Website" else fn(ctx, name, url, wanted, log)
                notes.append(f"Normal read worked: {len(raw)} jobs")
            except Exception as e:
                from jobfinder.collect import classify
                problem, msg = classify(e), str(e).splitlines()[0][:200]
                notes.append(f"Normal read failed ({problem}): {msg}")
                if problem == "recipe_broke":
                    recipes.pop(name, None)
                    problem = "no_jobs"
            # 2. Page opens but no job list: the local AI guides, step by step.
            if raw is None and kind == "Website" and problem == "no_jobs":
                if not ai.ollama_available(aiS):
                    notes.append("The local AI (Ollama) isn't running, so it couldn't guide a second try.")
                else:
                    set_status(name, state="working", step="The local AI is looking at the page…")
                    ctxt = ("Earlier attempts on this site:\n" + "\n".join(f"- {n}" for n in notes[-6:]))
                    for prev in (repair._read(repair.REPAIR_LOG, {}).get(name) or [])[:1]:
                        ctxt += "\nLast repair try:\n" + "\n".join(f"- {n}" for n in prev.get("notes", [])[-6:])
                    step_log = lambda m: set_status(name, state="working", step=str(m).strip()[:120])
                    outcome, steps, rnotes = repair.repair_site(ctx, {"name": name, "url": url}, aiS, step_log, RETRY_STEPS, ctxt)
                    notes.extend(rnotes)
                    history = repair._read(repair.REPAIR_LOG, {})
                    history[name] = ([{"date": today, "problem": "retry", "outcome": outcome, "notes": rnotes}]
                                     + history.get(name, []))[:5]
                    repair._write(repair.REPAIR_LOG, history)
                    if outcome == "fixed":
                        recipes[name] = {"url": url, "steps": steps, "saved": today, "fails": 0}
                        set_status(name, state="working", step="Found the job list. Reading the jobs…")
                        try:
                            raw = readers.read_website(ctx, name, url, wanted, log, aiS, recipes[name])
                        except Exception as e:
                            notes.append(f"Following the saved path failed: {str(e).splitlines()[0][:150]}")
                            recipes.pop(name, None)
                    elif outcome in ("blocked", "login", "robots"):
                        problem = outcome
            browser.close()
    repair.save_recipes(recipes)
    repair.save_queue([q for q in repair._read(repair.QUEUE, []) if q.get("name") != name])

    if raw is not None:
        kept, new = merge_jobs(name, kind, raw, S, today)
        set_status(name, state="fixed", step="", summary="", notes=notes[-14:],
                   result=f"Worked: {len(raw)} jobs on the site, {kept} match, {new} new.")
        return
    set_status(name, state="working", step="Writing a short summary of what went wrong…")
    summary = explain(name, url, problem, notes, aiS)
    mark_failed(name, kind, url, problem, msg or "No job list found")
    set_status(name, state="failed", step="", summary=summary, notes=notes[-14:], result="")


def main():
    for s in (sys.stdout, sys.stderr):
        if s is not None and hasattr(s, "reconfigure"):
            s.reconfigure(errors="replace")
    name = " ".join(a for a in sys.argv[1:] if not a.startswith("--"))
    if not name:
        print('Usage: python -m jobfinder.retry "Company name"')
        return
    try:
        retry(name)
    except Exception as e:
        set_status(name, state="failed", step="", summary=f"The retry stopped with an error: {str(e).splitlines()[0][:200]}")


if __name__ == "__main__":
    main()
