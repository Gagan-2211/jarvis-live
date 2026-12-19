""""What's new": one answer, only when the owner asks.

New 60-84 matches since the last time the owner asked, applications past their follow-up date, German words
due today, and the next milestone of the most recently active project. It reads the career database, the
German database and the project notes read-only, uses no model, and writes only its own private file,
hermes_data/whatsnew/state.json (the time of the last ask).
"""

import json
import os
import sqlite3
import sys
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import application_tracker as tracker  # noqa: E402
import german_tutor  # noqa: E402
import project_mentor  # noqa: E402

FIRST_LOOK = timedelta(days=7)  # the first ask covers the last week


def _read_only(path):
    db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    return closing(db)


def state_path(home):
    return Path(home) / "whatsnew" / "state.json"


def _last_asked(home, now):
    try:
        return datetime.fromisoformat(json.loads(state_path(home).read_text(encoding="utf-8"))["last_asked"])
    except (OSError, ValueError, KeyError, TypeError):
        return now - FIRST_LOOK


def _save(home, now):
    path = state_path(home)
    path.parent.mkdir(mode=0o700, exist_ok=True)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as output:
        json.dump({"last_asked": now.isoformat(timespec="seconds")}, output)


def _when(value):
    stamp = datetime.fromisoformat(value)
    return stamp if stamp.tzinfo else stamp.astimezone()


def career_news(home, since, today):
    database = Path(home) / "career" / "career.db"
    if not database.is_file():
        return [], [], "The career database is not there."
    try:
        cv = json.loads((Path(home) / "career" / "step4" / "cv_facts.json").read_text(encoding="utf-8"))
    except OSError:
        cv = None
    with _read_only(database) as db:
        tracked = db.execute("SELECT 1 FROM sqlite_master WHERE name='tracker_applications'").fetchone()
        acted = tracker.acted_on(db) if tracked else set()
        matches = []
        for job in db.execute("SELECT id, url, company, payload, first_seen FROM career_jobs WHERE active=1"):
            if _when(job["first_seen"]) <= since or job["id"] in acted or cv is None:
                continue
            ad = json.loads(job["payload"])
            score, band, blocked = tracker.match_for(job, ad, cv, today)
            if band == "list_with_gaps" and not blocked:
                matches.append({"ad": job["id"], "company": tracker.clean(job["company"], 60),
                                "title": tracker.clean(ad.get("title"), 100),
                                "location": tracker.clean(ad.get("location"), 60), "score": score})
        overdue = [] if not tracked else [
            {"ad": r["job_id"], "company": tracker.clean(r["company"], 60), "title": tracker.clean(r["title"], 100),
             "status": r["status"], "follow_up": r["next_follow_up"]}
            for r in tracker._rows(db, "WHERE a.next_follow_up <= ?", (today.isoformat(),))]
    matches.sort(key=lambda m: (-m["score"], m["ad"]))
    return matches, overdue, None if cv else "No CV facts file, so new ads cannot be scored."


def german_due(home, today):
    database = german_tutor.db_path(home)
    if not database.is_file():
        return None
    with _read_only(database) as db:
        return len(german_tutor.due_cards(db, today))


def active_project(workspace):
    notes = [path for path in (Path(workspace) / "projects").glob("*/PROJECT.md") if not path.is_symlink()]
    if not notes:
        return None

    def touched(path):
        log = path.with_name("LOG.md")
        return max(path.stat().st_mtime, log.stat().st_mtime if log.is_file() else 0)
    latest = max(notes, key=touched)
    open_milestones = [f"M{n}: {body}" for n, done, body in project_mentor.milestones(
        latest.read_text(encoding="utf-8", errors="replace")) if not done]
    return {"project": latest.parent.name, "next": open_milestones[0] if open_milestones else "all milestones done"}


def whats_new(home, workspace, now=None):
    now = now or datetime.now().astimezone()
    today, since = now.date(), _last_asked(home, now)
    matches, overdue, note = career_news(home, since, today)
    words = german_due(home, today)
    project = active_project(workspace)
    _save(home, now)
    return {
        "since": since.isoformat(timespec="minutes"),
        "new_matches_60_84": matches or "none",
        "past_follow_up": overdue or "none",
        "german_words_due": words if words is not None else "German not started yet",
        "next_project_task": project or "no project yet",
        **({"note": note} if note else {}),
    }
