"""Fetches job listings from the Adzuna API."""

import os
import time
from typing import Any

import requests


ADZUNA_BASE_URL = "https://api.adzuna.com/v1/api/jobs/{country}/search/1"


def fetch_jobs(config: dict[str, Any]) -> list[dict[str, Any]]:
    """Fetch jobs from Adzuna for every keyword in config, dedupe by job id.

    Returns a list of job dicts with keys:
    id, title, company, location, url, description, posted_date, source.
    """
    app_id = os.environ.get("ADZUNA_APP_ID", "")
    app_key = os.environ.get("ADZUNA_APP_KEY", "")
    if not app_id or not app_key:
        raise EnvironmentError(
            "[adzuna] ADZUNA_APP_ID and ADZUNA_APP_KEY must be set in your .env"
        )

    country: str = config.get("country", "nl")
    results_per_keyword: int = config.get("results_per_keyword", 20)
    keywords: list[str] = config.get("search_keywords", [])

    url_template = ADZUNA_BASE_URL.format(country=country)
    seen_ids: set[str] = set()
    jobs: list[dict[str, Any]] = []

    for keyword in keywords:
        print(f"[adzuna] Searching: '{keyword}' ...")
        params = {
            "app_id": app_id,
            "app_key": app_key,
            "results_per_page": results_per_keyword,
            "what": keyword,
            "content-type": "application/json",
        }

        try:
            response = requests.get(url_template, params=params, timeout=15)
            response.raise_for_status()
            data = response.json()
        except requests.RequestException as exc:
            print(f"[adzuna] WARNING: Request failed for '{keyword}': {exc}")
            continue

        results = data.get("results", [])
        added = 0
        for item in results:
            job_id = str(item.get("id", ""))
            if not job_id or job_id in seen_ids:
                continue
            seen_ids.add(job_id)

            location_parts = item.get("location", {}).get("display_name", "")
            company_name = item.get("company", {}).get("display_name", "Unknown")
            description = item.get("description", "")

            jobs.append(
                {
                    "id": job_id,
                    "title": item.get("title", ""),
                    "company": company_name,
                    "location": location_parts,
                    "url": item.get("redirect_url", ""),
                    "description": description,
                    "posted_date": item.get("created", ""),
                    "source": "adzuna",
                }
            )
            added += 1

        print(f"[adzuna]   → {added} unique jobs added (keyword: '{keyword}')")
        # Polite delay between keyword calls to avoid rate-limiting
        time.sleep(0.5)

    print(f"[adzuna] Total unique jobs fetched: {len(jobs)}")
    return jobs
