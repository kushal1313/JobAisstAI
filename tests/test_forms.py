"""Form filling in a real headless browser against mock pages. Nothing reaches a real employer."""
import tempfile
import unittest
from pathlib import Path

from jobassist import apply

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

FIELDS = """
<label for="f">First Name *</label><input id="f" required>
<label for="l">Last Name *</label><input id="l" required>
<label for="c">Company name</label><input id="c">
<label for="e">Email *</label><input id="e" type="email" required>
<label for="p">Phone</label><input id="p">
<label for="r">Resume</label><input id="r" type="file" required>
"""
CANDIDATE = {"name": "Test Student", "email": "test@example.com", "phone": "+91-0000000000"}
JOB = {"url": "https://boards.greenhouse.io/mock/jobs/1", "cover_note": ""}


def form(extra: str = "") -> str:
    return (f"<form onsubmit=\"document.body.innerHTML='Your application has been received'; return false\">"
            f"{FIELDS}{extra}<button>Submit application</button></form>")


@unittest.skipIf(sync_playwright is None, "playwright not installed")
class FormTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch()
        cls.tmp = tempfile.TemporaryDirectory()
        cls.resume = Path(cls.tmp.name, "resume.pdf")
        cls.resume.write_bytes(b"%PDF-1.4 test")

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()
        cls.tmp.cleanup()

    def run_form(self, html: str, auto: bool = True, answer: str = "n"):
        page = self.browser.new_page()
        self.addCleanup(page.close)
        # Every request is answered locally, so no real site is contacted.
        page.route("**/*", lambda route: route.fulfill(body=html, content_type="text/html"))
        asked = []
        note = apply.submit(page, JOB, CANDIDATE, str(self.resume), auto,
                            ask=lambda prompt: asked.append(prompt) or answer)
        return page, note, bool(asked)

    def value(self, page, field):
        return page.locator(f"#{field}").input_value()

    def test_assisted_fills_but_does_not_submit(self):
        page, note, asked = self.run_form(form(), auto=False)
        self.assertEqual([self.value(page, f) for f in "flep"],
                         ["Test", "Student", "test@example.com", "+91-0000000000"])
        self.assertEqual(self.value(page, "c"), "")  # "Company name" must stay empty
        self.assertTrue(self.value(page, "r").endswith("resume.pdf"))
        self.assertIsNone(note)
        self.assertTrue(asked)

    def test_auto_submits_complete_form(self):
        _, note, asked = self.run_form(form())
        self.assertEqual(note, "auto-submitted")
        self.assertFalse(asked)

    def test_auto_stops_on_unanswered_question(self):
        page, note, asked = self.run_form(form('<label for="q">Why us?</label><textarea id="q" required></textarea>'))
        self.assertIsNone(note)
        self.assertTrue(asked)
        self.assertEqual(page.locator("#q").count(), 1)  # form still there, not sent

    def test_auto_stops_on_captcha(self):
        page, note, asked = self.run_form(form('<div class="g-recaptcha">captcha</div>'))
        self.assertIsNone(note)
        self.assertTrue(asked)
        self.assertEqual(page.locator("#f").count(), 1)

    def test_resume_goes_in_resume_box_not_autofill(self):
        decoy = '<input id="autofill" type="file">'
        page, _, _ = self.run_form(f"<form>{decoy}{FIELDS.replace('id=\"r\"', 'id=\"my_resume\"')}</form>", auto=False)
        self.assertEqual(self.value(page, "autofill"), "")
        self.assertTrue(self.value(page, "my_resume").endswith("resume.pdf"))

    def test_assisted_records_only_on_yes(self):
        _, note, _ = self.run_form(form(), auto=False, answer="y")
        self.assertEqual(note, "submitted by you")


if __name__ == "__main__":
    unittest.main()
