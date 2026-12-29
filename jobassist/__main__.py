"""python -m jobassist run | apply | add | applied | report"""
import argparse
import sys

from . import apply, config, db as store, report, score, sources


def search_and_score(db, cfg: dict, scorer=score.claude_score) -> list[str]:
    jobs, errors = sources.collect(cfg)
    new = sum(store.add_job(db, job) for job in jobs)
    print(f"Collected {len(jobs)} jobs, {new} new.")

    resume_file = config.ROOT / cfg["candidate"]["resume_text"]
    if not resume_file.exists():
        errors.append(f"{resume_file.name} missing: nothing was scored")
        return errors

    scoring = cfg["scoring"]
    used = 0
    for job in db.execute("SELECT * FROM jobs WHERE status='new' ORDER BY id DESC").fetchall():
        if job["source"] != "manual" and not score.passes_filter(job, cfg["search"]):
            store.update(db, job["id"], status="skipped")
            continue
        if used >= scoring.get("max_scored_per_day", 40):
            break
        used += 1
        try:
            fit = scorer(job, resume_file.read_text(), scoring["model"])
        except score.Unscorable as exc:
            # A problem with this one job: set it aside so it does not block the others.
            store.update(db, job["id"], status="skipped", note=str(exc))
            errors.append(f"{job['url']}: {exc}")
            continue
        except Exception as exc:
            # Stays 'new', so it is retried next run. Stop: the next call would likely fail too.
            errors.append(f"scoring stopped: {exc}")
            break
        status = "shortlisted" if fit["score"] >= scoring["shortlist_score"] else "low"
        store.update(db, job["id"], status=status, **fit)
    return errors


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(prog="jobassist")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("run", help="search, score and write the report")
    commands.add_parser("apply", help="open and fill shortlisted career-page forms")
    commands.add_parser("report", help="rewrite today's report")
    add = commands.add_parser("add", help="add a job by hand; description is read from stdin")
    add.add_argument("url")
    add.add_argument("title")
    add.add_argument("--company", default="")
    applied = commands.add_parser("applied", help="record that you applied")
    applied.add_argument("url")
    args = parser.parse_args(argv)

    cfg = config.load()
    db = store.connect(config.ROOT / "data" / "jobs.db")
    errors: list[str] = []

    if args.command == "run":
        errors = search_and_score(db, cfg)
    elif args.command == "apply":
        resume = config.ROOT / cfg["candidate"]["resume_file"]
        if not resume.exists():
            raise SystemExit(f"Add your resume at {resume}")
        apply.run(db, cfg, str(resume))
    elif args.command == "add":
        print("Paste the job description, then press Ctrl-D:", file=sys.stderr)
        added = store.add_job(db, {"url": args.url, "source": "manual", "title": args.title,
                                   "company": args.company, "description": sys.stdin.read()})
        print("Added. It will be scored on the next run." if added else "Already known.")
        return
    elif args.command == "applied":
        row = db.execute("SELECT id FROM jobs WHERE url=?", (args.url,)).fetchone()
        if not row:
            raise SystemExit("Unknown URL.")
        store.mark_applied(db, row["id"], "submitted by you")

    text = report.build(db, errors)
    path = report.save(text, config.ROOT / "reports")
    print(f"Report: {path}")
    if args.command == "run" and cfg.get("report", {}).get("email_to_self"):
        report.send_to_self(text, cfg["report"], cfg["email_alerts"]["user"])


if __name__ == "__main__":
    main()
