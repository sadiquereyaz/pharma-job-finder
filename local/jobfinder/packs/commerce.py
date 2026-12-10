"""Commerce pack: B.Com / finance and accounting graduates looking at banking, finance and
accounting operations roles (banks' India centres, KPOs, shared service centres)."""
import re

NAME = "commerce"
TAGLINE = "Banking, finance and accounting operations jobs from company careers sites. No sales, telecalling or collections roles."
MAX_YEARS = 3  # hide jobs that ask for more years than this

# Roles NOT wanted: selling, telecalling, field collections.
SALES_RE = re.compile(
    r"sales|telecall|tele-call|tele ?marketing|insurance (advisor|agent)|\bbde\b|business development"
    r"|collection (agent|executive|officer)|recovery (agent|officer|executive)|field (officer|executive|agent)"
    r"|direct selling|\bdsa\b|cross[- ]sell|feet on street|\bfos\b|relationship (manager|officer)|branch banking"
    r"|loan (officer|agent)|retail banking officer|marketing executive|channel partner",
    re.I,
)

# Off-field roles banks and back offices also post (IT, HR, legal...), and test postings.
OFF_FIELD_RE = re.compile(
    r"engineer|developer|software|\bit\b|cyber|devops|data scien|machine learning|\bjava\b|python|\bsap (abap|basis)\b"
    r"|cloud|architect|\bqa\b|test(er|ing)\b|\btest\b|designer|\bux\b|\bhr\b|human resource|recruit|talent acquisition"
    r"|legal|lawyer|counsel|paralegal|nurse|doctor|clinical|mechanic|electric|maintenance|driver|warehouse|security guard"
    r"|do not apply|facilit",
    re.I,
)

# Titles above the level wanted. "Senior Associate / Senior Analyst / Senior Process Associate"
# (often 1-3 years at banks and KPOs) are kept.
SENIOR_RE = re.compile(
    r"\b(senior|sr\.?)\b(?! (process )?(associate|analyst|executive|officer|specialist|processor))"
    r"|\blead\b|\bhead\b|director|\bvp\b|\bavp\b|vice president|principal|chief|\bmanager\b|\bmgr\b|leader"
    r"|\bIII\b|\bIV\b|\b(level|lvl) ?[4-9]\b|expert|architect|team lead|supervisor",
    re.I,
)

# Role types: (label, weight, regex on title + description).
CATEGORIES = [
    ("Banking operations", 10, r"banking operations|bank(ing)? ops|payments? (operations|processing|associate|analyst|officer)|\bwire\b|swift"
                               r"|\bkyc\b|\baml\b|anti[- ]money|client onboarding|trade (operations|finance|support|settlement)|settlement"
                               r"|clearing|cash management|lending operations|loan (operations|servicing)|operations (associate|analyst|officer|specialist|processor)"),
    ("Financial operations / F&A", 10, r"financ(e|ial) operations|\bf&a\b|f ?& ?a\b|finance (and|&) accounting|finance (associate|analyst|executive)"
                                       r"|accounting (associate|analyst|executive)|general ledger|\bgl\b|record[- ]to[- ]report|\br2r\b|\brtr\b"
                                       r"|month[- ]end|journal entr|accounts? (associate|executive|assistant|analyst)|accountant|book ?keeping"),
    ("Mortgage operations", 9, r"mortgage|loan servicing|underwrit|title (examiner|search|insurance|officer)|escrow|closing (specialist|associate)"
                               r"|property tax|loan (processor|processing)|\blien\b"),
    ("Accounts payable (P2P)", 10, r"accounts payable|\bp2p\b|procure[- ]to[- ]pay|purchase[- ]to[- ]pay|\bptp\b|invoice processing"
                                   r"|vendor (payment|management|master)|\bap\b (associate|analyst|specialist|executive|processor)|expense (audit|processing)|\bt&e\b"),
    ("Accounts receivable (O2C)", 10, r"accounts receivable|\bo2c\b|order[- ]to[- ]cash|\botc\b|cash applications?|billing (associate|analyst|specialist|executive)"
                                      r"|collections? (analyst|specialist)|credit (and|&) collections|\bar\b (associate|analyst|specialist|executive)|invoicing|dispute"),
    ("Reconciliation", 10, r"reconcil|\brecs?\b|breaks? (resolution|management)|cash (and|&) position|nostro|intercompany"),
    ("Fund accounting / fund operations", 10, r"fund (accounting|accountant|administration|operations|services)|\bnav\b|net asset value|transfer agency"
                                              r"|custody|asset servicing|investment operations|portfolio (operations|accounting)|corporate actions"
                                              r"|securities (operations|services)|middle office|back office|trade capture|pricing (analyst|associate)"),
    ("Audit / tax / compliance", 7, r"\baudit\b|audit (associate|assistant)|internal control|\bsox\b|tax (associate|analyst|executive)|\bgst\b|\btds\b"
                                    r"|compliance (associate|analyst)|risk (associate|analyst)"),
    ("Financial analysis / reporting", 7, r"financial analyst|\bfp ?& ?a\b|financial planning|credit analyst|credit (risk|review)|financial reporting"
                                          r"|regulatory reporting|treasury|valuation|\bmis\b (executive|analyst)|reporting analyst"),
    ("Graduate / trainee programme", 8, r"graduate (programme|program|trainee)|management trainee|analyst (programme|program)|apprentice|\btrainee\b"),
    ("Customer service (banking)", 3, r"customer (service|support|care)|contact cent(er|re)|voice process|chat process|client service"),
]

