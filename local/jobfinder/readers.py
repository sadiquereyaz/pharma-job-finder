"""Readers: one per kind of careers site. Each returns a list of jobs in one shared format:
{id, title, company, location, url, posted, description, source}

The browser is a normal Chrome (Playwright's Chromium) running on her laptop. It does not pretend to be
anything else, it reads robots.txt first, and it goes slowly, one site at a time.
"""
import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from jobfinder import ai as ai_mod

UA_API = "pharma-job-finder/2.0 (personal job alert, runs once a day)"


# --------------------------------------------------------------------------- helpers
def strip_html(s):
    s = re.sub(r"<(br|/p|/li|/div|/h\d)[^>]*>", "\n", s or "", flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"[ \t]+", " ", html.unescape(s)).strip()


def http_json(url, data=None, headers=None, timeout=30):
    hdrs = {"User-Agent": UA_API, "Accept": "application/json"}
    if data is not None:
        hdrs["Content-Type"] = "application/json"
        data = json.dumps(data).encode()
    hdrs.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=hdrs)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


_robots_cache = {}


def robots_allows(url):
    """True unless the site's robots.txt disallows this path for all bots."""
    u = urllib.parse.urlsplit(url)
    base = f"{u.scheme}://{u.netloc}"
    if base not in _robots_cache:
        rules = []
        try:
            req = urllib.request.Request(base + "/robots.txt", headers={"User-Agent": UA_API})
            with urllib.request.urlopen(req, timeout=15) as r:
                text = r.read().decode("utf-8", "replace")
            applies = False
            for line in text.splitlines():
                line = line.split("#", 1)[0].strip()
                if not line or ":" not in line:
                    continue
                k, v = [x.strip() for x in line.split(":", 1)]
                k = k.lower()
                if k == "user-agent":
                    applies = v == "*"
                elif applies and k in ("disallow", "allow") and v:
                    rules.append((k, v))
        except Exception:
            rules = []  # no robots.txt, or unreachable: nothing is disallowed
        _robots_cache[base] = rules
    path = u.path or "/"
    if u.query:
        path += "?" + u.query
    best = None  # longest matching rule wins (standard behaviour)
    for kind, pat in _robots_cache[base]:
        rx = "^" + re.escape(pat).replace(r"\*", ".*").replace(r"\$", "$")
        if re.match(rx, path) and (best is None or len(pat) > len(best[1])):
            best = (kind, pat)
    return best is None or best[0] == "allow"


def detect(url):
    host = urllib.parse.urlsplit(url).netloc.lower()
    if host.endswith("myworkdayjobs.com"):
        return "Workday"
    if "smartrecruiters.com" in host:
        return "SmartRecruiters"
    if "greenhouse.io" in host:
        return "Greenhouse"
    if host == "jobs.lever.co":
        return "Lever"
    return "Website"


# --------------------------------------------------------------------------- Workday
def _india_facet(facets):
    for f in facets or []:
        param = f.get("facetParameter")
        for v in f.get("values", []) or []:
            if v.get("descriptor", "").strip().lower() == "india" and param and "id" in v:
                return param, v["id"]
            if v.get("values"):
                hit = _india_facet([{"facetParameter": v.get("facetParameter", param), "values": v["values"]}])
                if hit:
                    return hit
    return None


