# Roopchand-JobAssistAI

Finds jobs every morning, scores them against your resume, helps you apply, and reports daily.
How and why: [DESIGN.md](DESIGN.md).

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
1. Edit `config.toml` (your details and target companies).
2. Save your resume as `profile/resume.md` and `profile/resume.pdf`.
3. Put an `ANTHROPIC_API_KEY` from the Claude Console in `.env` (usage is billed).
4. On each portal, create daily job-alert emails for your roles. Make a Gmail app password, put it in `.env`, and set `email_alerts.enabled = true`.

## Daily use
```bash
.venv/bin/python -m jobassist run
```
```bash
.venv/bin/python -m jobassist apply
```

After applying on a portal yourself: `python -m jobassist applied <url>`.
To score a job with its full description: `python -m jobassist add <url> "<title>" --company <name>`.

## Run automatically at 8:00
```bash
bash scripts/install_schedule.sh
```
The scheduled run searches, scores and reports. `apply` is run by you, because it opens a browser and may need your answers.
The Mac must be on or asleep-then-woken; a run missed while asleep starts on wake.

## Tests
```bash
.venv/bin/python -m unittest discover -s tests
```
