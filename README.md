# garmin-health-mcp

A local MCP server that syncs your Garmin Connect health data into a SQLite database and exposes it to Claude (or any MCP client).

## What it tracks

- Daily summary (steps, calories, distance, floors)
- Heart rate (resting, min, max)
- Sleep (score, duration, deep/light/REM/awake stages)
- Stress (avg, max, duration buckets)
- Body composition (weight, BMI, body fat)
- SpO2, HRV, Body Battery, Respiration
- Activities / workouts

## Requirements

- Python 3.11+
- A Garmin Connect account

## Setup

```bash
# 1. Clone and install
git clone https://github.com/YOUR_USERNAME/garmin-health-mcp
cd garmin-health-mcp
python3 -m venv .venv
source .venv/bin/activate
pip install -e .

# 2. Login to Garmin (creates a local token — only needed once)
python login_setup.py

# 3. Add to Claude Code (~/.claude/settings.json)
```

```json
{
  "mcpServers": {
    "garmin-health": {
      "command": "/path/to/garmin-health-mcp/.venv/bin/python",
      "args": ["/path/to/garmin-health-mcp/server.py"],
      "env": {
        "GARMIN_EMAIL": "your@email.com",
        "GARMIN_PASSWORD": "yourpassword"
      }
    }
  }
}
```

## Usage

Once connected, ask Claude things like:

- "Sync my Garmin data for the last 30 days"
- "What's my stress trend this month?"
- "How has my sleep score changed recently?"
- "Show my resting heart rate over the past week"

## Files

| File | Purpose |
|---|---|
| `server.py` | MCP server — exposes tools to Claude |
| `sync.py` | Pulls data from Garmin Connect API |
| `db.py` | SQLite read/write layer |
| `login_setup.py` | Interactive login to generate auth token |
| `setup.sh` | Guided first-time setup script |

## Sensitive files (never committed)

- `.env` — Garmin credentials
- `.garmin_tokens/` — Auth session token
- `garmin_health.db` — Your personal health data
