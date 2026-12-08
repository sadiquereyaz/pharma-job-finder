"""Everything you might want to tweak lives here.

Edit the lists below, commit, and the next daily run picks up the change.
"""

# ---------------------------------------------------------------------------
# Company career sites that run on Workday (most big pharma and CROs do).
# Find the values by opening a company's careers page: the URL looks like
#   https://<tenant>.<wdN>.myworkdayjobs.com/<site>
# A wrong entry only shows up as "failed" in the Sources panel of the page.
# ---------------------------------------------------------------------------
WORKDAY_COMPANIES = [
    # name,                      host,                                   tenant,              site
    ("Novartis",                 "novartis.wd3.myworkdayjobs.com",       "novartis",          "Novartis_Careers"),
    ("Pfizer",                   "pfizer.wd1.myworkdayjobs.com",         "pfizer",            "PfizerCareers"),
    ("AstraZeneca",              "astrazeneca.wd3.myworkdayjobs.com",    "astrazeneca",       "Careers"),
    ("GSK",                      "gsk.wd5.myworkdayjobs.com",            "gsk",               "GSKCareers"),
    ("Sanofi",                   "sanofi.wd3.myworkdayjobs.com",         "sanofi",            "SanofiCareers"),
    ("IQVIA",                    "iqvia.wd1.myworkdayjobs.com",          "iqvia",             "IQVIA"),
    ("Abbott",                   "abbott.wd5.myworkdayjobs.com",         "abbott",            "abbottcareers"),
    ("Bristol Myers Squibb",     "bristolmyerssquibb.wd5.myworkdayjobs.com", "bristolmyerssquibb", "BMS"),
    ("MSD",                      "msd.wd5.myworkdayjobs.com",            "msd",               "SearchJobs"),
    ("Johnson & Johnson",        "jj.wd5.myworkdayjobs.com",             "jj",                "JJ"),
    ("Amgen",                    "amgen.wd1.myworkdayjobs.com",          "amgen",             "Careers"),
    ("Takeda",                   "takeda.wd3.myworkdayjobs.com",         "takeda",            "External"),
    ("Eli Lilly",                "lilly.wd5.myworkdayjobs.com",          "lilly",             "LLY"),
    ("Thermo Fisher / PPD",      "thermofisher.wd5.myworkdayjobs.com",   "thermofisher",      "ThermoFisherCareers"),
    ("Baxter",                   "baxter.wd1.myworkdayjobs.com",         "baxter",            "baxter"),
    ("Medtronic",                "medtronic.wd1.myworkdayjobs.com",      "medtronic",         "MedtronicCareers"),
]

# Companies on Greenhouse (public job board API). (name, board token, api host)
GREENHOUSE_COMPANIES = []

# Companies on Lever (public postings API). (name, company slug)
LEVER_COMPANIES = []

# Keywords sent to job-board APIs (Adzuna / Jooble, only if you add their free keys).
SEARCH_KEYWORDS = [
    "regulatory affairs",
    "pharmacovigilance",
    "drug safety associate",
    "medical writer",
    "clinical research associate",
    "clinical data",
    "pharma management trainee",
    "product management trainee pharma",
    "market access",
    "pharma business analyst",
    "healthcare market research",
    "quality assurance pharma",
]

# Only keep jobs whose location mentions one of these (case-insensitive).
# Empty list = keep every location.
LOCATION_MUST_CONTAIN = ["india", "remote"]

# Drop jobs not seen for this many days (closed postings).
MAX_AGE_DAYS = 45

# SAP SuccessFactors career sites (job URLs look like https://<host>/job/<City-Title>/<id>/). (name, host)
SUCCESSFACTORS_COMPANIES = []

# SmartRecruiters company ids (from https://careers.smartrecruiters.com/<id>). (name, id)
SMARTRECRUITERS_COMPANIES = []
