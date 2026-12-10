"""Pharma field pack: B.Pharm / MBA pharma roles. Used by Aqsa's install (the default when no pack is set)."""
import re

NAME = "pharma"
TAGLINE = "Fresher pharma jobs from company careers sites. No field sales or MR roles."
MAX_YEARS = 2  # hide jobs that ask for more years than this

# Roles NOT wanted: field sales and medical representative style jobs.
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

# Titles that are clearly above the level wanted.
SENIOR_RE = re.compile(
    r"\bsenior\b|\bsr\.?\b|\blead\b|\bhead\b|director|\bvp\b|vice president|principal|chief"
    r"|\bmanager\b|\bmgr\b|leader|\bII\b|\bIII\b|\bIV\b|\b(level|lvl) ?[3-9]\b|expert|architect",
    re.I,
)

# Role types: (label, weight, regex on title + description).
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

# Extra points for words from the background.
BONUS_RE = re.compile(r"b\.? ?pharm|pharmacy|pharmaceutical|\bmba\b|regulatory|excel|healthcare|life ?science", re.I)
BONUS_WORDS = {"pharmaceutical", "pharmacy", "mba", "regulatory", "b.pharm", "bpharm", "b pharm"}

PROFILE = (
    "Write a few lines about yourself here: degrees and years, internships, the kinds of roles you want "
    "(for example regulatory affairs, pharmacovigilance, clinical research, medical writing), and what you don't want."
)

KEYWORDS = ["regulatory affairs", "pharmacovigilance", "drug safety associate", "medical writer",
            "clinical research", "product management trainee", "management trainee pharma", "market access",
            "healthcare business analyst", "pharma market research", "quality assurance pharma"]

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
