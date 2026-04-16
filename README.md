# Leslie Job Monitor

Monitors JSearch (LinkedIn, Indeed, Glassdoor + 25 boards) daily for restaurant
and retail job postings near Santa Monica, CA. Results are sorted by best pay
and pushed to the #leslie Discord channel.

## Setup

### 1. Create a new GitHub repo
Push these files to a new repo (e.g. `leslie-job-monitor`).

### 2. Deploy to Railway
- Go to railway.app → New Project → Deploy from GitHub repo
- Select your new repo

### 3. Add environment variables in Railway
| Variable | Value |
|---|---|
| `JSEARCH_API_KEY` | Your RapidAPI JSearch key (same as sales monitor) |
| `LESLIE_DISCORD_WEBHOOK` | The #leslie webhook URL |

### 4. Deploy
Railway will auto-deploy. The monitor runs once daily and restarts automatically.

## What it searches
- Server / waitress / waiter
- Barista / cafe / coffee shop
- Host / hostess
- Line cook / prep cook
- Bartender
- Busser / food runner
- Retail sales associate
- Cashier (part-time)
- Store associate

All searches are scoped to ~10 miles from Santa Monica, CA.

## Discord output
Each day's results are posted to #leslie sorted highest-to-lowest pay.
Duplicate postings (same company + title) are filtered across runs.
