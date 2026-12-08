"""Fetchers. Each returns a list of job dicts:
{id, title, company, location, url, posted, description, source}
Only public, official endpoints are used (the same JSON the companies' own career pages load,
and documented job-board APIs). No logins, no scraping of Naukri/LinkedIn.
"""
import html
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

UA = "pharma-job-finder/1.0 (personal job alert; runs once a day)"
TIMEOUT = 30


def _request(url, data=None, headers=None, method=None, raw=False):
    hdrs = {"User-Agent": UA, "Accept": "*/*" if raw else "application/json"}
    if data is not None:
        hdrs["Content-Type"] = "application/json"
        data = json.dumps(data).encode()
    hdrs.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                body = r.read().decode("utf-8", "replace")
                return body if raw else json.loads(body)
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 2:  # rate limited: wait as asked, then retry
                time.sleep(min(int(e.headers.get("Retry-After") or 0) or 10 * (attempt + 1), 60))
                continue
            body = e.read()[:200].decode("utf-8", "replace").replace("\n", " ")
            raise RuntimeError(f"HTTP {e.code} from {urllib.parse.urlsplit(url).netloc} "
                               f"(server={e.headers.get('Server')}, retry-after={e.headers.get('Retry-After')}): {body}") from None


def strip_html(s):
    s = re.sub(r"<(br|/p|/li|/div)[^>]*>", "\n", s or "", flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"[ \t]+", " ", html.unescape(s)).strip()


# --------------------------------------------------------------------------- Workday
def _find_india_facet(facets):
    """Workday returns nested facets; find the one whose value is the country India."""
    for f in facets or []:
        param = f.get("facetParameter")
        for v in f.get("values", []) or []:
            if v.get("descriptor", "").strip().lower() == "india" and param and "id" in v:
                if "country" in param.lower() or "location" in param.lower():
                    return param, v["id"]
            if v.get("values"):  # nested group
                hit = _find_india_facet([{"facetParameter": v.get("facetParameter", param), "values": v["values"]}])
                if hit:
                    return hit
    return None


def fetch_workday(name, host, tenant, site, prefilter=None, max_pages=40):
    base = f"https://{host}/wday/cxs/{tenant}/{site}"
    first = _request(base + "/jobs", {"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": ""})
    facet = _find_india_facet(first.get("facets"))
    if facet:
        applied, search = {facet[0]: [facet[1]]}, ""
    else:
        applied, search = {}, "India"

    postings, offset, total = [], 0, 0
    while offset // 20 < max_pages:
        page = _request(base + "/jobs", {"appliedFacets": applied, "limit": 20, "offset": offset, "searchText": search})
        items = page.get("jobPostings", []) or []
        postings.extend(items)
        total = page.get("total") or total  # Workday only sends the total on the first page
        offset += 20
        if not items or offset >= total:
            break
        time.sleep(0.5)

    jobs, details = [], 0
    for p in postings:
        path = p.get("externalPath", "")
        job = {
            "id": f"wd:{tenant}:{path}",
            "title": p.get("title", ""),
            "company": name,
            "location": (p.get("locationsText", "") + (", India" if facet else "")).strip(", "),
            "url": f"https://{host}/en-US/{site}{path}",
            "posted": p.get("postedOn", ""),
            "description": "",
            "source": "Company site",
        }
        if (prefilter and not prefilter(job)) or details >= 150:
            jobs.append(job)  # rejected cheaply on title; caller drops it
            continue
        try:  # pull the description only for jobs that survive the title check
            details += 1
            d = _request(base + path)
            info = d.get("jobPostingInfo", {})
            job["description"] = strip_html(info.get("jobDescription", ""))[:6000]
            job["location"] = info.get("location", job["location"]) or job["location"]
            if info.get("country", {}).get("descriptor") and info["country"]["descriptor"] not in job["location"]:
                job["location"] += f", {info['country']['descriptor']}"
            job["posted"] = info.get("startDate", "") or job["posted"]
            time.sleep(0.3)
        except Exception:
            pass
        jobs.append(job)
    return jobs


# --------------------------------------------------------------------------- Greenhouse / Lever
def fetch_greenhouse(name, token, api_host="boards-api.greenhouse.io"):
    data = _request(f"https://{api_host}/v1/boards/{token}/jobs?content=true")
    return [{
        "id": f"gh:{token}:{j['id']}",
        "title": j.get("title", ""),
        "company": name,
        "location": (j.get("location") or {}).get("name", ""),
        "url": j.get("absolute_url", ""),
        "posted": (j.get("updated_at") or "")[:10],
        "description": strip_html(html.unescape(j.get("content", "")))[:6000],
        "source": "Company site",
    } for j in data.get("jobs", [])]


def fetch_lever(name, slug):
    data = _request(f"https://api.lever.co/v0/postings/{slug}?mode=json")
    return [{
        "id": f"lv:{slug}:{j['id']}",
        "title": j.get("text", ""),
        "company": name,
        "location": (j.get("categories") or {}).get("location", ""),
        "url": j.get("hostedUrl", ""),
        "posted": time.strftime("%Y-%m-%d", time.gmtime(j.get("createdAt", 0) / 1000)),
        "description": (j.get("descriptionPlain") or "")[:6000],
        "source": "Company site",
    } for j in data]


