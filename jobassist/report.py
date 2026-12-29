"""Daily Markdown report, optionally emailed to yourself."""
import os
import smtplib
from datetime import date
from email.message import EmailMessage
from pathlib import Path


def _line(job) -> str:
    company = f" at {job['company']}" if job["company"] else ""
    return f"- **{job['score']}** {job['title']}{company} ({job['source']}) {job['url']}"


def build(db, errors: list[str]) -> str:
    today = date.today().isoformat()
    applied = db.execute("SELECT * FROM jobs WHERE applied_at LIKE ? ORDER BY score DESC",
                         (today + "%",)).fetchall()
    waiting = db.execute("SELECT * FROM jobs WHERE status='shortlisted' ORDER BY score DESC").fetchall()
    found = db.execute("SELECT COUNT(*) FROM jobs WHERE found_at LIKE ?", (today + "%",)).fetchone()[0]
    unscored = db.execute("SELECT COUNT(*) FROM jobs WHERE status='new'").fetchone()[0]

    out = [f"# Job report {today}", "",
           f"New jobs found today: {found}. Applied today: {len(applied)}. "
           f"Waiting for you: {len(waiting)}. Not yet scored: {unscored}.",
           "", "## Applied today", *([_line(j) for j in applied] or ["- none"]),
           "", "## Waiting for you"]
    for job in waiting:
        out.append(_line(job))
        if job["gaps"]:
            out.append(f"  - Gaps: {job['gaps']}")
        if job["cover_note"]:
            out.append(f"  - Cover note: {' '.join(job['cover_note'].split())}")
    if not waiting:
        out.append("- none")
    if errors:
        out += ["", "## Problems", *[f"- {e}" for e in errors]]
    return "\n".join(out) + "\n"


def save(text: str, folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{date.today().isoformat()}.md"
    path.write_text(text)
    return path


def send_to_self(text: str, cfg: dict, user: str) -> None:
    message = EmailMessage()
    message["Subject"] = f"JobAssist report {date.today().isoformat()}"
    message["From"] = message["To"] = user
    message.set_content(text)
    with smtplib.SMTP_SSL(cfg["smtp_host"], 465) as smtp:
        smtp.login(user, os.environ["JOBASSIST_EMAIL_PASSWORD"])
        smtp.send_message(message)
