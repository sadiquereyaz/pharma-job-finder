"""Decide whether a job fits: right field, not sales, fresher-friendly. Then score it."""
import re

from jobfinder import packs

# Set from the active field pack (see jobfinder/packs/); pharma until use_pack() is called.
SALES_RE = OFF_FIELD_RE = SENIOR_RE = BONUS_RE = None
CATEGORY_RES, BONUS_WORDS, MAX_YEARS, PREFERRED = [], set(), 2, []
_PACK_CATS = []

# A title that says it is a trainee / graduate / entry programme.
FRESHER_RE = re.compile(
    r"fresher|trainee|graduate|intern\b|internship|apprentice|entry[- ]level|campus|\b2026\b"
    r"|associate\b(?! (director|manager|principal|vice))|junior|\bjr\.?\b|analyst\b|\bI\b$",
    re.I,
)


def use_pack(name, max_years=None, preferred_locations=()):
    """Switch the filters to a field pack (pharma, commerce, ...)."""
    global SALES_RE, OFF_FIELD_RE, SENIOR_RE, BONUS_RE, CATEGORY_RES, BONUS_WORDS, MAX_YEARS, PREFERRED, _PACK_CATS
    p = packs.get(name)
    SALES_RE, OFF_FIELD_RE, SENIOR_RE, BONUS_RE = p.SALES_RE, p.OFF_FIELD_RE, p.SENIOR_RE, p.BONUS_RE
    _PACK_CATS = [(label, w, re.compile(rx, re.I)) for label, w, rx in p.CATEGORIES]
    CATEGORY_RES = list(_PACK_CATS)
    BONUS_WORDS = set(p.BONUS_WORDS)
    MAX_YEARS = int(max_years if max_years is not None else p.MAX_YEARS)
    PREFERRED = [w.lower() for w in preferred_locations if w]


def use_settings(S):
    use_pack(S.get("pack", "pharma"), S.get("max_years"), S.get("preferred_locations", []))
    kw = S.get("keywords", {})
    set_custom_keywords(kw.get("include", []), kw.get("exclude", []))


YEARS_RE = re.compile(
    r"(\d{1,2})\s*(?:\+|plus)?\s*(?:-|–|to)?\s*(\d{1,2})?\s*\+?\s*(?:years?|yrs?)", re.I
)


CUSTOM_EXCLUDE = []


def set_custom_keywords(include, exclude):
    """Extra role keywords and title exclusions requested from the page."""
    global CATEGORY_RES, CUSTOM_EXCLUDE
    base = list(_PACK_CATS)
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


INDIA_RE = re.compile(r"india|\bIN\b|\bIND\b|bengaluru|bangalore|mumbai|pune|hyderabad|chennai|delhi|gurgaon|gurugram|noida"
                      r"|kolkata|ahmedabad|vadodara|jaipur|kochi|coimbatore|chandigarh|indore|mohali|thane|navi mumbai|remote", re.I)
FOREIGN_CODES_RE = re.compile(r"\b(AU|SG|US|USA|GB|UK|HK|CN|PH|MY|PL|MX|CA|IE|DE|FR|JP|AE|BR|CR|HU|RO|PT|LU|NL|CH|BE|ZA|NZ|LK|VN|ID)\b"
                              r"|, (NC|NY|NJ|TX|CA|FL|IL|MN|AZ|PA|MA|OH|GA|VA|DE|UT|CO|WA|OR|MO|IA|WI|SC|MD|CT|MI|TN|KY|NV|NE)\b")
FOREIGN_RE = re.compile(r"australia|singapore|united states|united kingdom|england|london|new york|hong kong|philippines|manila"
                        r"|poland|krakow|warsaw|wroclaw|mexico|ireland|dublin|germany|frankfurt|france|paris|canada|toronto|china|shanghai"
                        r"|japan|tokyo|malaysia|kuala lumpur|dubai|emirates|sri lanka|vietnam|brazil|costa rica|hungary|budapest|romania"
                        r"|portugal|lisbon|luxembourg|netherlands|amsterdam|switzerland|zurich|belgium|brussels|south africa|new zealand"
                        r"|charlotte|chicago|dallas|texas|florida|california|minneapolis|glasgow|edinburgh|sydney|melbourne", re.I)


def looks_foreign(location: str) -> bool:
    """Company sites list Indian cities without "India", so only drop places that are clearly abroad."""
    loc = location or ""
    return bool(loc.strip()) and not INDIA_RE.search(loc) and bool(FOREIGN_RE.search(loc) or FOREIGN_CODES_RE.search(loc))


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
    if not location_ok(job.get("location", ""), must_contain) or looks_foreign(job.get("location", "")):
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
        return False, "not a wanted role type"
    if not title_hits and not BONUS_RE.search(desc):
        # Only a vague description match (e.g. an IT job that says "compliance"): skip.
        return False, "weak match"

    years = min_years_required(desc)
    fresher = mentions_fresher(title + " " + desc) or bool(FRESHER_RE.search(title))
    if years is not None and years > MAX_YEARS and not mentions_fresher(desc):
        return False, f"needs {years}+ yrs"

    weights = {l: wt for l, wt, _ in CATEGORY_RES}
    score = 0
    score += sum(weights[l] for l in title_hits[:2]) * 2
    score += sum(weights[l] for l in desc_hits[:2])
    score += 6 * len(set(m.group(0).lower() for m in BONUS_RE.finditer(title + " " + desc)) & BONUS_WORDS)
    if PREFERRED and any(w in (job.get("location") or "").lower() for w in PREFERRED):
        score += 10
    if fresher:
        score += 15
    if years is not None and years <= min(1, MAX_YEARS - 1):
        score += 10
    job["score"] = min(score, 100)
    job["categories"] = (title_hits + desc_hits)[:3]
    job["experience"] = (
        "Fresher friendly" if fresher or (years is not None and years == 0)
        else f"{years}+ yrs" if years is not None
        else "Not stated"
    )
    return True, "ok"


use_pack("pharma")