def read_workday(ctx, company, url, wanted, log):
    """Open the careers page like a visitor, then use the same job-search calls that page makes."""
    u = urllib.parse.urlsplit(url)
    host = u.netloc
    tenant = host.split(".")[0]
    site = [p for p in u.path.split("/") if p and not re.fullmatch(r"[a-z]{2}-[A-Z]{2}", p)][0]
    base = f"https://{host}/wday/cxs/{tenant}/{site}"
    page = ctx.new_page()
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(3000)

        def call(body):
            r = page.request.post(base + "/jobs", data=body, headers={"Content-Type": "application/json", "Accept": "application/json"})
            if not r.ok:
                raise RuntimeError(f"HTTP {r.status} from {host}" + (" (site is blocking automated visits)" if r.status in (403, 429) else ""))
            return r.json()

        first = call({"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": ""})
        facet = _india_facet(first.get("facets"))
        applied, search = ({facet[0]: [facet[1]]}, "") if facet else ({}, "India")
        postings, offset, total = [], 0, 0
        while offset < 200:  # newest ~200 India jobs is plenty for a daily check
            pg = call({"appliedFacets": applied, "limit": 20, "offset": offset, "searchText": search})
            items = pg.get("jobPostings") or []
            postings += items
            total = pg.get("total") or total
            offset += 20
            if not items or offset >= total:
                break
            time.sleep(1.5)

        jobs, details = [], 0
        for p in postings:
            path = p.get("externalPath", "")
            job = {"id": f"wd:{tenant}:{path}", "title": p.get("title", ""), "company": company,
                   "location": (p.get("locationsText", "") + (", India" if facet else "")).strip(", "),
                   "url": f"https://{host}/en-US/{site}{path}", "posted": p.get("postedOn", ""),
                   "description": "", "source": "Company site (Workday)"}
            if wanted(job) and details < 40:
                details += 1
                try:
                    r = page.request.get(base + path, headers={"Accept": "application/json"})
                    if r.ok:
                        info = r.json().get("jobPostingInfo", {})
                        job["description"] = strip_html(info.get("jobDescription", ""))[:6000]
                        job["posted"] = info.get("startDate") or job["posted"]
                    time.sleep(1.0)
                except Exception:
                    pass
            jobs.append(job)
        return jobs
    finally:
        page.close()


# --------------------------------------------------------------------------- official job APIs
def read_smartrecruiters(ctx, company, url, wanted, log):
    cid = [p for p in urllib.parse.urlsplit(url).path.split("/") if p][0]
    base = f"https://api.smartrecruiters.com/v1/companies/{cid}/postings"
    postings, offset = [], 0
    while offset < 1000:
        pg = http_json(f"{base}?limit=100&offset={offset}&country=in")
        postings += pg.get("content") or []
        offset += 100
        if offset >= (pg.get("totalFound") or 0):
            break
    jobs, details = [], 0
    for p in postings:
        loc = p.get("location") or {}
        job = {"id": f"sr:{cid}:{p.get('id')}", "title": p.get("name", ""), "company": company,
               "location": ", ".join(x for x in [loc.get("city"), "Remote" if loc.get("remote") else None, "India"] if x),
               "url": f"https://jobs.smartrecruiters.com/{cid}/{p.get('id')}", "posted": (p.get("releasedDate") or "")[:10],
               "description": "", "source": "Company site (SmartRecruiters)"}
        if wanted(job) and details < 60:
            details += 1
            try:
                d = http_json(f"{base}/{p.get('id')}")
                sec = (d.get("jobAd") or {}).get("sections") or {}
                job["description"] = strip_html(" ".join((sec.get(k) or {}).get("text", "") for k in ("jobDescription", "qualifications")))[:6000]
                time.sleep(0.5)
            except Exception:
                pass
        jobs.append(job)
    return jobs


def read_greenhouse(ctx, company, url, wanted, log):
    u = urllib.parse.urlsplit(url)
    token = [p for p in u.path.split("/") if p][0]
    api = "boards-api.eu.greenhouse.io" if ".eu." in u.netloc else "boards-api.greenhouse.io"
    data = http_json(f"https://{api}/v1/boards/{token}/jobs?content=true")
    return [{"id": f"gh:{token}:{j['id']}", "title": j.get("title", ""), "company": company,
             "location": (j.get("location") or {}).get("name", ""), "url": j.get("absolute_url", ""),
             "posted": (j.get("updated_at") or "")[:10], "description": strip_html(html.unescape(j.get("content", "")))[:6000],
             "source": "Company site (Greenhouse)"} for j in data.get("jobs", [])]


def read_lever(ctx, company, url, wanted, log):
    slug = [p for p in urllib.parse.urlsplit(url).path.split("/") if p][0]
    data = http_json(f"https://api.lever.co/v0/postings/{slug}?mode=json")
    return [{"id": f"lv:{slug}:{j['id']}", "title": j.get("text", ""), "company": company,
             "location": (j.get("categories") or {}).get("location", ""), "url": j.get("hostedUrl", ""),
             "posted": time.strftime("%Y-%m-%d", time.gmtime(j.get("createdAt", 0) / 1000)),
             "description": (j.get("descriptionPlain") or "")[:6000], "source": "Company site (Lever)"} for j in data]


