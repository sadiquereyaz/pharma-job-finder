"""Her settings, saved in data/settings.json. The page edits this file; so can a text editor."""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SETTINGS = DATA / "settings.json"
JOBS = DATA / "jobs.json"
LOG = DATA / "last_run.log"

from jobfinder import packs

def defaults_for(pack="pharma"):
    p = packs.get(pack)
    return json.loads(json.dumps({**DEFAULTS, "pack": p.NAME, "max_years": p.MAX_YEARS,
                                  "keywords": {"include": list(p.KEYWORDS), "exclude": []},
                                  "companies": p.COMPANIES, "ai": {**DEFAULTS["ai"], "profile": p.PROFILE}}))


DEFAULTS = {
    "pack": "pharma",
    "max_years": 2,
    "preferred_locations": [],
    "keywords": {
        "include": [],
        "exclude": [],
    },
    "companies": [],
    "location_must_contain": ["india", "remote"],
    "max_age_days": 45,
    "ai": {
        "gemini_api_key": "",
        "gemini_model": "auto",
        "use_ollama": True,
        "ollama_model": "qwen3:4b",
        "fit_check": True,
        "fit_check_max_per_run": 25,
        "profile": "",
        "local_ai_only": True,  # fit score, repairs and summaries only with Ollama on this computer; False lets Gemini help
    },
    "adzuna_app_id": "", "adzuna_app_key": "", "jooble_key": "",
    "show_browser": False,
    "open_page_after_daily_run": True,
    "auto_update": True,
}


def _merge(base, over):
    out = dict(base)
    for k, v in (over or {}).items():
        out[k] = _merge(base[k], v) if isinstance(v, dict) and isinstance(base.get(k), dict) else v
    return out


def _fill_new_links(S):
    """Older installs: give companies that had no careers link the newly found official one."""
    known = {c["name"]: c for c in packs.get(S.get("pack", "pharma")).COMPANIES}
    changed = False
    for c in S.get("companies", []):
        d = known.get(c["name"])
        if d and not c.get("url") and d.get("url") and not c.get("_cleared"):
            c["url"] = d["url"]
            changed = True
        if d and d.get("note") and not c.get("note"):
            c["note"] = d["note"]
            changed = True
    return changed


def load():
    DATA.mkdir(exist_ok=True)
    if SETTINGS.exists():
        try:
            raw = json.loads(SETTINGS.read_text(encoding="utf-8"))
            S = _merge(defaults_for(raw.get("pack", "pharma")), raw)
            if _fill_new_links(S):
                save(S)
            return S
        except Exception:
            pass
    d = defaults_for("pharma")
    save(d)
    return d


def save(s):
    DATA.mkdir(exist_ok=True)
    tmp = SETTINGS.with_suffix(".tmp")
    tmp.write_text(json.dumps(s, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(SETTINGS)