# Extra points for words from the background.
BONUS_RE = re.compile(r"b\.? ?com\b|bcom|commerce|finance|accounting|banking|excel|reconcil|payments?|ledger|\bkyc\b", re.I)
BONUS_WORDS = {"b.com", "bcom", "b com", "commerce", "banking", "finance", "accounting"}

PROFILE = (
    "Write a few lines about yourself here: degree and year, work experience, the kinds of roles you want "
    "(for example banking operations, accounts payable, reconciliation, fund accounting), and what you don't want."
)

KEYWORDS = ["banking operations associate", "financial operations associate", "mortgage operations associate",
            "accounts payable associate", "accounts receivable associate", "reconciliation analyst",
            "fund accounting associate"]

# Careers pages, found and checked by web search (Dec 2026). An empty link means no official careers page
# could be verified: those companies get one-click LinkedIn and Naukri searches; paste a link on the page to check them daily.
COMPANIES = [
    # Workday sites (read through the site's own job search, filtered to India)
    {"name": "Wells Fargo", "url": "https://wf.wd1.myworkdayjobs.com/WellsFargoJobs"},
    {"name": "State Street", "url": "https://statestreet.wd1.myworkdayjobs.com/Global"},
    {"name": "Northern Trust", "url": "https://ntrs.wd1.myworkdayjobs.com/en-US/northerntrust"},
    {"name": "MUFG", "url": "https://mufgub.wd3.myworkdayjobs.com/MUFG-Careers"},
    {"name": "Deutsche Bank", "url": "https://db.wd3.myworkdayjobs.com/DBWebsite"},
    {"name": "Barclays", "url": "https://barclays.wd3.myworkdayjobs.com/en-US/External_Career_Site_Barclays"},
    {"name": "Fidelity National Financial", "url": "https://fntg.wd5.myworkdayjobs.com/en-US/FNF-Careers"},
    {"name": "Apex Group", "url": "https://theapexgroup.wd3.myworkdayjobs.com/apexgroupcareers"},
    # Company careers sites
    {"name": "HSBC", "url": "https://apply.careers.hsbc.com/search-jobs/India"},
    {"name": "ANZ", "url": "https://careers.anz.com/search/?createNewAlert=false&q=&locationsearch=&optionsFacetsDD_country=IN"},
    {"name": "BNP Paribas", "url": "https://group.bnpparibas/en/careers/all-job-offers/bnp-paribas-india-solutions"},
    {"name": "Standard Chartered", "url": "https://www.sc.com/en/global-careers/experienced-hire/spotlight/careers-in-gbs-india/"},
    {"name": "Citi", "url": "https://jobs.citi.com/search-jobs"},
    {"name": "Genpact", "url": "https://www.genpact.com/careers"},
    {"name": "Deloitte (USI)", "url": "https://usijobs.deloitte.com/en_US/careersUSI"},
    {"name": "Infosys BPM", "url": "https://career.infosys.com/joblist?companyhiringtype=BPM&countrycode=IN"},
    {"name": "Cargill", "url": "https://careers.cargill.com/en/Bengaluru"},
    {"name": "Lowe's India", "url": "https://talent.lowes.com/in/en"},
    {"name": "Revantage", "url": "https://www.revantage.com/india/"},
    {"name": "Accenture", "url": "https://www.accenture.com/in-en/careers", "note": "Check rehire eligibility before applying."},
    {"name": "IBM", "url": "https://www.ibm.com/careers/search"},
    # Search links only (no verified careers page yet; paste one with Edit to check daily)
    {"name": "JPMorgan Chase", "url": ""},
    {"name": "Trimont", "url": ""},
    {"name": "Goldman Sachs", "url": ""},
    {"name": "American Express", "url": ""},
    {"name": "BNY", "url": ""},
    {"name": "UBS", "url": ""},
    {"name": "Societe Generale", "url": ""},
    {"name": "Fidelity International", "url": ""},
    {"name": "EXL", "url": ""},
    {"name": "WNS", "url": ""},
    {"name": "Wipro", "url": ""},
    {"name": "TCS", "url": ""},
    {"name": "Capgemini", "url": ""},
    {"name": "EY GDS", "url": ""},
    {"name": "KPMG India", "url": ""},
    {"name": "PwC India", "url": ""},
]