# --------------------------------------------------------------------------- any other careers website
TITLE_KEYS = ("title", "jobtitle", "job_title", "postingtitle", "requisitiontitle", "positiontitle", "designation", "name", "jobname", "position")
LOC_KEYS = ("location", "locations", "city", "primarylocation", "joblocation", "locationname", "worklocation", "locationstext")
URL_KEYS = ("url", "joburl", "applyurl", "absolute_url", "hostedurl", "link", "detailsurl", "externalpath", "jobpath", "canonicalurl", "slug")
ID_KEYS = ("id", "jobid", "requisitionid", "reqid", "job_id", "jobreqid", "externalid")
DESC_KEYS = ("description", "shortdescription", "summary", "jobdescription", "externaldescription", "briefdescription")
JOB_WORDS = re.compile(r"associate|executive|officer|analyst|trainee|intern|manager|specialist|scientist|engineer|assistant|"
                       r"coordinator|writer|consultant|lead|chemist|pharmacist|technician|representative|operator|head|director|"
                       r"regulatory|quality|clinical|safety|research|marketing|sales|production|formulation", re.I)


def _flat(v):
    if isinstance(v, dict):
        for k in ("name", "descriptor", "city", "label", "value", "text", "title"):
            if isinstance(v.get(k), str):
                return v[k]
        return ", ".join(str(x) for x in v.values() if isinstance(x, (str, int)) and str(x).strip())[:120]
    if isinstance(v, list):
        return ", ".join(filter(None, (_flat(x) for x in v[:3])))
    return str(v) if v is not None else ""


def _pick(d, keys):
    low = {k.lower().replace("-", "").replace(" ", ""): v for k, v in d.items()}
    for k in keys:
        if k in low and low[k] not in (None, "", [], {}):
            return low[k]
    return None


def _job_lists(obj, depth=0):
    """Find lists of dicts in JSON that look like job postings."""
    if depth > 8:
        return
    if isinstance(obj, list) and len(obj) >= 1 and all(isinstance(x, dict) for x in obj[:5]):
        sample = obj[:10]
        with_title = [x for x in sample if isinstance(_pick(x, TITLE_KEYS), str)]
        if len(with_title) >= max(1, len(sample) * 0.6):
            titles = [_pick(x, TITLE_KEYS) for x in with_title]
            if sum(bool(JOB_WORDS.search(t)) for t in titles) >= max(1, len(titles) * 0.3):
                yield obj
        for x in obj[:50]:
            yield from _job_lists(x, depth + 1)
    elif isinstance(obj, dict):
        for v in obj.values():
            if isinstance(v, (dict, list)):
                yield from _job_lists(v, depth + 1)


def _jobs_from_json(payloads, company, page_url):
    jobs = []
    for data in payloads:
        for lst in _job_lists(data):
            for d in lst:
                title = _pick(d, TITLE_KEYS)
                if not isinstance(title, str) or not (3 < len(title) < 150):
                    continue
                link = _pick(d, URL_KEYS)
                link = link if isinstance(link, str) else ""
                if link and not link.startswith("http"):
                    link = urllib.parse.urljoin(page_url, link)
                jid = _pick(d, ID_KEYS)
                jobs.append({"title": strip_html(title), "location": strip_html(_flat(_pick(d, LOC_KEYS)))[:120],
                             "url": link or page_url, "posted": str(_pick(d, ("posteddate", "postedon", "dateposted", "createddate", "publishdate", "startdate")) or "")[:10],
                             "description": strip_html(_flat(_pick(d, DESC_KEYS)) or "")[:6000],
                             "_id": str(jid or link or title)})
    return jobs


LINK_RX = re.compile(r"/(job|jobs|career|careers|position|opening|vacanc|requisition|apply)[^?#]*?(\d{3,}|[a-z0-9-]{12,})|jid[-=]\d+|jobid=|job-invite|/jd/", re.I)
NAV_TEXT = re.compile(r"^(search|view|see|all|browse|apply|login|sign|home|careers?|jobs?|join|life at|why|about|faq|"
                      r"read more|learn more|back|next|previous|more|students?|graduates?|benefits|culture|our)\b", re.I)


