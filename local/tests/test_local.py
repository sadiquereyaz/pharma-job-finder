import os, threading, functools, unittest
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from jobfinder import readers, filters

SITE = os.path.join(os.path.dirname(__file__), "site")

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

class Local(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=SITE))
        cls.base = f"http://127.0.0.1:{cls.srv.server_port}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def test_robots(self):
        self.assertTrue(readers.robots_allows(self.base + "/api.html"))
        self.assertFalse(readers.robots_allows(self.base + "/private/x"))
        self.assertTrue(readers.robots_allows(self.base + "/private/ok"))

    def test_detect(self):
        self.assertEqual(readers.detect("https://pfizer.wd1.myworkdayjobs.com/PfizerCareers"), "Workday")
        self.assertEqual(readers.detect("https://careers.smartrecruiters.com/X"), "SmartRecruiters")
        self.assertEqual(readers.detect("https://careers.sunpharma.com/search/"), "Website")

    def _browser_read(self, path):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            b = pw.chromium.launch(executable_path=os.environ.get("JOBFINDER_CHROME") or None)
            ctx = b.new_context()
            jobs = readers.read_website(ctx, "TestCo", self.base + path, lambda j: True, print, None)
            b.close()
        return jobs

    def test_page_data(self):
        jobs = self._browser_read("/api.html")
        self.assertEqual(len(jobs), 4)
        self.assertEqual(jobs[0]["location"], "Ahmedabad, India")
        self.assertTrue(jobs[0]["url"].endswith("/job/101"))
        kept = [j["title"] for j in jobs if filters.evaluate(j, ["india"])[0]]
        self.assertEqual(sorted(kept), ["Product Management Trainee", "Regulatory Affairs Associate"])

    def test_links(self):
        jobs = self._browser_read("/links.html")
        titles = [j["title"] for j in jobs]
        self.assertEqual(len(jobs), 3, titles)
        kept = [j["title"] for j in jobs if filters.evaluate(j, ["india"])[0]]
        self.assertIn("Management Trainee - Market Access", kept)
        self.assertNotIn("Territory Manager", kept)

if __name__ == "__main__":
    unittest.main()
