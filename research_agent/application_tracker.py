"""Application tracker: tables, status rules and reports in the career database.

It records what the owner says about an application. It cannot apply, submit or contact anyone.
The one writer is change(), which asks the caller's approval gate before every write.

Usage: application_tracker.py migrate --db PATH --backup-dir DIR [--live]
"""

import argparse
import csv
import hashlib
import json
import os
import re
import sqlite3
import unicodedata
from contextlib import closing
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path

from cv_judge import KeywordJudge
from cv_match import _cell, _evaluate

STATUSES = (
    "found", "shortlisted", "drafted", "ready_for_approval", "applied",
    "interview", "offer", "rejected", "withdrawn",
)
RANK = {status: rank for rank, status in enumerate(STATUSES[:7])} | {"rejected": 7, "withdrawn": 7}
CLOSED = {"rejected", "withdrawn"}
FOLLOW_UP_DAYS = 7
REMINDER_AT = time(9, 0)

SCHEMA = f"""
BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS tracker_applications (
    job_id INTEGER PRIMARY KEY REFERENCES career_jobs(id),
    status TEXT NOT NULL CHECK (status IN ({", ".join(f"'{s}'" for s in STATUSES)})),
    match_score INTEGER,
    match_band TEXT,
    match_blocked INTEGER,
    cv_version TEXT,
    notes TEXT NOT NULL DEFAULT '',
    status_note TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    applied_at TEXT,
    next_follow_up TEXT,
    reminder_id TEXT
);
CREATE TABLE IF NOT EXISTS tracker_history (
    id INTEGER PRIMARY KEY,
    job_id INTEGER NOT NULL,
    old_status TEXT,
    new_status TEXT NOT NULL,
    note TEXT,
    changed_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS tracker_log_insert AFTER INSERT ON tracker_applications BEGIN
    INSERT INTO tracker_history (job_id, old_status, new_status, note, changed_at)
    VALUES (new.job_id, NULL, new.status, new.status_note, new.updated_at);
END;
CREATE TRIGGER IF NOT EXISTS tracker_log_status AFTER UPDATE OF status ON tracker_applications
WHEN old.status IS NOT new.status BEGIN
    INSERT INTO tracker_history (job_id, old_status, new_status, note, changed_at)
    VALUES (new.job_id, old.status, new.status, new.status_note, new.updated_at);
END;
COMMIT;
"""


class TrackerError(ValueError):
    pass


def connect(path):
    """Open an existing, already migrated database. Never creates a file or a table."""
    path = Path(path).resolve()
    if not path.is_file():
        raise TrackerError("Career database not found.")
    db = sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, timeout=10, isolation_level=None)
    db.row_factory = sqlite3.Row
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='tracker_applications'").fetchone():
        db.close()
        raise TrackerError("The tracker is not set up yet. The owner has to run the migration (see HANDOFF.md).")
    return db


def clean(value, limit=200):
    """One printable line. Ad titles come from public job boards, so treat them as untrusted."""
    text = "".join(" " if char.isspace() else char for char in ("" if value is None else str(value))
                   if char.isspace() or not unicodedata.category(char).startswith("C"))
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit - 1] + "…"


def _job(db, job_id):
    if type(job_id) is not int or not 0 < job_id < 2 ** 62:
        raise TrackerError("Use the number of a stored ad, for example 35.")
    row = db.execute("SELECT id, url, company, payload, active FROM career_jobs WHERE id=?", (job_id,)).fetchone()
    if row is None:
        raise TrackerError(f"No stored ad has the number {job_id}.")
    return row, json.loads(row["payload"])


def match_for(job, ad, cv, today):
    """Step 4 score, band and blocker flag, or unknown when there are no CV facts."""
    if cv is None:
        return None, None, None
    row = _evaluate(job["id"], job["url"], job["company"], ad, cv, KeywordJudge(), today)[0]
    return row["score"], row["band"], int(row["blocked"])


@dataclass(frozen=True)
class Change:
    job_id: int
    old_status: str | None
    status: str
    note: str
    cv_version: str
    follow_up: str | None
    new_follow_up: bool
    line: str


