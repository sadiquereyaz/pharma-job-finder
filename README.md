# Pharma job finder

One page that lists fresh, fresher-friendly pharma jobs in India so you don't have to
check every company's career portal. Built for a B.Pharm + MBA (Pharmaceutical
Management) profile.

**What it does every morning (7 AM IST, GitHub Actions):**
1. Reads the public career sites of big pharma, CROs and med-tech companies (Workday,
   Greenhouse, Lever), plus optional job-board APIs (Adzuna, Jooble).
2. Keeps only India / remote jobs that fit: regulatory affairs, pharmacovigilance, medical
   writing, clinical research, product/brand management, market access, analytics,
   QA, supply chain, management trainee programmes.
3. Drops field sales and medical representative roles, and anything asking for more than
   2 years of experience.
4. Scores each job against the profile and publishes `site/` to GitHub Pages.

On the page you can search, filter by category, show only new or fresher-friendly jobs,
save jobs and mark them applied (stored in your browser). It also has one-click filtered
searches for Naukri, LinkedIn, Indeed and Foundit, which can't be read automatically.

## Change things
- **Add or remove companies, keywords:** `finder/config.py`
- **What counts as sales / senior / relevant:** `finder/filters.py` (tests in `tests/`)
- **Refresh now:** Actions → *Update job list* → *Run workflow*

## Optional: more jobs from job boards
Create free API keys and add them under Settings → Secrets and variables → Actions:
- Adzuna (https://developer.adzuna.com): `ADZUNA_APP_ID`, `ADZUNA_APP_KEY`
- Jooble (https://jooble.org/api/about): `JOOBLE_KEY`

## Run locally
```
python -m unittest discover -s tests
python -m finder.collect        # writes site/jobs.json
python -m http.server -d site   # open http://localhost:8000
```

## Laptop version (`local/`)

`local/` holds the Windows laptop version of Job Finder (real browser, works on sites that block GitHub's servers, optional AI).
It is installed once from a zip; after that it updates itself from this folder: the **Update now** button on its page,
`4 - Update Job Finder.bat`, or automatically before each daily search. Updates replace only app files and keep `data\`
(settings, jobs, saved repair paths) and `.venv\`. To publish an update, change files in `local/` and raise the number in `local/VERSION`.
