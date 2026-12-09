"""Daily run: fetch every source, filter, score, merge with yesterday's list, write site/jobs.json.

Usage:  python -m finder.collect            (from the repo root)
"""
import json
import pathlib
import re
import sys
import time
import traceback
from datetime import datetime, timedelta, timezone

from finder import config, filters, sources, requests_from_issues

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "site" / "jobs.json"


def worth_detail(job):
    """Cheap title check before downloading a full job description."""
    t = job["title"]
    if not filters.location_ok(job["location"] or "india", config.LOCATION_MUST_CONTAIN):
        return False
    if filters.is_sales(t) or filters.is_too_senior_title(t):
        return False
    hits, _ = filters.categorise(t)
    return bool(hits) or bool(filters.FRESHER_RE.search(t))


def norm_key(job):
    """Same job posted on two sites -> one entry."""
    t = re.sub(r"[^a-z0-9]+", " ", job["title"].lower()).strip()
    c = re.sub(r"[^a-z0-9]+", " ", (job["company"] or "").lower()).strip()
    return f"{c}|{t}"


def main():
    now = datetime.now(timezone.utc)
    today = now.strftime("%Y-%m-%d")
    previous = {}
    if OUT.exists():
        try:
            previous = {j["id"]: j for j in json.loads(OUT.read_text())["jobs"]}
        except Exception:
            previous = {}

    tasks = []
    for name, host, tenant, site in config.WORKDAY_COMPANIES:
        tasks.append((name, "Workday", lambda h=host, t=tenant, s=site, n=name: sources.fetch_workday(n, h, t, s, prefilter=worth_detail)))
    for name, token, api in config.GREENHOUSE_COMPANIES:
        tasks.append((name, "Greenhouse", lambda n=name, t=token, a=api: sources.fetch_greenhouse(n, t, a)))
    for name, slug in config.LEVER_COMPANIES:
        tasks.append((name, "Lever", lambda n=name, s=slug: sources.fetch_lever(n, s)))
    for name, cid in config.SMARTRECRUITERS_COMPANIES:
        tasks.append((name, "SmartRecruiters", lambda n=name, c=cid: sources.fetch_smartrecruiters(n, c, prefilter=worth_detail)))

    # Companies she added from the page (GitHub issues titled "Track: <company>").
    added = []
    try:
        issues = requests_from_issues._issues()
    except Exception as e:
        print(f"[FAIL] reading requests from issues: {e}")
        issues = []
    reqs = requests_from_issues.open_requests(issues)
    inc, exc = requests_from_issues.keyword_requests(issues)
    filters.set_custom_keywords(inc, exc)
    print(f"Custom keywords: include={inc} exclude={exc}")
    known = {t[0].lower() for t in tasks}
    for r in reqs:
        kind, args = requests_from_issues.detect(r["url"])
        added.append({"name": r["name"], "url": r["url"], "kind": kind})
        if r["name"].lower() in known or not kind:
            continue
        n = r["name"]
        fn = {
            "workday": lambda n=n, a=args: sources.fetch_workday(n, *a, prefilter=worth_detail),
            "smartrecruiters": lambda n=n, a=args: sources.fetch_smartrecruiters(n, *a, prefilter=worth_detail),
            "greenhouse": lambda n=n, a=args: sources.fetch_greenhouse(n, *a),
            "lever": lambda n=n, a=args: sources.fetch_lever(n, *a),
        }[kind]
        tasks.append((n, f"Added by you ({kind})", fn))

    tasks.append(("Adzuna (job board API)", "API", lambda: sources.fetch_adzuna(config.SEARCH_KEYWORDS)))
    tasks.append(("Jooble (job board API)", "API", lambda: sources.fetch_jooble(config.SEARCH_KEYWORDS)))

    kept, status, failed_sources = {}, [], set()
    blocked_in_a_row = 0
    for name, kind, fn in tasks:
        if kind == "Workday" and blocked_in_a_row >= 3:
            # Workday's firewall is refusing this server today; don't keep knocking.
            status.append({"source": name, "kind": kind, "ok": False, "error": "skipped today: Workday is blocking GitHub's servers"})
            failed_sources.add(name)
            print(f"[skip] {name:28s} Workday blocking today")
            continue
        t0 = time.time()
        time.sleep(2)  # space out sites so no one gets a burst
        try:
            raw = fn()
            if kind == "Workday":
                blocked_in_a_row = 0
            n_keep = 0
            reasons = {}
            for job in raw:
                ok, why = filters.evaluate(job, config.LOCATION_MUST_CONTAIN)
                reasons[why] = reasons.get(why, 0) + 1
                if ok:
                    parts = [x.strip() for x in job["location"].split(",") if x.strip()]
                    job["location"] = ", ".join(x for i, x in enumerate(parts) if i == 0 or x.lower() != parts[i - 1].lower())
                    job["description"] = job["description"][:400]
                    kept[job["id"]] = job
                    n_keep += 1
            status.append({"source": name, "kind": kind, "ok": True, "fetched": len(raw), "kept": n_keep})
            print(f"[ok]   {name:28s} fetched {len(raw):4d} kept {n_keep:3d}  {reasons}  ({time.time()-t0:.0f}s)")
        except Exception as e:
            msg = str(e)
            skipped = msg.startswith("skipped")
            if kind == "Workday" and "429" in msg and "cloudflare" in msg:
                msg = "blocked by the site's firewall (it refuses requests from GitHub's servers)"
                blocked_in_a_row += 1
            status.append({"source": name, "kind": kind, "ok": False, "skipped": skipped, "error": msg[:200]})
            failed_sources.add(name)
            print(f"[{'skip' if skipped else 'FAIL'}] {name:28s} {msg[:200]}")

    # Keep yesterday's jobs from sources that failed today, so a hiccup doesn't empty the page.
    cutoff = (now - timedelta(days=config.MAX_AGE_DAYS)).strftime("%Y-%m-%d")
    for jid, old in previous.items():
        if jid not in kept and old.get("company") in failed_sources and old.get("last_seen", "") >= cutoff:
            if filters.evaluate(old, config.LOCATION_MUST_CONTAIN)[0]:  # re-check with today's filters
                kept[jid] = old

    # Carry first_seen forward, stamp last_seen, dedupe across sources.
    by_key = {}
    for jid, job in kept.items():
        old = previous.get(jid, {})
        job["first_seen"] = old.get("first_seen", today)
        job.setdefault("last_seen", today)
        if job.get("company") not in failed_sources:
            job["last_seen"] = today
        k = norm_key(job)
        if k not in by_key or job["source"] == "Company site":
            by_key[k] = job

    jobs = sorted(by_key.values(), key=lambda j: (-j["score"], j["first_seen"]), reverse=False)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"updated": now.isoformat(timespec="minutes"), "sources": status, "added": added, "keywords": {"include": inc, "exclude": exc}, "jobs": jobs}, indent=1, ensure_ascii=False))
    print(f"\nWrote {len(jobs)} jobs to {OUT}")
    if all(not s["ok"] for s in status if not s.get("skipped")):
        print("::warning::Every source failed today; kept yesterday's jobs")


if __name__ == "__main__":
    main()
