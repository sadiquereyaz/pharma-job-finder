"""Companies added from the page: GitHub issues titled "Track: <company>" with the careers link in the body.

Only issues opened by the repo owner or a collaborator count, so strangers can't add sources.
The careers link decides how the company is read:
  *.myworkdayjobs.com/<site>        -> Workday
  *.smartrecruiters.com/<company>   -> SmartRecruiters
  *greenhouse.io/<board>            -> Greenhouse
  jobs.lever.co/<company>           -> Lever
  anything else                     -> listed on the page as a link only

Also "Keyword: <words>" adds a role keyword, and "Exclude: <words>" hides titles containing it.
"""
import json
import os
import re
import urllib.parse
import urllib.request

TRUSTED = {"OWNER", "COLLABORATOR", "MEMBER"}


def _issues():
    repo, token = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GITHUB_TOKEN")
    if not repo:
        return []
    req = urllib.request.Request(
        f"https://api.github.com/repos/{repo}/issues?state=open&per_page=100",
        headers={"Accept": "application/vnd.github+json", **({"Authorization": f"Bearer {token}"} if token else {})},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return [i for i in json.loads(r.read()) if "pull_request" not in i and i.get("author_association") in TRUSTED]


def keyword_requests(issues):
    inc, exc = [], []
    for i in issues:
        m = re.match(r"\s*(keyword|exclude)\s*:\s*(.+)", i.get("title", ""), re.I)
        if m:
            (inc if m.group(1).lower() == "keyword" else exc).append(m.group(2).strip().lower())
    return inc, exc


def open_requests(issues):
    out = []
    for i in issues:
        m = re.match(r"\s*track\s*:\s*(.+)", i.get("title", ""), re.I)
        if not m:
            continue
        url = re.search(r"https?://\S+", i.get("body") or "")
        out.append({"name": m.group(1).strip(), "url": url.group(0).rstrip(").,") if url else "", "issue": i["html_url"]})
    return out


def detect(url):
    """Return (kind, args) for a careers URL, or (None, None)."""
    if not url:
        return None, None
    u = urllib.parse.urlsplit(url)
    host, parts = u.netloc.lower(), [p for p in u.path.split("/") if p]
    if host.endswith("myworkdayjobs.com"):
        parts = [p for p in parts if not re.fullmatch(r"[a-z]{2}-[A-Z]{2}", p)]
        if parts:
            return "workday", (host, host.split(".")[0], parts[0])
    if "smartrecruiters.com" in host and parts:
        return "smartrecruiters", (parts[0],)
    if "greenhouse.io" in host and parts:
        api = "boards-api.eu.greenhouse.io" if ".eu." in host else "boards-api.greenhouse.io"
        return "greenhouse", (parts[0], api)
    if host == "jobs.lever.co" and parts:
        return "lever", (parts[0],)
    return None, None
