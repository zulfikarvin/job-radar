"""job-radar — daily job scraping, scoring, and digest tool."""

import argparse
import sys
from datetime import date
from pathlib import Path

import yaml
from dotenv import load_dotenv

import db
import scoring
from email_sender import send_digest
from sources.adzuna import fetch_jobs as adzuna_fetch


def load_config(path: str = "config.yaml") -> dict:
    """Load YAML configuration from disk."""
    config_path = Path(path)
    if not config_path.exists():
        sys.exit(f"[main] ERROR: config file not found at '{path}'")
    with config_path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def print_dry_run(scored_jobs: list[dict]) -> None:
    """Print scored jobs to stdout instead of emailing."""
    print("\n" + "=" * 60)
    print(f"DRY RUN — {len(scored_jobs)} job(s) passed threshold")
    print("=" * 60)
    for item in scored_jobs:
        job = item["job"]
        sr = item["score_result"]
        flags = ", ".join(sr.get("red_flags", [])) or "none"
        print(
            f"\n[{sr['score']}/10] {job['title']}\n"
            f"  Company : {job['company']}\n"
            f"  Location: {job['location']}\n"
            f"  URL     : {job['url']}\n"
            f"  Reason  : {sr['reasoning']}\n"
            f"  English : {sr['english_workplace']}  "
            f"Visa: {sr['visa_sponsorship_likely']}  "
            f"Junior: {sr['seniority_match']}\n"
            f"  Flags   : {flags}"
        )
    print("\n" + "=" * 60)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="job-radar: fetch, score, and email job matches"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print results to console instead of sending email",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        metavar="N",
        help="Cap the number of new jobs scored (useful for testing)",
    )
    args = parser.parse_args()

    # ── Load environment and config ────────────────────────────────────────
    load_dotenv()
    print("[main] Loading config ...")
    try:
        config = load_config()
    except Exception as exc:
        sys.exit(f"[main] ERROR loading config: {exc}")

    threshold: int = config.get("score_threshold", 7)

    # ── Initialise database ────────────────────────────────────────────────
    try:
        db.init_db()
    except Exception as exc:
        sys.exit(f"[main] ERROR initialising database: {exc}")

    # ── Fetch jobs ─────────────────────────────────────────────────────────
    print("\n[main] Fetching jobs from sources ...")
    try:
        all_jobs = adzuna_fetch(config)
    except EnvironmentError as exc:
        sys.exit(str(exc))
    except Exception as exc:
        sys.exit(f"[main] ERROR fetching from Adzuna: {exc}")

    print(f"[main] Fetched {len(all_jobs)} job(s) total")

    # ── Filter already-seen jobs ───────────────────────────────────────────
    new_jobs = [j for j in all_jobs if not db.is_seen(j["id"])]
    print(f"[main] {len(new_jobs)} are new (not seen before)")

    if args.limit:
        new_jobs = new_jobs[: args.limit]
        print(f"[main] --limit applied: scoring at most {args.limit} job(s)")

    if not new_jobs:
        print("[main] Nothing new to score. Exiting.")
        return

    # ── Score jobs with Gemini ─────────────────────────────────────────────
    print(f"\n[scoring] Scoring {len(new_jobs)} job(s) with Gemini ...")
    scored_all: list[dict] = []

    for i, job in enumerate(new_jobs, 1):
        print(f"  [{i}/{len(new_jobs)}] {job['title']} @ {job['company']}", end=" ", flush=True)
        try:
            sr = scoring.score_job(job, config)
        except EnvironmentError as exc:
            sys.exit(str(exc))
        except Exception as exc:
            print(f"\n[scoring] ERROR scoring job '{job['title']}': {exc}")
            sr = {
                "score": 0,
                "reasoning": f"scoring error: {exc}",
                "english_workplace": False,
                "visa_sponsorship_likely": False,
                "seniority_match": False,
                "red_flags": ["scoring error"],
            }
        print(f"→ {sr['score']}/10")
        scored_all.append({"job": job, "score_result": sr})

    # ── Mark all scored jobs as seen ───────────────────────────────────────
    for item in scored_all:
        try:
            db.mark_seen(item["job"], item["score_result"])
        except Exception as exc:
            print(f"[db] WARNING: Could not mark job as seen: {exc}")

    # ── Filter by threshold ────────────────────────────────────────────────
    passed = [
        item for item in scored_all
        if item["score_result"]["score"] >= threshold
    ]
    print(f"\n[main] {len(passed)} job(s) passed threshold (>= {threshold})")

    # ── Email or dry-run ───────────────────────────────────────────────────
    if args.dry_run:
        print_dry_run(passed)
    else:
        try:
            send_digest(passed, config)
        except EnvironmentError as exc:
            sys.exit(str(exc))
        except Exception as exc:
            sys.exit(f"[email] ERROR sending digest: {exc}")

    print("\n[main] Done.")


if __name__ == "__main__":
    main()