# --------------------------------------------------------------------------- SmartRecruiters
def fetch_smartrecruiters(name, company_id, prefilter=None):
    base = f"https://api.smartrecruiters.com/v1/companies/{company_id}/postings"
    postings, offset = [], 0
    while True:
        page = _request(f"{base}?limit=100&offset={offset}&country=in")
        items = page.get("content", []) or []
        postings.extend(items)
        offset += 100
        if not items or offset >= (page.get("totalFound") or 0) or offset >= 1000:
            break
        time.sleep(0.5)
    jobs, details = [], 0
    for p in postings:
        loc = p.get("location") or {}
        job = {
            "id": f"sr:{company_id}:{p.get('id')}",
            "title": p.get("name", ""),
            "company": name,
            "location": ", ".join(x for x in [loc.get("city"), "Remote" if loc.get("remote") else None, "India"] if x),
            "url": f"https://jobs.smartrecruiters.com/{company_id}/{p.get('id')}",
            "posted": (p.get("releasedDate") or "")[:10],
            "description": "",
            "source": "Company site",
        }
        if (prefilter and not prefilter(job)) or details >= 150:
            jobs.append(job)
            continue
        try:
            details += 1
            d = _request(f"{base}/{p.get('id')}")
            sec = (d.get("jobAd") or {}).get("sections") or {}
            job["description"] = strip_html(" ".join((sec.get(k) or {}).get("text", "") for k in ("jobDescription", "qualifications")))[:6000]
            time.sleep(0.3)
        except Exception:
            pass
        jobs.append(job)
    return jobs


# --------------------------------------------------------------------------- SAP SuccessFactors career sites (RSS)
def fetch_successfactors(name, host):
    """Career sites at https://<host>/job/<City-Title>/<id>/ publish an RSS feed of every opening."""
    xml = _request(f"https://{host}/services/rss/job/?locale=en_US&keywords=()", raw=True)
    root = ET.fromstring(xml.encode("utf-8"))
    jobs = []
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        m = re.match(r"^(.*?)\s*\(([^()]*)\)\s*$", title)  # "Executive QA (Baroda, GJ, IN, 390012)"
        title, loc = (m.group(1), m.group(2)) if m else (title, "")
        loc = re.sub(r",\s*IN\b", ", India", loc)
        loc = re.sub(r",\s*\d{6}$", "", loc)
        link = (it.findtext("link") or "").strip()
        jobs.append({
            "id": f"sf:{host}:{link.rstrip('/').rsplit('/', 1)[-1]}",
            "title": title,
            "company": name,
            "location": loc or "India",
            "url": link,
            "posted": (it.findtext("pubDate") or "")[5:16],
            "description": strip_html(it.findtext("description") or "")[:6000],
            "source": "Company site",
        })
    return jobs


# --------------------------------------------------------------------------- Job-board APIs (optional keys)
def fetch_adzuna(keywords):
    app_id, app_key = os.environ.get("ADZUNA_APP_ID"), os.environ.get("ADZUNA_APP_KEY")
    if not (app_id and app_key):
        raise RuntimeError("skipped: add ADZUNA_APP_ID and ADZUNA_APP_KEY secrets to enable")
    jobs = []
    for kw in keywords:
        q = urllib.parse.urlencode({
            "app_id": app_id, "app_key": app_key, "what": kw, "results_per_page": 50,
            "max_days_old": 14, "content-type": "application/json",
        })
        data = _request(f"https://api.adzuna.com/v1/api/jobs/in/search/1?{q}")
        for j in data.get("results", []):
            jobs.append({
                "id": f"az:{j.get('id')}",
                "title": strip_html(j.get("title", "")),
                "company": (j.get("company") or {}).get("display_name", ""),
                "location": (j.get("location") or {}).get("display_name", "") + ", India",
                "url": j.get("redirect_url", ""),
                "posted": (j.get("created") or "")[:10],
                "description": strip_html(j.get("description", "")),
                "source": "Adzuna",
            })
        time.sleep(1)
    return jobs


def fetch_jooble(keywords):
    key = os.environ.get("JOOBLE_KEY")
    if not key:
        raise RuntimeError("skipped: add JOOBLE_KEY secret to enable")
    jobs = []
    for kw in keywords:
        data = _request(f"https://jooble.org/api/{key}", {"keywords": kw, "location": "India"})
        for j in data.get("jobs", []):
            jobs.append({
                "id": f"jb:{j.get('id')}",
                "title": strip_html(j.get("title", "")),
                "company": j.get("company", ""),
                "location": (j.get("location") or "") + ", India",
                "url": j.get("link", ""),
                "posted": (j.get("updated") or "")[:10],
                "description": strip_html(j.get("snippet", "")),
                "source": "Jooble",
            })
        time.sleep(1)
    return jobs