def _jobs_from_links(links, page_url):
    seen, jobs = set(), []
    for text, href in links:
        t = re.sub(r"\s+", " ", text or "").strip()
        if not (6 <= len(t) <= 140) or NAV_TEXT.match(t) or not LINK_RX.search(href or ""):
            continue
        if href in seen:
            continue
        seen.add(href)
        # Link text often carries the city too ("Executive QA  Baroda, IN") - keep it whole, filters look at title words.
        jobs.append({"title": t, "location": "", "url": href, "posted": "", "description": "", "_id": href})
    return jobs


# --- page helpers shared with the repair pass -------------------------------------------
ELEMENTS_JS = r"""() => {
  document.querySelectorAll('[data-jf]').forEach(e => e.removeAttribute('data-jf'));
  const out = []; let i = 0;
  const els = document.querySelectorAll('a[href],button,input,select,textarea,[role=button],[role=link],[role=tab],[role=option],[onclick]');
  for (const e of els) {
    const r = e.getBoundingClientRect(), st = getComputedStyle(e);
    if (r.width < 2 || r.height < 2 || st.visibility === 'hidden' || st.display === 'none') continue;
    const type = (e.type || '').toLowerCase(), tag = e.tagName.toLowerCase();
    if (tag === 'input' && ['hidden','password','email','tel','file','checkbox','radio'].includes(type)) continue;
    const text = (e.innerText || e.value || e.getAttribute('aria-label') || e.title || '').trim().replace(/\s+/g, ' ').slice(0, 80);
    if (!text && !e.placeholder && !['input','select','textarea'].includes(tag)) continue;
    i++; e.setAttribute('data-jf', i);
    out.push({i, tag, type, text, placeholder: e.placeholder || '', name: e.name || e.id || '',
              options: tag === 'select' ? [...e.options].slice(0, 20).map(o => o.text.trim()) : undefined});
    if (i >= 120) break;
  }
  return out;
}"""

BLOCK_RX = re.compile(r"captcha|verify (that )?you are (a )?human|are you a robot|access denied|unusual traffic|"
                      r"checking your browser|attention required|request blocked|bot detection", re.I)


def page_elements(page):
    return page.evaluate(ELEMENTS_JS)


def page_problem(page):
    """'blocked' (bot check), 'login' (sign-in wall) or None."""
    try:
        text = page.inner_text("body")[:4000]
        frames = " ".join(f.url for f in page.frames)
    except Exception:
        return None
    if BLOCK_RX.search(text) or re.search(r"recaptcha|hcaptcha|challenges\.cloudflare|turnstile", frames):
        return "blocked"
    if page.locator("input[type=password]").count() and len(text) < 1500:
        return "login"
    return None


def same_element(a, b):
    if a.get("tag") != b.get("tag"):
        return False
    if a.get("text") or b.get("text"):
        return (a.get("text") or "").lower() == (b.get("text") or "").lower()
    return (a.get("placeholder"), a.get("name")) == (b.get("placeholder"), b.get("name"))


def settle(page, ms=1500):
    try:
        page.wait_for_load_state("networkidle", timeout=15000)
    except Exception:
        pass
    page.wait_for_timeout(ms)


def do_action(page, n, action, text=""):
    """Carry out one step on element number n (from page_elements)."""
    loc = page.locator(f'[data-jf="{n}"]').first
    if action == "click":
        loc.click(timeout=10000)
    elif action == "type":
        loc.fill(str(text)[:40], timeout=10000)
        loc.press("Enter")
    elif action == "select":
        loc.select_option(label=str(text), timeout=10000)
    elif action == "scroll":
        page.mouse.wheel(0, 3000)
    settle(page)


def replay(page, steps, log=print):
    """Follow a saved recipe. Returns False if a step's element can't be found any more."""
    for st in steps:
        if st["action"] == "scroll":
            page.mouse.wheel(0, 3000); settle(page, 800); continue
        els = page_elements(page)
        match = next((e for e in els if same_element(e, st["element"])), None)
        if not match:
            log(f"    saved path broke at: {st['action']} '{st['element'].get('text') or st['element'].get('placeholder')}'")
            return False
        do_action(page, match["i"], st["action"], st.get("text", ""))
    return True


def watch_json(page):
    payloads = []

    def on_response(resp):
        try:
            if "json" in resp.headers.get("content-type", "") and resp.request.resource_type in ("xhr", "fetch") and len(payloads) < 80:
                payloads.append(resp.json())
        except Exception:
            pass
    page.on("response", on_response)
    return payloads


