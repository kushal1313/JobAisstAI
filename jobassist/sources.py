"""Job sources that need no portal login: public career-page APIs and your own alert emails."""
import email
import html
import imaplib
import json
import os
import re
import urllib.request
from datetime import date, timedelta
from email import policy
from urllib.parse import urlsplit, urlunsplit


def _get(url: str):
    request = urllib.request.Request(url, headers={"User-Agent": "jobassist/0.1"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def strip_html(text: str) -> str:
    text = html.unescape(text or "")
    text = re.sub(r"(?is)<(script|style).*?</\1>", " ", text)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).strip()


def greenhouse(slug: str) -> list[dict]:
    data = _get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true")
    return [{"url": j["absolute_url"], "source": "greenhouse", "company": slug,
             "title": j["title"], "location": (j.get("location") or {}).get("name", ""),
             "description": strip_html(j.get("content", ""))} for j in data["jobs"]]


def lever(slug: str) -> list[dict]:
    data = _get(f"https://api.lever.co/v0/postings/{slug}?mode=json")
    return [{"url": j["hostedUrl"], "source": "lever", "company": slug,
             "title": j["text"], "location": (j.get("categories") or {}).get("location", ""),
             "description": j.get("descriptionPlain", "")} for j in data]


def ashby(slug: str) -> list[dict]:
    data = _get(f"https://api.ashbyhq.com/posting-api/job-board/{slug}")
    return [{"url": j["jobUrl"], "source": "ashby", "company": slug,
             "title": j["title"], "location": j.get("location", ""),
             "description": j.get("descriptionPlain", "")} for j in data["jobs"]]


# portal -> (domain, pattern the path of a job link must match)
PORTALS = {
    "linkedin": ("linkedin.com", r"/jobs/view/"),
    "naukri": ("naukri.com", r"/job-listings"),
    "instahyre": ("instahyre.com", r"/job-"),
    "internshala": ("internshala.com", r"/(internship|job)/detail"),
    "wellfound": ("wellfound.com", r"/jobs/\d"),
    "cutshort": ("cutshort.io", r"/job/"),
    "hirist": ("hirist.tech", r"/j/"),
    "unstop": ("unstop.com", r"/(jobs|internships)/"),
    "foundit": ("foundit.in", r"/job/"),
    "indeed": ("indeed.com", r"/(viewjob|rc/clk)"),
}


def links_from_html(body: str) -> list[dict]:
    """Pull job links out of an alert email. Link formats change; adjust PORTALS if needed."""
    jobs = []
    for href, label in re.findall(r'(?is)<a\s[^>]*?href="(https?://[^"]+)"[^>]*>(.*?)</a>', body):
        parts = urlsplit(html.unescape(href))
        host = parts.hostname or ""
        title = strip_html(label)
        for name, (domain, pattern) in PORTALS.items():
            if (host == domain or host.endswith("." + domain)) and re.search(pattern, parts.path) and title:
                # Drop tracking parameters, except Indeed, where the job id is in the query.
                query = parts.query if name == "indeed" else ""
                jobs.append({"url": urlunsplit((parts.scheme, parts.netloc, parts.path, query, "")),
                             "source": name, "title": title[:200], "description": title})
    return jobs


def email_alerts(cfg: dict) -> list[dict]:
    """Read recent mail from the portals' domains. Read-only: nothing is marked or deleted."""
    password = os.environ.get("JOBASSIST_EMAIL_PASSWORD")
    if not password:
        raise RuntimeError("JOBASSIST_EMAIL_PASSWORD is not set in .env")
    since = (date.today() - timedelta(days=cfg.get("days_back", 2))).strftime("%d-%b-%Y")
    jobs = []
    with imaplib.IMAP4_SSL(cfg["imap_host"]) as box:
        box.login(cfg["user"], password)
        box.select("INBOX", readonly=True)
        for domain, _ in PORTALS.values():
            _, found = box.search(None, "SINCE", since, "FROM", f'"{domain}"')
            for num in found[0].split():
                _, data = box.fetch(num, "(BODY.PEEK[])")
                message = email.message_from_bytes(data[0][1], policy=policy.default)
                part = message.get_body(preferencelist=("html",))
                if part:
                    jobs += links_from_html(part.get_content())
    return jobs


def collect(cfg: dict) -> tuple[list[dict], list[str]]:
    """All jobs from all configured sources. One failing source does not stop the others."""
    jobs, errors = [], []
    companies = cfg.get("companies", {})
    for fetch in (greenhouse, lever, ashby):
        for slug in companies.get(fetch.__name__, []):
            try:
                jobs += fetch(slug)
            except Exception as exc:
                errors.append(f"{fetch.__name__}/{slug}: {exc}")
    if cfg.get("email_alerts", {}).get("enabled"):
        try:
            jobs += email_alerts(cfg["email_alerts"])
        except Exception as exc:
            errors.append(f"email alerts: {exc}")
    return jobs, errors