def plan(db, job_id, *, status=None, note=None, cv_version=None, follow_up=None, today):
    """Check one requested change and describe it in one line. Writes nothing."""
    job, ad = _job(db, job_id)
    current = db.execute("SELECT * FROM tracker_applications WHERE job_id=?", (job_id,)).fetchone()
    old = current["status"] if current else None
    note, cv_version = clean(note, 1000), clean(cv_version, 60)
    if len(note) > 200 or "…" in cv_version:
        raise TrackerError("Keep the note within 200 characters and the CV version within 60.")
    status = status or old
    if status not in STATUSES:
        raise TrackerError("Status must be one of: " + ", ".join(STATUSES) + ".")
    changed = status != old
    if not (changed or note or cv_version or follow_up):
        raise TrackerError(f"#{job_id} is already {old}; nothing to change.")
    if changed and old and (RANK[status] < RANK[old] or old in CLOSED) and not note:
        raise TrackerError(f"Going back from {old} to {status} needs a note saying why.")
    if follow_up:
        try:
            wanted = date.fromisoformat(follow_up)
        except (TypeError, ValueError):
            raise TrackerError("Give the follow-up date as YYYY-MM-DD.") from None
        if wanted <= today:
            raise TrackerError("The follow-up date must be after today.")
        if status in CLOSED:
            raise TrackerError(f"A {status} application gets no follow-up.")
        new_follow_up, next_date = True, wanted.isoformat()
    elif changed:
        new_follow_up = status == "applied"
        next_date = (today + timedelta(days=FOLLOW_UP_DAYS)).isoformat() if new_follow_up else None
    else:
        new_follow_up, next_date = False, current["next_follow_up"] if current else None
    parts = [f"status {old or 'not tracked'} -> {status}" if changed else f"status stays {status}"]
    if new_follow_up:
        parts.append(f"reminder {next_date} {REMINDER_AT:%H:%M}")
    elif current and current["next_follow_up"] and not next_date:
        parts.append("reminder removed")
    if cv_version:
        parts.append(f'CV "{cv_version}"')
    if note:
        parts.append(f'note "{note}"')
    line = (f"#{job_id} {clean(job['company'], 40)}, {clean(ad.get('title'), 60)}: " + "; ".join(parts))
    return Change(job_id, old, status, note, cv_version, next_date, new_follow_up, line)