def extract(page, payloads, company):
    """Jobs on the current page: from the data the page loaded, else from job links. Returns (jobs, method)."""
    for _ in range(3):  # let lazy lists load
        page.mouse.wheel(0, 4000)
        page.wait_for_timeout(1000)
    found = _jobs_from_json(payloads, company, page.url)
    if found:
        return found, "page data"
    links = page.eval_on_selector_all("a[href]", "els => els.map(e => [e.innerText || e.getAttribute('aria-label') || '', e.href])")
    return _jobs_from_links(links, page.url), "job links"


def finish(found, company, url, method):
    return [{"id": f"web:{urllib.parse.urlsplit(url).netloc}:{j.pop('_id')}", "company": company,
             "source": f"Company site ({method})", **j} for j in found]


class SiteProblem(RuntimeError):
    def __init__(self, kind, msg):
        super().__init__(msg)
        self.kind = kind


def read_website(ctx, company, url, wanted, log, ai_settings=None, recipe=None):
    """Open the page in the browser, follow a saved path if there is one, then read jobs:
    (1) the job data the page loads, (2) else job links, (3) else AI reads the page text."""
    page = ctx.new_page()
    payloads = watch_json(page)
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        settle(page, 1000)
        prob = page_problem(page)
        if prob == "blocked":
            raise SiteProblem("blocked", "The site showed a bot check (CAPTCHA). Open it yourself.")
        if prob == "login":
            raise SiteProblem("login", "The site asks to sign in first. Open it yourself.")
        method_prefix = ""
        if recipe:
            if replay(page, recipe["steps"], log):
                method_prefix = "saved path, "
            else:
                raise SiteProblem("recipe_broke", "The saved path to the job list no longer works; will try to fix it again.")
        found, method = extract(page, payloads, company)
        if not found and ai_settings and ai_mod.available(ai_settings):
            links = page.eval_on_selector_all("a[href]", "els => els.map(e => [e.innerText || e.getAttribute('aria-label') || '', e.href])")
            text = page.inner_text("body")[:15000]
            found = [{"title": j.get("title", ""), "location": j.get("location", ""), "url": j.get("url") or page.url,
                      "posted": "", "description": "", "_id": j.get("url") or j.get("title")}
                     for j in ai_mod.extract_jobs(text, [(t.strip()[:100], h) for t, h in links if t.strip()], page.url, ai_settings)]
            method = "AI"
        if not found:
            raise SiteProblem("no_jobs", "The page opened, but no job list was found on it.")
        log(f"    read with: {method_prefix}{method}")
        return finish(found, company, url, method_prefix + method)
    finally:
        page.close()


READERS = {"Workday": read_workday, "SmartRecruiters": read_smartrecruiters, "Greenhouse": read_greenhouse,
           "Lever": read_lever, "Website": read_website}


# --------------------------------------------------------------------------- job-board APIs (optional keys)
def read_adzuna(app_id, app_key, keywords):
    jobs = []
    for kw in keywords:
        q = urllib.parse.urlencode({"app_id": app_id, "app_key": app_key, "what": kw, "results_per_page": 50,
                                    "max_days_old": 14, "content-type": "application/json"})
        for j in http_json(f"https://api.adzuna.com/v1/api/jobs/in/search/1?{q}").get("results", []):
            jobs.append({"id": f"az:{j.get('id')}", "title": strip_html(j.get("title", "")),
                         "company": (j.get("company") or {}).get("display_name", ""),
                         "location": (j.get("location") or {}).get("display_name", "") + ", India",
                         "url": j.get("redirect_url", ""), "posted": (j.get("created") or "")[:10],
                         "description": strip_html(j.get("description", "")), "source": "Adzuna"})
        time.sleep(1)
    return jobs


def read_jooble(key, keywords):
    jobs = []
    for kw in keywords:
        for j in http_json(f"https://jooble.org/api/{key}", {"keywords": kw, "location": "India"}).get("jobs", []):
            jobs.append({"id": f"jb:{j.get('id')}", "title": strip_html(j.get("title", "")), "company": j.get("company", ""),
                         "location": (j.get("location") or "") + ", India", "url": j.get("link", ""),
                         "posted": (j.get("updated") or "")[:10], "description": strip_html(j.get("snippet", "")), "source": "Jooble"})
        time.sleep(1)
    return jobs
