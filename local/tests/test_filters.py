import unittest
from jobfinder import filters

IN = ["india"]

def job(title, desc="", loc="Hyderabad, India"):
    return {"title": title, "description": desc, "location": loc}

class Filters(unittest.TestCase):
    def keep(self, *a, **k):
        ok, why = filters.evaluate(job(*a, **k), IN); self.assertTrue(ok, f"{a[0]} dropped: {why}")
    def drop(self, *a, **k):
        ok, why = filters.evaluate(job(*a, **k), IN); self.assertFalse(ok, f"{a[0]} kept")

    def test_wanted_roles(self):
        self.keep("Regulatory Affairs Associate", "B.Pharm with 0-1 years of experience")
        self.keep("Drug Safety Associate", "Freshers with pharmacy degree may apply")
        self.keep("Product Management Trainee", "MBA pharma 2026 batch")
        self.keep("Management Trainee - Market Access")
        self.keep("Business Analyst, Commercial Insights", "MBA from pharmaceutical management background")
        self.keep("Medical Writer I", "Pharmaceutical writing")

    def test_sales_and_mr_dropped(self):
        for t in ["Medical Representative", "Business Executive - Cardiology", "Territory Manager",
                  "Area Business Manager", "Sales Officer", "Key Account Executive", "MR - Gurgaon"]:
            self.drop(t, "pharmaceutical")

    def test_senior_dropped(self):
        self.drop("Senior Manager Regulatory Affairs")
        self.drop("Associate Director, Pharmacovigilance")
        self.drop("Regulatory Affairs Executive", "Minimum 4-6 years of experience in regulatory affairs")

    def test_off_field_dropped(self):
        self.drop("Java Developer", "Build backend services")
        self.drop("TEST JR-do not apply", "pharmaceutical fresher")
        self.drop("Associate - HR Operations", "pharmaceutical")
        self.drop("Analytics Engineer I, Commercialization", "pharmaceutical")
        self.drop("HR Leader, Supply Chain")
        self.drop("Regulatory Affairs Associate", loc="Boston, MA, United States")

    def test_years(self):
        self.assertEqual(filters.min_years_required("requires 3-5 years of relevant experience"), 3)
        self.assertEqual(filters.min_years_required("experience: 0 to 2 yrs"), 0)
        self.assertIsNone(filters.min_years_required("great team"))

if __name__ == "__main__":
    unittest.main()


class CustomKeywords(unittest.TestCase):
    def tearDown(self):
        filters.set_custom_keywords([], [])

    def test_include_and_exclude(self):
        self.assertFalse(filters.evaluate(job("Formulation Scientist Trainee", "pharmaceutical"), IN)[0])
        filters.set_custom_keywords(["formulation"], ["quality control"])
        ok, _ = filters.evaluate(job("Formulation Scientist Trainee", "pharmaceutical"), IN)
        self.assertTrue(ok)
        self.assertFalse(filters.evaluate(job("Quality Control Associate", "pharmaceutical fresher"), IN)[0])


class CommercePack(unittest.TestCase):
    def setUp(self):
        filters.use_pack("commerce", 3, ["bengaluru"])
        filters.set_custom_keywords([], [])

    def tearDown(self):
        filters.use_pack("pharma")

    def check(self, title, location="Bengaluru", desc=""):
        return filters.evaluate({"title": title, "location": location, "description": desc}, [])[0]

    def test_wanted_roles(self):
        for t in ("Banking Operations Associate", "Accounts Payable Analyst", "Fund Accounting Associate",
                  "Senior Process Associate - Reconciliation", "Mortgage Operations Associate", "Cash Applications Specialist"):
            self.assertTrue(self.check(t), t)

    def test_unwanted_roles(self):
        for t in ("Telecaller", "Relationship Manager", "Insurance Advisor", "Software Engineer", "Vice President - Operations",
                  "Collection Executive"):
            self.assertFalse(self.check(t), t)

    def test_years_and_abroad(self):
        self.assertTrue(self.check("KYC Analyst", desc="2-3 years experience"))
        self.assertFalse(self.check("KYC Analyst", desc="minimum 5 years experience"))
        self.assertFalse(self.check("KYC Analyst", location="Gold Coast, AU"))
