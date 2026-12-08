"""One-off check of which career sites answer from GitHub's servers. Run: python -m finder.probe"""
from finder import sources, filters

SF = [  # (name, host) SuccessFactors career sites
    ("Sun Pharma", "careers.sunpharma.com"), ("Syngene", "careers.syngeneintl.com"),
    ("Boehringer Ingelheim", "jobs.boehringer-ingelheim.com"), ("Glenmark", "career.glenmarkpharma.com"),
    ("Lupin", "careers.lupin.com"), ("Biocon", "careers.biocon.com"), ("Novo Nordisk", "careers.novonordisk.com"),
    ("Cipla", "careers.cipla.com"), ("Zydus", "careers.zyduslife.com"), ("Piramal", "careers.piramal.com"),
    ("Jubilant", "careers.jubl.com"), ("Siemens Healthineers", "jobs.siemens-healthineers.com"),
    ("Aurobindo", "careers.aurobindo.com"), ("Torrent", "careers.torrentpharma.com"), ("Alkem", "careers.alkemlabs.com"),
    ("Sanofi", "jobs.sanofi.com"), ("Novartis", "jobs.novartis.com"), ("Bayer", "career.bayer.com"),
]
SR = [  # (name, SmartRecruiters company id)
    ("Dr. Reddy's", "Drreddyslaboratorieslimited"), ("Biocon", "Biocon"), ("Biocon Biologics", "BioconBiologics"),
    ("Syngene", "SyngeneInternational"), ("Gland Pharma", "GlandPharma"), ("Cipla", "Cipla"), ("Mankind", "MankindPharma"),
    ("ZS", "ZSAssociates"), ("Sai Life Sciences", "SaiLifeSciences"), ("Laurus Labs", "LaurusLabs"),
    ("Wockhardt", "Wockhardt"), ("Eris", "ErisLifesciences"), ("Emcure", "Emcure"), ("Intas", "IntasPharmaceuticals"),
    ("Serum Institute", "SerumInstituteofIndia"), ("Bharat Biotech", "BharatBiotech"), ("Tata 1mg", "Tata1mg"),
    ("Syneos Health", "SyneosHealth"), ("Novo Nordisk", "NovoNordisk"), ("Siemens Healthineers", "SiemensHealthineers"),
]
WD = [  # (name, host, tenant, site)
    ("Syneos Health", "syneoshealth.wd12.myworkdayjobs.com", "syneoshealth", "syneoshealth"),
    ("Syneos Health", "syneoshealth.wd1.myworkdayjobs.com", "syneoshealth", "syneoshealth"),
    ("ZS", "zs.wd1.myworkdayjobs.com", "zs", "ZS_Careers"),
    ("Optum", "uhg.wd1.myworkdayjobs.com", "uhg", "External"),
    ("Novo Nordisk", "novonordisk.wd3.myworkdayjobs.com", "novonordisk", "NovoNordiskCareers"),
    ("Accenture", "accenture.wd103.myworkdayjobs.com", "accenture", "AccentureCareers"),
    ("Cognizant", "cognizant.wd1.myworkdayjobs.com", "cognizant", "Cognizant_Careers"),
    ("Siemens Healthineers", "siemens.wd3.myworkdayjobs.com", "siemens", "Siemens"),
    ("Parexel", "parexel.wd1.myworkdayjobs.com", "parexel", "Parexel_External_Careers"),
    ("Biological E", "biologicale.wd3.myworkdayjobs.com", "biologicale", "External"),
]

def show(kind, name, fn):
    try:
        jobs = fn()
        india = [j for j in jobs if filters.location_ok(j["location"], ["india", "remote"])]
        kept = [j for j in jobs if filters.evaluate(dict(j), ["india", "remote"])[0]]
        print(f"OK   {kind:3s} {name:22s} jobs={len(jobs):4d} india={len(india):4d} kept={len(kept):3d} e.g. {jobs[0]['title'][:50] if jobs else ''}")
    except Exception as e:
        print(f"FAIL {kind:3s} {name:22s} {str(e)[:150]}")

for n, h in SF:
    show("SF", f"{n} ({h})", lambda h=h, n=n: sources.fetch_successfactors(n, h))
for n, c in SR:
    show("SR", f"{n} ({c})", lambda c=c, n=n: sources.fetch_smartrecruiters(n, c, prefilter=lambda j: False))
for n, h, t, s in WD:
    show("WD", f"{n} ({h})", lambda n=n, h=h, t=t, s=s: sources.fetch_workday(n, h, t, s, prefilter=lambda j: False, max_pages=3))