def _write(db, change, job, ad, cv, today, now):
    db.execute("BEGIN IMMEDIATE")
    try:
        current = db.execute("SELECT * FROM tracker_applications WHERE job_id=?", (change.job_id,)).fetchone()
        if (current["status"] if current else None) != change.old_status:
            raise TrackerError("The application changed while you were deciding. Nothing was written.")
        stamp = now.isoformat(timespec="seconds")
        entry = f"{today.isoformat()}: {change.note}" if change.note else ""
        applied_at = current["applied_at"] if current else None
        if change.status == "applied" and change.old_status != "applied":
            applied_at = stamp
        elif RANK[change.status] < RANK["applied"]:
            applied_at = None
        if current is None:
            db.execute(
                """INSERT INTO tracker_applications (job_id, status, match_score, match_band, match_blocked,
                       cv_version, notes, status_note, created_at, updated_at, applied_at, next_follow_up)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (change.job_id, change.status, *match_for(job, ad, cv, today), change.cv_version or None,
                 entry, change.note or None, stamp, stamp, applied_at, change.follow_up))
        else:
            db.execute(
                """UPDATE tracker_applications SET status=?, cv_version=?, notes=?, status_note=?,
                       updated_at=?, applied_at=?, next_follow_up=? WHERE job_id=?""",
                (change.status, change.cv_version or current["cv_version"],
                 "\n".join(part for part in (current["notes"], entry) if part), change.note or None,
                 stamp, applied_at, change.follow_up, change.job_id))
            if change.status == change.old_status and change.note:
                # The status trigger only logs status changes; a note on its own is history too.
                db.execute("""INSERT INTO tracker_history (job_id, old_status, new_status, note, changed_at)
                              VALUES (?, ?, ?, ?, ?)""", (change.job_id, change.status, change.status, change.note, stamp))
        db.execute("COMMIT")
    except BaseException:
        db.execute("ROLLBACK")
        raise


def change(db, job_id, *, approve, remind, cancel, cv=None, now=None, **fields):
    """Plan, ask the owner, write, then keep the one follow-up reminder in step.

    approve(line) -> (bool, message); remind(text, iso_time, name) -> reminder id; cancel(reminder id).
    """
    now = now or datetime.now().astimezone()
    today = now.date()
    planned = plan(db, job_id, today=today, **fields)
    approved, message = approve(planned.line)
    if approved is not True:
        raise TrackerError(message or "The change needs your Allow Once. Nothing was written.")
    job, ad = _job(db, job_id)
    before = db.execute("SELECT reminder_id FROM tracker_applications WHERE job_id=?", (job_id,)).fetchone()
    _write(db, planned, job, ad, cv, today, now)
    result = {"success": True, "done": planned.line}
    stale = planned.status != planned.old_status or planned.new_follow_up
    reminder = before["reminder_id"] if before else None
    if reminder and stale:
        try:
            cancel(reminder)
        except Exception as error:  # the status is saved; say what is left over
            result["warning"] = f"The old reminder {reminder} could not be removed: {error}"
        reminder = None
    if planned.new_follow_up:
        title = f"#{job_id} {clean(job['company'], 40)}, {clean(ad.get('title'), 60)}"
        applied = db.execute("SELECT applied_at FROM tracker_applications WHERE job_id=?", (job_id,)).fetchone()[0]
        state = (f"You marked it applied on {applied[:10]}. If it is still applied, check on it."
                 if planned.status == "applied" else f"Its status was {planned.status}.")
        # The reminder time carries the local offset of that day, not today's.
        when = datetime.combine(date.fromisoformat(planned.follow_up), REMINDER_AT).astimezone()
        try:
            reminder = remind(f"Follow up on {title}. {state}", when.isoformat(), f"Follow up #{job_id}")
        except Exception as error:  # the status is saved; the follow-up date still lists it
            result["warning"] = f"The status is saved but the reminder was not created: {error}"
    db.execute("UPDATE tracker_applications SET reminder_id=? WHERE job_id=?", (reminder, job_id))
    return result


def _table(headers, rows):
    def cell(value):
        return clean("" if value is None else value, 70).replace("|", "/")
    lines = [" | ".join(headers), " | ".join("---" for _ in headers)]
    lines += [" | ".join(cell(value) for value in row) for row in rows]
    return "\n".join(f"| {line} |" for line in lines)


def _rows(db, where="", values=()):
    return db.execute(
        f"""SELECT a.*, j.company, j.url, json_extract(j.payload, '$.title') AS title
            FROM tracker_applications AS a JOIN career_jobs AS j ON j.id=a.job_id
            {where} ORDER BY a.updated_at DESC, a.job_id""", values).fetchall()


def _score(score, blocked):
    return "" if score is None else f"{score} (blocked)" if blocked else str(score)


def list_applications(db, status=None):
    if status and status not in STATUSES:
        raise TrackerError("Status must be one of: " + ", ".join(STATUSES) + ".")
    rows = _rows(db, "WHERE a.status=?", (status,)) if status else _rows(db)
    if not rows:
        return "No applications are tracked" + (f" with status {status}." if status else " yet.")
    return _table(("#", "Company", "Role", "Score", "Status", "Follow-up"),
                  [(r["job_id"], r["company"], r["title"], _score(r["match_score"], r["match_blocked"]),
                    r["status"], r["next_follow_up"]) for r in rows])


def history(db, job_id):
    _job(db, job_id)
    rows = db.execute("SELECT * FROM tracker_history WHERE job_id=? ORDER BY id", (job_id,)).fetchall()
    if not rows:
        return f"No history for #{job_id}: it is not tracked."
    return _table(("When", "From", "To", "Note"),
                  [(r["changed_at"][:16].replace("T", " "), r["old_status"] or "-", r["new_status"], r["note"])
                   for r in rows])


def follow_ups(db, today):
    rows = sorted(_rows(db, "WHERE a.next_follow_up IS NOT NULL"), key=lambda r: (r["next_follow_up"], r["job_id"]))
    if not rows:
        return "Nothing is waiting for a follow-up."
    return _table(("#", "Company", "Role", "Status", "Follow-up", "Due"),
                  [(r["job_id"], r["company"], r["title"], r["status"], r["next_follow_up"],
                    "due now" if r["next_follow_up"] <= today.isoformat() else "later") for r in rows])


def acted_on(db):
    """Ads the owner has done something with. "found" alone does not count."""
    return {job_id for (job_id,) in db.execute("SELECT job_id FROM tracker_applications WHERE status!='found'")}


def summary(db, cv, today):
    counts = dict(db.execute("SELECT status, COUNT(*) FROM tracker_applications GROUP BY status"))
    text = _table(("Status", "Count"), [(status, counts.get(status, 0)) for status in STATUSES])
    if cv is None:
        return text + "\n\nNo CV facts file, so the 60-84 ads cannot be worked out."
    acted = acted_on(db)
    open_ads, blocked_ads = [], 0
    for job in db.execute("SELECT id, url, company, payload FROM career_jobs WHERE active=1 ORDER BY id"):
        if job["id"] in acted:
            continue
        ad = json.loads(job["payload"])
        score, band, blocked = match_for(job, ad, cv, today)
        if band != "list_with_gaps":
            continue
        if blocked:
            blocked_ads += 1
        else:
            open_ads.append((job["id"], job["company"], ad.get("title"), score))
    open_ads.sort(key=lambda row: (-row[3], row[0]))
    text += "\n\nAds scoring 60-84 that you have not acted on:\n\n" + (
        _table(("#", "Company", "Role", "Score"), open_ads) if open_ads else "None.")
    if blocked_ads:
        text += f"\n\n{blocked_ads} more in this band are blocked (role type, location, date or language)."
    return text


EXPORT_COLUMNS = (
    "job_id", "company", "title", "status", "match_score", "match_band", "match_blocked", "cv_version",
    "created_at", "updated_at", "applied_at", "next_follow_up", "notes", "url",
)


def export_csv(db, folder, *, approve, now=None):
    """Ask the owner, then write a new private file; an earlier export is never overwritten."""
    folder = Path(folder)
    if not folder.is_dir():
        raise TrackerError("The workspace folder does not exist.")
    path = folder / f"applications-{now or datetime.now():%Y%m%d-%H%M%S-%f}.csv"
    rows = _rows(db)
    approved, message = approve(f"Write {len(rows)} tracked applications to {path}")
    if approved is not True:
        raise TrackerError(message or "The export needs your Allow Once. Nothing was written.")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(EXPORT_COLUMNS)
        writer.writerows([_cell(row[column]) for column in EXPORT_COLUMNS] for row in rows)
    return path


def _sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _objects(db):
    return set(db.execute("SELECT type, name, sql FROM sqlite_master"))


def migrate(path, backup_dir, *, live=False, now=None):
    """Back up, record sha256, add the tracker tables, and check nothing else changed."""
    path = Path(path).resolve()
    if not path.is_file():
        raise TrackerError("Database not found.")
    if path.name == "career.db" and not live:
        raise TrackerError("Refusing career.db without --live. Test on a copy such as career.copy.db.")
    folder = Path(backup_dir) / f"tracker-migration-{now or datetime.now():%Y%m%d-%H%M%S}"
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    backup = folder / path.name
    os.close(os.open(backup, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
    before = _sha256(path)
    with closing(sqlite3.connect(path, timeout=30, isolation_level=None)) as db:
        with closing(sqlite3.connect(backup)) as copy:
            db.backup(copy)
        record = folder / "sha256.txt"
        record.write_text(f"{before}  {path}  (before)\n{_sha256(backup)}  {backup}  (backup)\n")
        record.chmod(0o600)
        existing = _objects(db)
        db.executescript(SCHEMA)
        if not existing <= _objects(db) or db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise TrackerError(f"Check failed after migration. The backup is in {folder}.")
    with record.open("a") as output:
        output.write(f"{_sha256(path)}  {path}  (after)\n")
    return folder


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("migrate",))
    parser.add_argument("--db", required=True, type=Path)
    parser.add_argument("--backup-dir", required=True, type=Path)
    parser.add_argument("--live", action="store_true", help="allow the real career.db")
    args = parser.parse_args(argv)
    try:
        folder = migrate(args.db, args.backup_dir, live=args.live)
    except (OSError, sqlite3.Error, TrackerError) as error:
        parser.exit(2, f"{parser.prog}: {error}\n")
    print(f"Tracker tables are ready. Backup and sha256: {folder}")
    print((folder / "sha256.txt").read_text(), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
