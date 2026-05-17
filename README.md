# job-radar

A daily job-scraping and scoring tool for international graduates seeking Business IT, automation, or RPA roles in the Netherlands. It fetches listings from Adzuna, scores them with Google Gemini for relevance (English workplace, visa sponsorship likelihood, seniority fit), and emails a ranked HTML digest.

---

## Architecture

```
config.yaml + .env
       │
       ▼
   main.py  ──────────────────────────────────────────────────┐
       │                                                       │
       ├─► sources/adzuna.py  →  raw job list                 │
       │         (Adzuna REST API, one call per keyword)       │
       │                                                       │
       ├─► db.py  (SQLite)  →  filter already-seen jobs       │
       │                                                       │
       ├─► scoring.py  →  Gemini scores each new job          │
       │         (google-generativeai, JSON schema response)   │
       │                                                       │
       ├─► db.py  →  persist scores                           │
       │                                                       │
       └─► email_sender.py  →  HTML digest via Gmail SMTP     │
                 (Jinja2 template, grouped by tier)            │
                                                               │
                      data/jobs.db  ◄──────────────────────────┘
```

---

## Setup

### Prerequisites

- Python 3.11+
- An [Adzuna developer account](https://developer.adzuna.com/) (free)
- A [Google AI Studio API key](https://aistudio.google.com/app/apikey) (free tier available)
- A Gmail account with an [App Password](https://myaccount.google.com/apppasswords) enabled (requires 2FA)

### Steps

```bash
# 1. Clone / enter the project
cd job-radar

# 2. Create and activate a virtual environment
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure secrets
cp .env.example .env
# Edit .env and fill in all values

# 5. Review / adjust tunables
# Edit config.yaml — see Configuration section below

# 6. Run (dry run first to verify everything works)
python main.py --dry-run --limit 5

# 7. Run for real
python main.py
```

---

## Configuration

All tunables live in `config.yaml`. Secrets (API keys, passwords) stay in `.env` and are never committed.

| Field | Default | Description |
|---|---|---|
| `score_threshold` | `7` | Minimum Gemini score (0–10) for a job to appear in the digest |
| `search_keywords` | see file | Keywords sent to Adzuna one by one |
| `country` | `nl` | Adzuna country code |
| `results_per_keyword` | `20` | Max listings fetched per keyword |
| `gemini_model` | `gemini-2.0-flash` | Gemini model name |
| `gemini_prompt` | see file | Full scoring prompt — edit to adjust criteria |
| `email_subject_template` | see file | Python `.format()` string; supports `{count}` and `{date}` |

---

## CLI flags

```
python main.py [--dry-run] [--limit N]

  --dry-run   Print scored results to console instead of sending an email.
              Use this when testing or verifying API keys.

  --limit N   Only score the first N new jobs (saves API quota during testing).
```

---

## Roadmap

This is **v1** of a planned multi-version project.

- **v2 — More sources**: Add additional job boards via their ATS APIs (e.g. Greenhouse, Workday, LinkedIn) to increase coverage.
- **v3 — Automation**: Schedule daily runs via **GitHub Actions** (free, no server needed) using a workflow that runs `main.py` on a cron trigger with secrets stored in Actions secrets.
- **v4 — Production pipeline**: Migrate to an **n8n** workflow on a DigitalOcean droplet for a visual, no-code-friendly orchestration layer with retry logic and webhook triggers.
- **v5 — Tracking UI**: Add an optional **NocoDB** interface connected to the SQLite (or migrated Postgres) database so you can mark applications, add notes, and track pipeline status without touching SQL.
