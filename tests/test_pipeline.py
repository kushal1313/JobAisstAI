"""Offline tests: no network, no API key, no browser. Sample data only."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from jobassist import __main__ as cli, apply, config, db as store, report, score, sources

SEARCH = {"title_include": ["intern", "developer"], "title_exclude": ["senior", "lead"],
          "locations": ["bengaluru", "remote"]}
EMAIL = """
<a href="https://www.linkedin.com/jobs/view/123?trk=abc">Software Developer Intern</a>
<a href="https://www.naukri.com/job-listings-python-developer-456?src=mail"><b>Python Developer</b></a>
<a href="https://linkedin.com.evil.example/jobs/view/9">Fake Intern</a>
<a href="https://www.linkedin.com/settings">Unsubscribe</a>
"""


def job(url, title, location="Remote"):
    return {"url": url, "source": "greenhouse", "title": title, "location": location}


class PipelineTest(unittest.TestCase):
    def test_email_links(self):
        jobs = sources.links_from_html(EMAIL)
        self.assertEqual([j["source"] for j in jobs], ["linkedin", "naukri"])
        self.assertEqual(jobs[0]["url"], "https://www.linkedin.com/jobs/view/123")

    def test_env_quotes_are_stripped(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, ".env").write_text("A=\"one\"\nB='two'\nC=three\nD=\"\"\n")
            Path(tmp, "config.toml").write_text("")
            with mock.patch.object(config, "ROOT", Path(tmp)), mock.patch.dict("os.environ", {}, clear=True):
                config.load()
                self.assertEqual(dict(os.environ), {"A": "one", "B": "two", "C": "three"})

    def test_filter(self):
        self.assertTrue(score.passes_filter(job("u", "Developer Intern"), SEARCH))
        self.assertFalse(score.passes_filter(job("u", "Senior Developer"), SEARCH))
        self.assertFalse(score.passes_filter(job("u", "Developer", "Berlin"), SEARCH))

    def test_run_score_dedupe_report(self):
        jobs = [job("https://boards.greenhouse.io/x/jobs/1", "Developer Intern"),
                job("https://boards.greenhouse.io/x/jobs/1", "Developer Intern"),
                job("https://boards.greenhouse.io/x/jobs/2", "Senior Developer")]
        fake = lambda *a: {"score": 90, "verdict": "good", "gaps": "Docker", "cover_note": "Hello"}
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "resume.md").write_text("Python")
            cfg = {"candidate": {"resume_text": "resume.md"}, "search": SEARCH,
                   "scoring": {"model": "m", "shortlist_score": 70}}
            db = store.connect(Path(tmp, "jobs.db"))
            with mock.patch.object(config, "ROOT", Path(tmp)), \
                 mock.patch.object(sources, "collect", return_value=(jobs, [])):
                self.assertEqual(cli.search_and_score(db, cfg, scorer=fake), [])
            statuses = [r["status"] for r in db.execute("SELECT status FROM jobs ORDER BY id")]
            self.assertEqual(statuses, ["shortlisted", "skipped"])
            self.assertIn("Waiting for you: 1", report.build(db, []))
            store.mark_applied(db, 1, "test")
            self.assertIn("Applied today: 1", report.build(db, []))
            self.assertEqual(store.applied_today(db), 1)
            db.close()

    def test_auto_submit_gates(self):
        good = {"url": "https://jobs.lever.co/x/1", "score": 90}
        auto = {"mode": "auto", "auto_min_score": 85, "daily_limit": 2}
        self.assertTrue(apply.can_auto_submit(good, auto, 0))
        self.assertFalse(apply.can_auto_submit(good, {**auto, "mode": "assisted"}, 0))
        self.assertFalse(apply.can_auto_submit(good, auto, 2))
        self.assertFalse(apply.can_auto_submit({**good, "score": 80}, auto, 0))
        for url in ("https://www.linkedin.com/jobs/view/1", "https://jobs.lever.co.evil.example/x"):
            self.assertFalse(apply.can_auto_submit({**good, "url": url}, auto, 0))


if __name__ == "__main__":
    unittest.main()
