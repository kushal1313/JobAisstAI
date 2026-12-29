# Roopchand-JobAssistAI: design

## 1. Goal
Every morning: find new jobs, score them against the resume, apply to the good ones, record everything, and send a daily report.

## 2. The constraint that shapes the design
Job portals do not offer students an API for applying, and several forbid bots.

| Portal | What their rules say (checked 29 Dec 2026) | What this tool does |
|---|---|---|
| LinkedIn | Unauthorised automation breaks the User Agreement; accounts can be restricted temporarily or permanently ([help page](https://www.linkedin.com/help/linkedin/answer/a1341387)) | Reads job-alert emails; you apply yourself from the link |
| Naukri | Terms prohibit automated crawling and scraping ([terms](https://www.naukri.com/termsconditions)) | Same |
| Instahyre | Automation clause not verified | Same, until you have read their terms |
| Internshala, Wellfound, Cutshort, Hirist, Unstop, Foundit, Indeed | Not verified | Same |
| Company career pages on Greenhouse, Lever, Ashby | Publish job lists through public APIs | Fetch, score, pre-fill the form, optionally submit |

A banned LinkedIn or Naukri account during final-year hiring is a bigger loss than the time saved, so the tool never logs in to a portal. It also never solves CAPTCHAs or hides that it is automated.

## 3. Pipeline

```
 Job alert emails (all portals) ─┐
 Career-page APIs ───────────────┼─> Dedupe ─> Keyword filter ─> Claude score ─> Queue
 Jobs you paste in ──────────────┘   (SQLite)      (free)         (0-100)          │
                                                                                   v
                                         Daily report <── Tracker <── Apply (assisted or auto)
```

| Stage | How | File |
|---|---|---|
| Collect | Public ATS APIs; IMAP read of alert emails; `add` command | `jobassist/sources.py` |
| Store and dedupe | SQLite, unique on job URL | `jobassist/db.py` |
| Filter | Title and location rules, so no money is spent on obvious misses | `jobassist/score.py` |
| Score | Claude returns score, matched skills, gaps, verdict and a cover note as structured output | `jobassist/score.py` |
| Apply | Playwright opens the form in a visible browser and fills it | `jobassist/apply.py` |
| Report | Markdown file, optionally emailed to yourself | `jobassist/report.py` |
| Schedule | macOS `launchd`, 8:00 every day | `scripts/install_schedule.sh` |

## 4. Apply modes
- **assisted** (default): the form is filled, you check it and press Submit, then confirm in the terminal.
- **auto** (career pages only): submits only if the score is at or above `auto_min_score`, no CAPTCHA is present, every required field is filled, and the daily limit is not reached. Anything else waits for you. A submitted application cannot be withdrawn by this tool, so run `assisted` for the first week.

**What to expect from auto:** on 29 Dec 2026, one sample form each on Greenhouse (GitLab), Lever (demo board) and Ashby all carried a CAPTCHA element. The tool never bypasses a CAPTCHA, so on forms like these it fills what it can and hands over to you. Treat this as an assisted-apply tool.

Portal jobs always go to "apply yourself", sorted by score, with the cover note ready to paste.

## 5. Truthfulness
The scoring prompt tells Claude to use only facts from your resume. Read cover notes before sending: a model can still overstate.

## 6. Cost and privacy
- Default model is `claude-opus-5-6` ($4 input / $20 output per million tokens). As a rough estimate, one job costs a few US cents, so 30 jobs a day is about US$1. `claude-haiku-5-5` ($0.10 / $0.50) is far cheaper; change `model` in `config.toml`.
- Your resume and job text are sent to the Anthropic API. Your data otherwise stays in this folder.
- `.env`, `config.toml`, the resume and the database are listed in `.gitignore`.

## 7. Roadmap
| Week | Work |
|---|---|
| 1 | Fill in resume and config, create job alerts on each portal, run daily in assisted mode |
| 2 | Tune keywords and thresholds using what was scored too high or too low |
| 3 | Add more target companies |
| 4 | Track replies and interviews, and see which sources actually produce callbacks |

Later ideas: per-job resume variants, interview-question preparation from the job description, a small web dashboard.

## 8. Limits of this version
- Alert emails carry a title and link, not the full description, so those scores are rough. `add` takes a full description, but only for a URL that is not already tracked.
- Form filling is tested on mock forms. On live pages only field detection was checked, on one form per system; nothing was filled or submitted. Dropdowns and custom questions are left for you.
- Automated tests score against a local stand-in, not the live Claude API.
