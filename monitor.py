import os
import json
import time
import requests
from datetime import datetime

# ── Config ────────────────────────────────────────────────────────────────────
JSEARCH_API_KEY        = (os.environ.get("JSEARCH_API_KEY") or "").strip()
LESLIE_DISCORD_WEBHOOK = (os.environ.get("LESLIE_DISCORD_WEBHOOK") or "").strip()
DEDUP_FILE             = "seen_jobs.json"
RUN_INTERVAL_HOURS     = 24

# ── Search queries ─────────────────────────────────────────────────────────────
# Restaurant/food service + retail in Santa Monica, CA
SEARCH_QUERIES = [
    "server waitress waiter restaurant Santa Monica CA",
    "barista cafe coffee shop Santa Monica CA",
    "host hostess restaurant Santa Monica CA",
    "line cook prep cook kitchen Santa Monica CA",
    "bartender bar Santa Monica CA",
    "busser food runner Santa Monica CA",
    "retail sales associate store Santa Monica CA",
    "cashier part time Santa Monica CA",
    "store associate retail Santa Monica CA",
]

# ── Deduplication ─────────────────────────────────────────────────────────────
def load_seen():
    if os.path.exists(DEDUP_FILE):
        with open(DEDUP_FILE, "r") as f:
            return set(json.load(f))
    return set()

def save_seen(seen):
    with open(DEDUP_FILE, "w") as f:
        json.dump(list(seen), f)

def make_key(job):
    company = (job.get("employer_name") or "").lower().strip()
    title   = (job.get("job_title") or "").lower().strip()
    return f"{company}|{title}"

# ── JSearch API ───────────────────────────────────────────────────────────────
def fetch_jobs(query):
    url = "https://jsearch.p.rapidapi.com/search"
    headers = {
        "X-RapidAPI-Key":  JSEARCH_API_KEY,
        "X-RapidAPI-Host": "jsearch.p.rapidapi.com"
    }
    params = {
        "query":            query,
        "num_results":      10,
        "date_posted":      "today",
        "employment_types": "FULLTIME,PARTTIME",
        "radius":           10,   # 10 miles from Santa Monica
    }
    resp = requests.get(url, headers=headers, params=params, timeout=15)
    resp.raise_for_status()
    return resp.json().get("data", [])

# ── Salary helpers ────────────────────────────────────────────────────────────
def extract_salary_sort_value(job):
    """Return a numeric value for sorting — higher is better."""
    max_sal = job.get("job_max_salary")
    min_sal = job.get("job_min_salary")
    period  = (job.get("job_salary_period") or "").upper()

    val = float(max_sal or min_sal or 0)

    # Normalise hourly → annual for fair comparison
    if period == "HOUR":
        val = val * 40 * 52
    elif period == "WEEK":
        val = val * 52
    elif period == "MONTH":
        val = val * 12

    return val

def format_salary(job):
    min_sal = job.get("job_min_salary")
    max_sal = job.get("job_max_salary")
    period  = (job.get("job_salary_period") or "").lower()

    period_label = {"hour": "hr", "week": "wk", "month": "mo", "year": "yr"}.get(period, period)

    if min_sal and max_sal:
        return f"${min_sal:.0f}–${max_sal:.0f}/{period_label}" if period_label else f"${min_sal:.0f}–${max_sal:.0f}"
    elif max_sal:
        return f"Up to ${max_sal:.0f}/{period_label}" if period_label else f"Up to ${max_sal:.0f}"
    elif min_sal:
        return f"From ${min_sal:.0f}/{period_label}" if period_label else f"From ${min_sal:.0f}"
    return None  # No pay info

# ── Discord formatting ────────────────────────────────────────────────────────
def format_job_embed(job):
    title       = job.get("job_title", "Unknown Title")
    company     = job.get("employer_name", "Unknown Company")
    city        = job.get("job_city") or "Santa Monica"
    state       = job.get("job_state") or "CA"
    salary      = format_salary(job)
    emp_type    = (job.get("job_employment_type") or "").upper()
    apply_link  = job.get("job_apply_link", "")
    posted_raw  = job.get("job_posted_at_datetime_utc", "")
    posted      = posted_raw[:10] if posted_raw else "Today"

    type_icon = {"PARTTIME": "⏰ Part-time", "FULLTIME": "🕐 Full-time"}.get(emp_type, "")

    lines = [f"**{title}** @ {company}"]

    meta = [f"📍 {city}, {state}"]
    if salary:
        meta.append(f"💰 {salary}")
    lines.append("  |  ".join(meta))

    if type_icon:
        lines.append(type_icon)

    if apply_link:
        lines.append(f"🔗 [Apply Here]({apply_link})")

    lines.append(f"*Posted: {posted}*")

    return "\n".join(lines)

def send_to_discord(jobs):
    if not jobs:
        print("  No new jobs — nothing to send to Discord.")
        return

    # Header message
    header = (
        f"👋 **Leslie's Job Alerts — {datetime.now().strftime('%A, %B %d')}**\n"
        f"*{len(jobs)} new posting(s) near Santa Monica, CA — sorted by best pay*\n"
        f"{'─' * 36}"
    )
    requests.post(LESLIE_DISCORD_WEBHOOK, json={"content": header})
    time.sleep(0.5)

    for job in jobs:
        msg = format_job_embed(job)
        resp = requests.post(LESLIE_DISCORD_WEBHOOK, json={"content": msg})
        if resp.status_code not in (200, 204):
            print(f"  Discord error {resp.status_code}: {resp.text}")
        time.sleep(0.4)

    # Footer
    footer = "─" * 36
    requests.post(LESLIE_DISCORD_WEBHOOK, json={"content": footer})

# ── Main run loop ─────────────────────────────────────────────────────────────
def run_once():
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Running Leslie job monitor...")
    seen     = load_seen()
    new_jobs = []

    for query in SEARCH_QUERIES:
        print(f"  → Searching: {query}")
        try:
            jobs = fetch_jobs(query)
            for job in jobs:
                key = make_key(job)
                if key not in seen:
                    new_jobs.append(job)
                    seen.add(key)
            time.sleep(1.2)  # be polite to the API
        except Exception as e:
            print(f"  ✗ Error on '{query}': {e}")

    # Sort by best pay first
    new_jobs.sort(key=extract_salary_sort_value, reverse=True)

    print(f"  → {len(new_jobs)} new unique posting(s) found.")
    send_to_discord(new_jobs)
    save_seen(seen)
    print(f"  ✓ Done. Sleeping {RUN_INTERVAL_HOURS}h until next run.\n")

if __name__ == "__main__":
    while True:
        run_once()
        time.sleep(RUN_INTERVAL_HOURS * 3600)
