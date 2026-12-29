"""Fill company career-page forms. Job portals are never automated."""
import re
from urllib.parse import urlsplit

from . import db as store

ATS_HOSTS = ("boards.greenhouse.io", "job-boards.greenhouse.io", "jobs.lever.co", "jobs.ashbyhq.com")


def is_career_page(url: str) -> bool:
    # Exact host match, so a look-alike such as jobs.lever.co.evil.com is rejected.
    return urlsplit(url).hostname in ATS_HOSTS


def can_auto_submit(job, settings: dict, done_today: int) -> bool:
    return (settings.get("mode") == "auto"
            and is_career_page(job["url"])
            and (job["score"] or 0) >= settings.get("auto_min_score", 85)
            and done_today < settings.get("daily_limit", 10))


def _fill(page, candidate: dict, resume_path: str) -> None:
    first, _, last = candidate["name"].partition(" ")
    for label, value in (("First name", first), ("Last name", last), ("Full name", candidate["name"]),
                         ("Name", candidate["name"]), ("Email", candidate["email"]),
                         ("Phone", candidate["phone"])):
        field = page.get_by_label(re.compile(rf"^\s*{label}\b", re.I)).first  # not "Company name"
        if value and field.count() and not field.input_value():
            field.fill(value)
    # Prefer the box marked as the resume: Ashby puts an "autofill" upload before it.
    upload = page.locator("input[type=file][id*=resume i]")
    upload = upload.first if upload.count() else page.locator("input[type=file]").first
    if upload.count():
        upload.set_input_files(resume_path)


def _blockers(page) -> list[str]:
    """Reasons a human has to finish this form."""
    reasons = []
    if page.locator("iframe[src*='captcha'], .g-recaptcha, .h-captcha").count():
        reasons.append("CAPTCHA")
    empty = page.evaluate("""() => [...document.querySelectorAll(
        'input[required], select[required], textarea[required], [aria-required="true"]')]
        .filter(e => e.type === 'checkbox' || e.type === 'radio' ? !e.checked : !e.value).length""")
    if empty:
        reasons.append(f"{empty} required field(s) empty")
    return reasons


def submit(page, job, candidate: dict, resume_path: str, auto: bool, ask=input) -> str | None:
    """Returns a note if the application was sent, otherwise None."""
    url = job["url"].rstrip("/")
    if urlsplit(url).hostname == "jobs.lever.co":
        url += "/apply"
    elif urlsplit(url).hostname == "jobs.ashbyhq.com":
        url += "/application"
    page.goto(url)
    _fill(page, candidate, resume_path)
    if job["cover_note"]:
        print("\nCover note (paste if the form asks):\n" + job["cover_note"])
    if auto:
        blockers = _blockers(page)
        button = page.get_by_role("button", name="Submit").first
        # "Thank you for your interest" on the form itself must not count as confirmation.
        confirmation = page.get_by_text(re.compile("application (has been )?(received|submitted)|thank you for applying", re.I))
        if confirmation.count():
            blockers.append("cannot tell confirmation apart from page text")
        if not blockers and button.count():
            button.click()
            try:
                confirmation.first.wait_for(timeout=15000)
                return "auto-submitted"
            except Exception:
                print("No confirmation seen. Check the browser.")
        else:
            print("Needs you:", ", ".join(blockers) or "Submit button not found")
    if ask("Submit in the browser yourself, then type y if it went through [y/N]: ").strip().lower() == "y":
        return "submitted by you"
    return None


def run(db, cfg: dict, resume_path: str) -> None:
    from playwright.sync_api import sync_playwright

    settings = cfg["apply"]
    jobs = db.execute("SELECT * FROM jobs WHERE status='shortlisted' ORDER BY score DESC").fetchall()
    career = [j for j in jobs if is_career_page(j["url"])]
    print(f"{len(career)} career-page jobs to apply to; "
          f"{len(jobs) - len(career)} to open yourself (see the report).")
    if not career:
        return
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        for job in career:
            done = store.applied_today(db)
            if done >= settings.get("daily_limit", 10):
                print("Daily limit reached.")
                break
            print(f"\n[{job['score']}] {job['title']} at {job['company']}\n{job['url']}")
            page = browser.new_page()
            try:
                note = submit(page, job, cfg["candidate"], resume_path,
                              can_auto_submit(job, settings, done))
                if note:
                    store.mark_applied(db, job["id"], note)
            except Exception as exc:
                print("Could not apply:", exc)
            finally:
                page.close()
        browser.close()
