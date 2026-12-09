"""Decide whether a job fits: right field, not sales, fresher-friendly. Then score it."""
import re

# Roles she does NOT want: field sales and medical representative style jobs.
SALES_RE = re.compile(
    r"medical rep|\bm\.?r\.?\b|\bmr\b|sales|territory|\bfield\b|key account|\bkam\b|\babm\b"
    r"|area (business|sales) manager|business (executive|officer)|\bpso\b|\bpsr\b"
    r"|professional service rep|therapy (business )?manager|channel partner|retail|telecaller"
    r"|business development executive|marketing executive.*field",
    re.I,
)

# Off-field roles that pharma companies also post (HR, IT, warehouse...), and test postings.
OFF_FIELD_RE = re.compile(
    r"\bhr\b|human resource|talent|recruit|payroll|learning operations|skills and learning|warehouse|driver"
    r"|engineer|developer|software|\bit\b|cyber|devops|mechanic|electric|maintenance|facilit|security guard"
    r"|do not apply|\btest\b|accounts payable|accountant",
    re.I,
)

# Titles that are clearly above fresher level.
SENIOR_RE = re.compile(
    r"\bsenior\b|\bsr\.?\b|\blead\b|\bhead\b|director|\bvp\b|vice president|principal|chief"
    r"|\bmanager\b|\bmgr\b|leader|\bII\b|\bIII\b|\bIV\b|\b(level|lvl) ?[3-9]\b|expert|architect",
    re.I,
)
# ...unless the title says it is a trainee / graduate / entry programme.
FRESHER_RE = re.compile(
    r"fresher|trainee|graduate|intern\b|internship|apprentice|entry[- ]level|campus|\b2026\b"
    r"|associate\b(?! (director|manager|principal|vice))|junior|\bjr\.?\b|analyst\b|\bI\b$",
    re.I,
)

# Field she trained for. Each category: (label, weight, regex on title + description).
CATEGORIES = [
    ("Regulatory affairs", 10, r"regulatory|\bra\b (associate|executive|specialist)|dossier|ctd|submission|labell?ing|artwork"),
    ("Pharmacovigilance / drug safety", 9, r"pharmacovigilance|\bpv\b|drug safety|safety (associate|specialist|scientist|data)|case processing|icsr|signal"),
    ("Medical writing / affairs", 8, r"medical writ|scientific writ|medical affairs|medical information|publication"),
    ("Clinical research / data", 8, r"clinical (research|trial|data|operations|study)|\bcra\b|\bcrc\b|study (start|coordinator)|clinical data manag"),
    ("Product / brand management", 9, r"product (management|manager|executive) trainee|\bpmt\b|brand (management|manager|executive)|marketing (trainee|associate|analyst)"),
    ("Market access / HEOR / pricing", 8, r"market access|heor|health economics|pricing|reimbursement|value (access|evidence)"),
    ("Business analytics / consulting", 7, r"business analyst|analytics|consult|market research|competitive intelligence|forecast|insights|strategy"),
    ("Quality / compliance", 6, r"quality assurance|\bqa\b|quality control|\bqc\b|compliance|gmp|validation|audit|sop|documentation"),
    ("Supply chain / operations", 5, r"supply chain|procurement|sourcing|demand planning|logistics|operations (analyst|associate|trainee)"),
    ("Management trainee / MBA programme", 9, r"management trainee|\bmba\b|graduate (programme|program)|leadership (programme|program)|future leaders"),
]
CATEGORY_RES = [(label, w, re.compile(rx, re.I)) for label, w, rx in CATEGORIES]

# Extra points for words from her background.
BONUS_RE = re.compile(r"b\.? ?pharm|pharmacy|pharmaceutical|\bmba\b|regulatory|excel|healthcare|life ?science", re.I)

YEARS_RE = re.compile(
    r"(\d{1,2})\s*(?:\+|plus)?\s*(?:-|–|to)?\s*(\d{1,2})?\s*\+?\s*(?:years?|yrs?)", re.I
)


CUSTOM_EXCLUDE = []


