# Hermes capabilities and the internship agent (2026-12-15)

Read from the CLI and live profile. "Available" does not mean exercised here.

| Need | Status in the live profile | Custom work |
| --- | --- | --- |
| Scheduled tasks | `hermes cron`, in use | None |
| Notifications | Cron delivery targets and messaging platforms (ntfy, Telegram and others), none configured; desktop notice via `notify-send` | A few lines in the job script |
| Internet research | `web` toolset enabled with the free `ddgs` search backend; not tested here | Page fetching for open-web discovery |
| Persistent tracking | `memory`, `todo`, `session_search` enabled; `kanban` present, disabled | None |
| Autonomous execution | Agent loop; `terminal`, `file`, `code_execution` disabled, approvals `manual` | Owner decision to enable |
| Background agents | `delegation` toolset present, disabled | Owner decision to enable |
| Email | Email platform plugin, `himalaya` and triage skills; no account configured | Owner credentials |

## Germany robotics internship agent

`research_agent/internship_scan.py`, run by cron job `germany-robotics-internships` daily at 09:00 (`--no-agent`, no model usage). Wrapper: `hermes_data/scripts/internship_scan.py`. It imports `career/` and the task store from `~/JARVIS` (uncommitted there), reads the public Greenhouse/Ashby boards of MicroAGI, Agile Robots, Sereact and TACTILIA, keeps student roles in Germany, stores state in `hermes_data/career/career.db` and writes `hermes_data/career/internships.md`. It notifies on new matches only and cannot apply or contact anyone.

```bash
python3 ~/JARVIS_LIVE/research_agent/internship_scan.py jobs
python3 ~/JARVIS_LIVE/research_agent/internship_scan.py show 35
cd ~/JARVIS_LIVE/research_agent && python3 -m unittest test_internship_scan
```

Not covered: companies on other boards (Personio is common in Germany), open-web discovery, application drafting from the HUD. The scheduler runs only while the gateway is up; a missed run is caught up once.
