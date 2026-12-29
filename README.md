# Roopchand-JobAssistAI

A command-line assistant for a student's job search. It collects job openings, scores each one against your resume with Claude, fills company application forms for you to check, and writes a daily report.

Why it is built this way: [DESIGN.md](DESIGN.md).

## How it works

```
 Company career pages ──┐
 Job alert emails ──────┼─> Save, skip duplicates ─> Keyword filter ─> Claude score ─> Shortlist
 Jobs you add by hand ──┘         (SQLite)               (free)          (0-100)          │
                                                                                          v
                                                  Daily report <── Tracker <── You apply
```

1. **Collect.** Reads the public job lists of companies on Greenhouse, Lever and Ashby, the job links in your alert emails, and anything you add yourself.
2. **Filter.** Drops jobs whose title or location does not match your rules, before anything is spent on them.
3. **Score.** Claude returns a score, a verdict, the gaps in your resume and a short cover note. Jobs at or above `shortlist_score` are shortlisted.
4. **Apply.** For career-page jobs, a browser opens and the form is filled. You check it and press Submit.
5. **Report.** A Markdown file in `reports/` lists what is waiting for you, with gaps and cover notes.

### Portals such as LinkedIn and Naukri

The tool never logs in to a job portal, because several forbid automation and can restrict your account. Instead, you create a job alert on the portal, the portal emails you, and the tool reads that email. You then open the link and apply yourself.

Supported alert senders: LinkedIn, Naukri, Instahyre, Internshala, Wellfound, Cutshort, Hirist, Unstop, Foundit and Indeed. Portals change their email links from time to time; if jobs stop appearing, check `PORTALS` in `jobassist/sources.py`.

## What you need

- macOS or Linux with Python 3.11 or newer (the daily schedule script is macOS only)
- An Anthropic API key from the [Claude Console](https://platform.claude.com/). Scoring is billed to it.
- Your resume as a PDF and as text
- Optional: a Gmail app password, to read job alert emails

## Setup (once)

```bash
python3 -m venv .venv
```
```bash
.venv/bin/pip install -r requirements.txt
```
```bash
.venv/bin/playwright install chromium
```
```bash
cp config.example.toml config.toml && cp .env.example .env
```

Then:

1. **Resume.** Save it as `profile/resume.pdf` (uploaded to forms) and `profile/resume.md` (plain text, used for scoring). `profile/resume.example.md` shows the layout.
2. **Keys.** Put your key in `.env` after `ANTHROPIC_API_KEY=`. A key already set in your shell takes priority over the one in `.env`.
3. **Details.** Edit `config.toml`: your name, email, phone and search rules.
4. **Job sources.** Add at least one of the two below, or nothing will be collected.

### Source 1: company career pages

Take the company's short name from its careers URL and add it to `config.toml`:

| Careers URL | Setting |
|---|---|
| `boards.greenhouse.io/<name>` or `job-boards.greenhouse.io/<name>` | `greenhouse = ["<name>"]` |
| `jobs.lever.co/<name>` | `lever = ["<name>"]` |
| `jobs.ashbyhq.com/<name>` | `ashby = ["<name>"]` |

### Source 2: job alert emails

1. Create daily job alerts on each portal for your roles, sent to your Gmail address.
2. Make a Gmail [app password](https://myaccount.google.com/apppasswords) (needs 2-Step Verification) and put it in `.env` after `JOBASSIST_EMAIL_PASSWORD=`.
3. In `config.toml`, under `[email_alerts]`, set `user` to that address and `enabled = true`.

Only the inbox is read, and nothing is marked or deleted.

## Settings (`config.toml`)

| Setting | Meaning | Example default |
|---|---|---|
| `search.title_include` | A title must contain one of these (matches the start of a word) | intern, developer, ai engineer, ... |
| `search.title_exclude` | A title with any of these whole words is dropped | senior, staff, lead, ... |
| `search.locations` | Location must match one of these; jobs with no location pass | Indian cities, remote |
| `scoring.model` | Claude model used for scoring | `claude-opus-5-6` |
| `scoring.shortlist_score` | Lowest score that is shortlisted | 70 |
| `scoring.max_scored_per_day` | Most jobs scored in one run (despite the name, not per day) | 40 |
| `apply.mode` | `assisted`: you press Submit. `auto`: see below | assisted |
| `apply.auto_min_score` | Lowest score that may be submitted automatically | 85 |
| `apply.daily_limit` | Applications per day | 10 |
| `email_alerts.days_back` | How many days of alert emails to read | 2 |
| `report.email_to_self` | Also email the report to `email_alerts.user` | false |

## Daily use

Search, score and write the report:

```bash
.venv/bin/python -m jobassist run
```

Then open today's file in `reports/`. To fill the forms for shortlisted career-page jobs:

```bash
.venv/bin/python -m jobassist apply
```

| Command | What it does |
|---|---|
| `python -m jobassist run` | Collect, filter, score, report |
| `python -m jobassist apply` | Fill shortlisted career-page forms in a browser |
| `python -m jobassist applied <url>` | Record that you applied yourself |
| `python -m jobassist add <url> "<title>" --company <name>` | Add a job; paste its description, then press Ctrl-D |
| `python -m jobassist report` | Rewrite today's report |

A job is scored once. `add` cannot change a URL that is already tracked. Jobs added by hand skip the keyword filter.

## Which forms can be filled

Only jobs whose link is on `boards.greenhouse.io`, `job-boards.greenhouse.io`, `jobs.lever.co` or `jobs.ashbyhq.com`. Some companies link to their own website instead; open those from the report and apply yourself.

Dropdowns and custom questions are left for you. In `auto` mode the tool submits only if the score is high enough, there is no CAPTCHA, every required field is filled and the daily limit is not reached. Many forms have a CAPTCHA, which the tool never bypasses. A submitted application cannot be withdrawn by this tool.

## Run automatically at 8:00 (optional, macOS)

```bash
bash scripts/install_schedule.sh
```

This schedules `run` only; you still run `apply` yourself. The Mac must be on, and a run missed while asleep starts on wake. To remove it:

```bash
launchctl bootout gui/$(id -u)/com.roopchand.jobassist
```

## Privacy and cost

- `.env`, `config.toml`, your resume, the database and reports are ignored by git. Never commit them.
- Your resume text and each job description are sent to the Anthropic API. With alerts on, the tool also signs in to your mailbox.
- Each scored job is one API call. To spend less, lower `max_scored_per_day` or choose a cheaper `model`.
- Read every cover note before sending it: a model can overstate.

## Troubleshooting

| Problem | What to do |
|---|---|
| `config.toml not found` | `cp config.example.toml config.toml` |
| Report says `scoring stopped: 401` | Check the key in `.env`; fix it and run again. Unscored jobs are retried |
| `Collected 0 jobs` | Add a company or turn on email alerts |
| One source shows a timeout under Problems | Run again; other sources are not affected |
| Nothing is shortlisted | Widen `title_include` or `locations`, add companies, or lower `shortlist_score` |

## Project layout

| Path | Contents |
|---|---|
| `jobassist/__main__.py` | Commands |
| `jobassist/sources.py` | Career-page APIs and alert emails |
| `jobassist/score.py` | Keyword filter and Claude scoring |
| `jobassist/apply.py` | Form filling |
| `jobassist/db.py` | SQLite tracker (`data/jobs.db`) |
| `jobassist/report.py` | Daily report |
| `tests/` | Offline tests; nothing reaches a real employer or the real API |

## Tests

```bash
.venv/bin/python -m unittest discover -s tests
```