def set_custom_keywords(include, exclude):
    """Extra role keywords and title exclusions requested from the page."""
    global CATEGORY_RES, CUSTOM_EXCLUDE
    base = [c for c in CATEGORY_RES if c[0] != "My keywords"]
    if include:
        base.insert(0, ("My keywords", 9, re.compile("|".join(re.escape(k) for k in include), re.I)))
    CATEGORY_RES = base
    CUSTOM_EXCLUDE = [k.lower() for k in exclude]


def min_years_required(text: str):
    """Smallest 'N years' figure that sits near the word experience. None if not stated."""
    if not text:
        return None
    found = []
    for m in YEARS_RE.finditer(text):
        window = text[max(0, m.start() - 80): m.end() + 80].lower()
        if "experience" in window or "exp" in window:
            n = int(m.group(1))
            if n <= 20:
                found.append(n)
    return min(found) if found else None


def mentions_fresher(text: str) -> bool:
    return bool(re.search(r"fresher|freshers|recent graduate|0\s*(?:-|–|to)\s*[12]\s*(?:years?|yrs?)|entry[- ]level|2026 (pass|batch|graduat)|no experience", text or "", re.I))


def is_sales(title: str) -> bool:
    return bool(SALES_RE.search(title or ""))


def is_too_senior_title(title: str) -> bool:
    if not SENIOR_RE.search(title or ""):
        return False
    # "Management Trainee", "Product Manager Trainee", "Graduate Analyst" etc. stay in.
    return not re.search(r"trainee|graduate|intern|fresher|apprentice|entry", title or "", re.I)


def categorise(title: str, description: str = ""):
    """Return list of matching category labels, title matches first."""
    title_hits = [l for l, _, rx in CATEGORY_RES if rx.search(title or "")]
    desc_hits = [l for l, _, rx in CATEGORY_RES if rx.search(description or "") and l not in title_hits]
    return title_hits, desc_hits


def location_ok(location: str, must_contain) -> bool:
    if not must_contain:
        return True
    loc = (location or "").lower()
    if not loc.strip():
        return True  # many Indian company sites don't show a location; keep those
    return any(w in loc for w in must_contain)


def evaluate(job: dict, must_contain=()):
    """Return (keep: bool, reason: str). Adds score/category/experience fields to job when kept."""
    title = job.get("title", "")
    desc = job.get("description", "") or ""
    if not location_ok(job.get("location", ""), must_contain):
        return False, "location"
    if is_sales(title):
        return False, "sales"
    if OFF_FIELD_RE.search(title):
        return False, "off-field"
    if any(k in title.lower() for k in CUSTOM_EXCLUDE):
        return False, "excluded keyword"
    if is_too_senior_title(title):
        return False, "senior title"

    title_hits, desc_hits = categorise(title, desc)
    if not title_hits and not desc_hits:
        return False, "not pharma-business role"
    if not title_hits and not BONUS_RE.search(desc):
        # Only a vague description match (e.g. an IT job that says "compliance"): skip.
        return False, "weak match"

    years = min_years_required(desc)
    fresher = mentions_fresher(title + " " + desc) or bool(FRESHER_RE.search(title))
    if years is not None and years > 2 and not mentions_fresher(desc):
        return False, f"needs {years}+ yrs"

    weights = {l: wt for l, wt, _ in CATEGORY_RES}
    score = 0
    score += sum(weights[l] for l in title_hits[:2]) * 2
    score += sum(weights[l] for l in desc_hits[:2])
    score += 6 * len(set(m.group(0).lower() for m in BONUS_RE.finditer(title + " " + desc)) & {"pharmaceutical", "pharmacy", "mba", "regulatory", "b.pharm", "bpharm", "b pharm"})
    if fresher:
        score += 15
    if years is not None and years <= 1:
        score += 10
    job["score"] = min(score, 100)
    job["categories"] = (title_hits + desc_hits)[:3]
    job["experience"] = (
        "Fresher friendly" if fresher or (years is not None and years == 0)
        else f"{years}+ yrs" if years is not None
        else "Not stated"
    )
    return True, "ok"
