"""Her settings, saved in data/settings.json. The page edits this file; so can a text editor."""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SETTINGS = DATA / "settings.json"
JOBS = DATA / "jobs.json"
LOG = DATA / "last_run.log"

PROFILE = (
    "Write a few lines about yourself here: degrees and years, internships, the kinds of roles you want "
    "(for example regulatory affairs, pharmacovigilance, clinical research, medical writing), and what you don't want."
)

# Careers pages. type "auto" = work it out from the link.
COMPANIES = [
    # Workday sites (big pharma / CROs)
    {"name": "Novartis", "url": "https://novartis.wd3.myworkdayjobs.com/Novartis_Careers"},
    {"name": "Pfizer", "url": "https://pfizer.wd1.myworkdayjobs.com/PfizerCareers"},
    {"name": "AstraZeneca", "url": "https://astrazeneca.wd3.myworkdayjobs.com/Careers"},
    {"name": "GSK", "url": "https://gsk.wd5.myworkdayjobs.com/GSKCareers"},
    {"name": "Sanofi", "url": "https://sanofi.wd3.myworkdayjobs.com/SanofiCareers"},
    {"name": "IQVIA", "url": "https://iqvia.wd1.myworkdayjobs.com/IQVIA"},
    {"name": "Abbott", "url": "https://abbott.wd5.myworkdayjobs.com/abbottcareers"},
    {"name": "Bristol Myers Squibb", "url": "https://bristolmyerssquibb.wd5.myworkdayjobs.com/BMS"},
    {"name": "MSD", "url": "https://msd.wd5.myworkdayjobs.com/SearchJobs"},
    {"name": "Johnson & Johnson", "url": "https://jj.wd5.myworkdayjobs.com/JJ"},
    {"name": "Amgen", "url": "https://amgen.wd1.myworkdayjobs.com/Careers"},
    {"name": "Takeda", "url": "https://takeda.wd3.myworkdayjobs.com/External"},
    {"name": "Eli Lilly", "url": "https://lilly.wd5.myworkdayjobs.com/LLY"},
    {"name": "Thermo Fisher / PPD", "url": "https://thermofisher.wd5.myworkdayjobs.com/ThermoFisherCareers"},
    {"name": "Baxter", "url": "https://baxter.wd1.myworkdayjobs.com/baxter"},
    {"name": "Medtronic", "url": "https://medtronic.wd1.myworkdayjobs.com/MedtronicCareers"},
    # Official job APIs
    {"name": "Dr. Reddy's Laboratories", "url": "https://careers.smartrecruiters.com/Drreddyslaboratorieslimited"},
    # Company career sites (read with the general reader)
    {"name": "Sun Pharmaceutical Industries", "url": "https://careers.sunpharma.com/search/?q=&locationsearch=India"},
    {"name": "Mankind Pharma", "url": "https://careers.mankindpharma.com/search/?q="},
    {"name": "Syngene International", "url": "https://careers.syngeneintl.com/search/?q="},
    {"name": "Glenmark Pharmaceuticals", "url": "https://career.glenmarkpharma.com/"},
    {"name": "Lupin", "url": "https://careers.lupin.com/"},
    {"name": "Zydus Lifesciences", "url": "https://www.zyduslife.com/career"},
    {"name": "Parexel", "url": "https://jobs.parexel.com/en/india-spotlight-location"},
    {"name": "Boehringer Ingelheim", "url": "https://jobs.boehringer-ingelheim.com/search/?q=&locationsearch=India"},
    {"name": "ICON plc", "url": "https://careers.iconplc.com/jobs?location=India"},
    {"name": "Takeda (India site)", "url": "https://jobs.takeda.com/search-jobs/India"},
    # Official careers pages found by web search (Dec 2026). Companies with an empty link: no official careers page could be
    # verified; they get one-click LinkedIn/Naukri searches. Paste a careers link on the page to have them checked.
    {"name": "Divi's Laboratories", "url": ""},
    {"name": 'Cipla', "url": ""},
    {"name": 'Aurobindo Pharma', "url": 'https://www.aurobindo.com/careers/life-at-aurobindo'},
    {"name": 'Torrent Pharmaceuticals', "url": ""},
    {"name": 'Alkem Laboratories', "url": ""},
    {"name": 'Biocon', "url": ""},
    {"name": 'Abbott India', "url": "", "note": "Already checked through Abbott above"},
    {"name": 'GSK India', "url": "", "note": "Already checked through GSK above"},
    {"name": 'Ipca Laboratories', "url": 'https://www.ipca.com/careers'},
    {"name": 'Emcure Pharmaceuticals', "url": 'https://www.emcure.com/life-at-emcure/'},
    {"name": 'Ajanta Pharma', "url": 'https://www.ajantapharma.com/ajanta/Career/work_with_us'},
    {"name": 'Piramal Pharma', "url": 'https://www.piramalpharma.com/careers'},
    {"name": 'Natco Pharma', "url": ""},
    {"name": 'Intas Pharmaceuticals', "url": 'https://www.intaspharma.com/careers/'},
    {"name": 'Laurus Labs', "url": 'https://lauruslabs.com/careers.html'},
    {"name": 'Gland Pharma', "url": ""},
    {"name": 'Wockhardt', "url": 'https://www.wockhardt.com/careers/'},
    {"name": 'Alembic Pharmaceuticals', "url": 'https://alembicpharmaceuticals.com/careers'},
    {"name": 'Granules India', "url": 'https://granulesindia.com/?p=1230'},
    {"name": 'Strides Pharma Science', "url": 'https://strides.com/careers-opportunities.html'},
    {"name": 'J.B. Chemicals & Pharmaceuticals', "url": 'https://jbpharma.com/careers/'},
    {"name": 'Hetero Labs', "url": 'https://hetero.com/life-at-hetero'},
    {"name": 'Macleods Pharmaceuticals', "url": ""},
    {"name": 'Micro Labs', "url": 'https://microlabsltd.com/careers'},
    {"name": 'Aristo Pharmaceuticals', "url": ""},
    {"name": 'USV Private Limited', "url": ""},
    {"name": 'Serum Institute of India', "url": ""},
    {"name": 'Bharat Biotech', "url": 'https://www.bharatbiotech.com/work_bharat.html'},
    {"name": 'Biological E', "url": 'https://www.biologicale.com/careers.html'},
    {"name": 'Eris Lifesciences', "url": ""},
    {"name": 'Jubilant Pharmova', "url": 'https://www.jubilantpharmova.com/careers/current-openings'},
    {"name": 'Sanofi India', "url": "", "note": "Already checked through Sanofi above"},
    {"name": 'Pfizer India', "url": "", "note": "Already checked through Pfizer above"},
    {"name": 'Suven Pharmaceuticals', "url": ""},
    {"name": 'Neuland Laboratories', "url": 'https://careers.neulandlabs.com/'},
    {"name": 'Caplin Point Laboratories', "url": ""},
    {"name": 'Indoco Remedies', "url": 'https://indoco.com/hr-careers.asp'},
    {"name": 'FDC Limited', "url": ""},
    {"name": 'Marksans Pharma', "url": ""},
    {"name": 'Blue Cross Laboratories', "url": ""},
    {"name": 'Unichem Laboratories', "url": ""},
    {"name": 'Akums Drugs & Pharmaceuticals', "url": ""},
    {"name": 'Sai Life Sciences', "url": 'https://www.sailife.com/current-openings-in-india/'},
    {"name": 'Tata 1mg', "url": ""},
    {"name": 'ZS Associates', "url": 'https://zs.com/careers/where-we-work/india'},
    {"name": 'Accenture', "url": ""},
    {"name": 'Cognizant', "url": ""},
    {"name": 'Optum', "url": 'https://www.unitedhealthgroup.com/careers/in.html'},
    {"name": 'Siemens Healthineers', "url": 'https://www.siemens-healthineers.com/en-in/careers'},
    {"name": 'Novo Nordisk', "url": ""},
    {"name": 'Syneos Health', "url": 'https://commercialcareers.syneoshealth.com/pages/india'},
]

DEFAULTS = {
    "keywords": {
        "include": ["regulatory affairs", "pharmacovigilance", "drug safety associate", "medical writer",
                    "clinical research", "product management trainee", "management trainee pharma", "market access",
                    "healthcare business analyst", "pharma market research", "quality assurance pharma"],
        "exclude": [],
    },
    "companies": COMPANIES,
    "location_must_contain": ["india", "remote"],
    "max_age_days": 45,
    "ai": {
        "gemini_api_key": "",
        "gemini_model": "auto",
        "use_ollama": True,
        "ollama_model": "qwen3:4b",
        "fit_check": True,
        "fit_check_max_per_run": 25,
        "profile": PROFILE,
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
    known = {c["name"]: c for c in COMPANIES}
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
            S = _merge(DEFAULTS, json.loads(SETTINGS.read_text(encoding="utf-8")))
            if _fill_new_links(S):
                save(S)
            return S
        except Exception:
            pass
    save(DEFAULTS)
    return json.loads(json.dumps(DEFAULTS))


def save(s):
    DATA.mkdir(exist_ok=True)
    tmp = SETTINGS.with_suffix(".tmp")
    tmp.write_text(json.dumps(s, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(SETTINGS)
