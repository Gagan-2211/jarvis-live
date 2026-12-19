"""Phone alerts and daily batch approval over a Telegram bot.

It tells the owner about strong matches and asks for decisions on drafts. It never applies, submits or
sends anything to an employer: the most a button can do is mark a draft ready for the owner to send.

Usage: phone_alerts.py tick [--career-dir DIR] [--secrets FILE]
"""

import argparse
import fcntl
import hashlib
import json
import os
import re
import secrets as token_source
import sqlite3
import stat
import sys
import urllib.error
import urllib.request
from contextlib import closing
from datetime import datetime, time, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # the cron wrapper runs this file by path
import application_tracker as tracker  # noqa: E402
from cv_judge import KeywordJudge  # noqa: E402
from cv_match import _evaluate, write_draft  # noqa: E402

SECRETS = Path.home() / ".config/jarvis/telegram.json"
CAREER_DIR = Path.home() / "JARVIS_LIVE/hermes_data/career"
CONFIRM_MINUTES = 10
APPROVE_NOTE = "Draft approved on phone; owner sends it"
SKIP_NOTE = "Skipped on phone"
# The only statuses a phone action may set. Nothing here can reach "applied".
PHONE_STATUSES = frozenset({"found", "ready_for_approval"})
APPROVE_LABEL = "Mark ready (I'll review on laptop)"
BANDS = {"alert_and_draft": "85-100", "list_with_gaps": "60-84"}
HELP = 'I understand "pause alerts" and "resume alerts". Drafts come with buttons.'
LIMIT = 3500  # below Telegram's 4096-character message limit

STATE = """
CREATE TABLE IF NOT EXISTS seen (job_id INTEGER PRIMARY KEY, score INTEGER, action TEXT NOT NULL,
    first_seen TEXT NOT NULL, alerted_at TEXT, digested_at TEXT);
CREATE TABLE IF NOT EXISTS drafts (job_id INTEGER PRIMARY KEY, path TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT 'waiting', created_at TEXT NOT NULL, decided_at TEXT, carded_on TEXT);
CREATE TABLE IF NOT EXISTS pending (token TEXT PRIMARY KEY, kind TEXT NOT NULL, job_id INTEGER,
    line TEXT NOT NULL, expires_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, at TEXT NOT NULL, event TEXT NOT NULL);
"""


class AlertError(RuntimeError):
    pass


def load_secrets(path=SECRETS):
    """Token and chat ID from the owner's private file. Error messages never contain the file's content."""
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    except OSError:
        raise AlertError(f"Cannot open {path}. It must exist and must not be a link.") from None
    with os.fdopen(descriptor, encoding="utf-8") as file:
        info = os.fstat(file.fileno())
        if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o600:
            raise AlertError(f"{path} must be owned by you and have mode 600.")
        try:
            data = json.load(file)
        except ValueError:
            raise AlertError(f"{path} is not valid JSON.") from None
    token, chat = (data.get("token"), data.get("chat_id")) if isinstance(data, dict) else (None, None)
    if not (isinstance(token, str) and re.fullmatch(r"\d+:[\w-]{30,}", token)) or type(chat) is not int:
        raise AlertError(f'{path} needs "token" (from BotFather) and a numeric "chat_id".')
    if chat == int(token.split(":")[0]):  # Telegram refuses a bot writing to itself (403)
        raise AlertError(f'{path} has the bot\'s own ID as "chat_id". Use your own ID from your /start message.')
    return token, chat


class Telegram:
    """Bot API over HTTPS with the standard library. The token is only ever put into the request URL."""

    def __init__(self, token):
        self._token = token

    def __repr__(self):
        return "Telegram(<token hidden>)"

    def call(self, method, **params):
        request = urllib.request.Request(
            f"https://api.telegram.org/bot{self._token}/{method}", data=json.dumps(params).encode(),
            headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                body = json.load(response)
        except urllib.error.HTTPError as error:  # Telegram's own reason, such as "Forbidden: bot was blocked"
            try:
                reason = json.loads(error.read() or b"{}").get("description") or error.reason
            except (OSError, ValueError, AttributeError):
                reason = error.reason
            raise AlertError(f"Telegram {method} failed: {error.code} {redact(reason, self._token)}") from None
        except Exception as error:  # urllib errors can carry the URL, and with it the token
            raise AlertError(f"Telegram {method} failed: {redact(error, self._token)}") from None
        if not body.get("ok"):
            raise AlertError(f"Telegram {method} refused: {redact(body.get('description'), self._token)}")
        return body["result"]


def redact(value, token):
    return str(value).replace(token, "<token hidden>") if token else str(value)


DIGEST_AT = time(9, 15)


def read_settings(folder):
    """The kill switch: (enabled, digest time, problem). A missing file is off and quiet; a broken one is
    off with a one-line problem the cron job records. A bad digest_time alone falls back to 09:15."""
    path = Path(folder) / "settings.json"
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return False, DIGEST_AT, None
    except (OSError, UnicodeError) as error:
        return False, DIGEST_AT, f"cannot read {path} ({type(error).__name__})"
    try:
        data = json.loads(text)
    except ValueError:
        return False, DIGEST_AT, f"{path} is not valid JSON"
    if not isinstance(data, dict) or not isinstance(data.get("enabled"), bool):
        return False, DIGEST_AT, f'{path} needs "enabled": true or false'
    if data.get("digest") is False:  # instant 85+ alerts only; ask "what's new" for the rest
        return data["enabled"], None, None
    try:
        hour, minute = map(int, str(data.get("digest_time", "09:15")).split(":"))
        at = time(hour, minute)
    except (ValueError, TypeError):
        at = DIGEST_AT
    return data["enabled"], at, None


def open_state(folder):
    folder = Path(folder)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = folder / "alerts.db"
    os.close(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600))
    state = sqlite3.connect(path, timeout=10, isolation_level=None)
    state.row_factory = sqlite3.Row
    state.executescript(STATE)
    return state


def _get(state, key, default=None):
    row = state.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row[0] if row else default


def _set(state, key, value):
    state.execute("INSERT INTO settings VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                  (key, str(value)))


def _event(state, now, text):
    state.execute("INSERT INTO events (at, event) VALUES (?, ?)", (now.isoformat(timespec="seconds"), text))


def _never(*_):
    raise AlertError("Phone actions never create or remove reminders.")


class Bot:
    def __init__(self, api, owner, db, state, cv, drafts, now, log=print):
        self.api, self.owner, self.db, self.state, self.cv = api, owner, db, state, cv
        self.drafts, self.now, self.today, self.log = Path(drafts), now, now.date(), log

    def send(self, text, buttons=None):
        params = {"chat_id": self.owner, "text": text}
        if buttons:
            params["reply_markup"] = {"inline_keyboard": [[{"text": label, "callback_data": data}
                                                           for label, data in buttons]]}
        self.api.call("sendMessage", **params)

    # Incoming

    def _from_owner(self, update):
        if "message" in update:
            message = update["message"]
            chat = message.get("chat") or {}
            return (chat.get("type") == "private" and chat.get("id") == self.owner
                    and (message.get("from") or {}).get("id") == self.owner)
        if "callback_query" in update:
            query = update["callback_query"]
            chat = ((query.get("message") or {}).get("chat")) or {}
            return (query.get("from") or {}).get("id") == self.owner and chat.get("id") == self.owner
        return False

    def read_phone(self):
        offset = int(_get(self.state, "offset", 0))
        ignored = 0
        for update in self.api.call("getUpdates", offset=offset, timeout=0,
                                    allowed_updates=["message", "callback_query"]):
            # Move past each update first, so a failure never replays a tap.
            _set(self.state, "offset", int(update["update_id"]) + 1)
            if not self._from_owner(update):
                ignored += 1
                continue
            if "message" in update:
                self._text(" ".join(str(update["message"].get("text") or "").split()).casefold())
            else:
                query = update["callback_query"]
                self.api.call("answerCallbackQuery", callback_query_id=query["id"])
                self._button(str(query.get("data") or ""))
        if ignored:
            self.log(f"Ignored {ignored} update(s) not from the owner.")

    def paused(self):
        return _get(self.state, "paused", "0") == "1"

    def _text(self, text):
        if text == "pause alerts":
            _set(self.state, "paused", 1)
            _event(self.state, self.now, "paused from phone")
            self.send('Alerts paused. Nothing more is sent until you send "resume alerts".')
        elif text == "resume alerts":
            self._ask("resume", None, "Resume alerts and the daily digest")
        else:
            self.send(HELP)

    def _button(self, data):
        match = re.fullmatch(r"([asxc]):([\w-]{1,40})", data)
        if not match:
            return self.send("Unknown button. Nothing was written.")
        kind, value = match.groups()
        if kind in "xc":
            return self._decide(value, kind == "c")
        if self.paused():
            return self.send('Alerts are paused. Send "resume alerts" first.')
        if not value.isdigit():
            return self.send("Unknown button. Nothing was written.")
        job_id = int(value)
        if not self.state.execute("SELECT 1 FROM drafts WHERE job_id=? AND state='waiting'", (job_id,)).fetchone():
            return self.send(f"#{job_id} has no draft waiting. Nothing was written.")
        action = "approve" if kind == "a" else "skip"
        try:
            planned = tracker.plan(self.db, job_id, today=self.today, **self.fields(job_id, action))
        except tracker.TrackerError as error:
            return self.send(f"{error} Nothing was written.")
        self._ask(action, job_id, planned.line)

    def fields(self, job_id, action):
        """The tracker change a phone action asks for. Later or closed applications stay with the HUD."""
        current = self.db.execute("SELECT status, reminder_id FROM tracker_applications WHERE job_id=?",
                                  (job_id,)).fetchone()
        if current and (tracker.RANK[current["status"]] >= tracker.RANK["ready_for_approval"]
                        or current["reminder_id"]):
            raise tracker.TrackerError(f"#{job_id} is {current['status']} or has a reminder; use the HUD.")
        if action == "approve":
            status, note = "ready_for_approval", APPROVE_NOTE
        else:
            status, note = (None if current else "found"), SKIP_NOTE
        if status is not None and status not in PHONE_STATUSES:
            raise tracker.TrackerError("Phones cannot set that status.")
        return {"status": status, "note": note}

    def _supersede_stale_drafts(self):
        """Drafts whose application moved on in the HUD leave the phone, so no button is offered that must fail."""
        for (job_id,) in self.state.execute("SELECT job_id FROM drafts WHERE state='waiting'").fetchall():
            try:
                self.fields(job_id, "approve")
            except tracker.TrackerError:
                self.state.execute("UPDATE drafts SET state='superseded', decided_at=? WHERE job_id=?",
                                   (self.now.isoformat(timespec="seconds"), job_id))
                self.state.execute("UPDATE seen SET alerted_at=COALESCE(alerted_at, ?) WHERE job_id=?",
                                   (self.now.isoformat(timespec="seconds"), job_id))

    def _ask(self, kind, job_id, line):
        token = token_source.token_urlsafe(12)
        expires = self.now + timedelta(minutes=CONFIRM_MINUTES)
        self.send(f"Confirm within {CONFIRM_MINUTES} minutes:\n{line}",
                  [("Confirm once", f"c:{token}"), ("Cancel", f"x:{token}")])
        # Stored only once the question reached the phone, so a failed send leaves nothing behind.
        self.state.execute("INSERT INTO pending VALUES (?, ?, ?, ?, ?)",
                           (token, kind, job_id, line, expires.isoformat(timespec="seconds")))

    def _decide(self, token, confirmed):
        row = self.state.execute("DELETE FROM pending WHERE token=? RETURNING *", (token,)).fetchone()
        if row is None or datetime.fromisoformat(row["expires_at"]) < self.now:
            return self.send("That confirmation has expired or was used. Nothing was written.")
        if not confirmed:
            return self.send("Cancelled. Nothing was written.")
        if row["kind"] != "resume" and self.paused():
            return self.send('Alerts are paused. Send "resume alerts" first. Nothing was written.')
        if row["kind"] == "resume":
            _set(self.state, "paused", 0)
            _event(self.state, self.now, "resumed from phone")
            return self.send("Alerts resumed.")
        job_id, action = row["job_id"], row["kind"]
        if not self.state.execute("SELECT 1 FROM drafts WHERE job_id=? AND state='waiting'", (job_id,)).fetchone():
            return self.send(f"#{job_id} has no draft waiting. Nothing was written.")
        try:
            # Same writer and rules as the HUD. The tap is the Allow Once for exactly the line shown.
            result = tracker.change(
                self.db, job_id, approve=lambda line: (line == row["line"], "The application changed since you "
                                                       "were asked. Nothing was written."),
                cancel=_never, cv=self.cv, now=self.now, **self.fields(job_id, action))
        except tracker.TrackerError as error:
            return self.send(f"{error} Nothing was written.")
        self.state.execute("UPDATE drafts SET state=?, decided_at=? WHERE job_id=?",
                           ("approved" if action == "approve" else "skipped",
                            self.now.isoformat(timespec="seconds"), job_id))
        done = f"Done: {result['done']}"
        if action == "approve":
            done += "\nSend it yourself when ready. JARVIS does not send applications."
        self.send(done)

    # Outgoing

    def rescore_if_cv_changed(self, cv_hash):
        """New CV facts can change scores and blockers: forget the ads never reported, so they are scored again."""
        old = _get(self.state, "cv_hash")
        if old is not None and old != cv_hash:
            forget = [job_id for (job_id,) in self.state.execute(
                "SELECT job_id FROM seen WHERE alerted_at IS NULL AND digested_at IS NULL")]
            for job_id in forget:
                draft = self.state.execute("SELECT path FROM drafts WHERE job_id=? AND state='waiting'",
                                           (job_id,)).fetchone()
                if draft:  # its alert never went out; a new draft is written if it still scores 85+
                    Path(draft[0]).unlink(missing_ok=True)
                    self.state.execute("DELETE FROM drafts WHERE job_id=?", (job_id,))
                self.state.execute("DELETE FROM seen WHERE job_id=?", (job_id,))
            _event(self.state, self.now, f"CV facts changed; {len(forget)} unreported ads will be scored again")
        _set(self.state, "cv_hash", cv_hash)

    def score_new_ads(self):
        known = {job_id for (job_id,) in self.state.execute("SELECT job_id FROM seen")}
        for job in self.db.execute("SELECT id, url, company, payload FROM career_jobs WHERE active=1 ORDER BY id"):
            if job["id"] in known:
                continue
            try:
                row, _, evidence, _ = _evaluate(job["id"], job["url"], job["company"], json.loads(job["payload"]),
                                                self.cv, KeywordJudge(), self.today)
            except Exception as error:  # one broken ad must not stop every later alert
                self.log(f"Could not score #{job['id']}: {type(error).__name__}")
                self.state.execute("INSERT INTO seen (job_id, action, first_seen) VALUES (?, 'error', ?)",
                                   (job["id"], self.now.isoformat(timespec="seconds")))
                continue
            self.state.execute("INSERT INTO seen (job_id, score, action, first_seen) VALUES (?, ?, ?, ?)",
                               (job["id"], row["score"], row["action"], self.now.isoformat(timespec="seconds")))
            self._remember_card(row)
            if row["action"] == "alert_and_draft":
                path = self.drafts / f"{job['id']}.md"
                if not path.exists():
                    self.drafts.mkdir(mode=0o700, parents=True, exist_ok=True)
                    write_draft(path, evidence, self.cv["lines"])
                self.state.execute("INSERT OR IGNORE INTO drafts (job_id, path, created_at) VALUES (?, ?, ?)",
                                   (job["id"], str(path), self.now.isoformat(timespec="seconds")))

    def _remember_card(self, row):
        """Keep only the phone-safe fields; the card text is rebuilt from these, never from CV data."""
        gaps = [g for field in ("missing_skills", "partly_skills") for g in row[field].split("; ") if g][:3]
        card = {key: row[key] for key in ("id", "company", "title", "location", "score", "action")} | {"gaps": gaps}
        _set(self.state, f"card:{row['id']}", json.dumps(card))

    def card(self, job_id):
        card = json.loads(_get(self.state, f"card:{job_id}"))
        clean = tracker.clean
        return (f"#{card['id']} {clean(card['company'], 60)}\n{clean(card['title'], 100)}\n"
                f"{clean(card['location'], 60) or 'Location not stated'}\n"
                f"Match {card['score']} ({BANDS.get(card['action'], card['action'])})\n"
                f"Gaps: {', '.join(clean(g, 40) for g in card['gaps']) or 'none found'}")

    def send_alerts(self):
        self._supersede_stale_drafts()
        for (job_id,) in self.state.execute(
                "SELECT job_id FROM seen WHERE action='alert_and_draft' AND alerted_at IS NULL "
                "AND score >= 85 ORDER BY job_id").fetchall():
            self.send("New strong match. A draft is saved on the laptop for your review.\n\n" + self.card(job_id),
                      [(APPROVE_LABEL, f"a:{job_id}"), ("Skip", f"s:{job_id}")])
            self.state.execute("UPDATE seen SET alerted_at=? WHERE job_id=?",
                               (self.now.isoformat(timespec="seconds"), job_id))
            # The alert already carries the buttons, so no second card for it today.
            self.state.execute("UPDATE drafts SET carded_on=? WHERE job_id=?", (self.today.isoformat(), job_id))

    def send_digest(self, at):
        if at is None or self.now.time() < at:
            return
        if _get(self.state, "digest_date") != self.today.isoformat():
            self._digest()
        self._draft_cards()

    def _digest(self):
        unreported = [job_id for (job_id,) in self.state.execute(
            "SELECT job_id FROM seen WHERE action='list_with_gaps' AND digested_at IS NULL "
            "AND score BETWEEN 60 AND 84 ORDER BY score DESC, job_id")]
        acted = tracker.acted_on(self.db)  # the same rule as the tracker's summary
        new = [job_id for job_id in unreported if job_id not in acted]
        due = [r for r in tracker._rows(self.db, "WHERE a.next_follow_up <= ?", (self.today.isoformat(),))]
        waiting = [job_id for (job_id,) in self.state.execute(
            "SELECT job_id FROM drafts WHERE state='waiting' ORDER BY job_id")]
        clean = tracker.clean
        parts = [f"Daily digest {self.today.isoformat()}", f"New ads scoring 60-84: {len(new) or 'none'}"]
        parts += [self.card(job_id) for job_id in new]
        parts.append(f"Waiting for a follow-up: {len(due) or 'none'}")
        parts += [f"#{r['job_id']} {clean(r['company'], 60)}, {clean(r['title'], 100)}: {r['status']}, "
                  f"follow up {r['next_follow_up']}" for r in due]
        parts.append(f"Drafts waiting for your review: {len(waiting) or 'none'}")
        message = ""
        for part in parts:
            if message and len(message) + len(part) + 2 > LIMIT:
                self.send(message)
                message = ""
            message = f"{message}\n\n{part}" if message else part
        self.send(message)
        # shortcut: a digest longer than one message is resent whole if a later part fails; it is one
        # message on today's data, so split the record per part only if digests grow that long.
        # Acted-on ads are settled too, so they never turn up in a later digest.
        self.state.executemany("UPDATE seen SET digested_at=? WHERE job_id=?",
                               [(self.now.isoformat(timespec="seconds"), job_id) for job_id in unreported])
        _set(self.state, "digest_date", self.today.isoformat())

    def _draft_cards(self):
        """One card a day per waiting draft, each recorded as it is sent, so a failure resends only the rest."""
        for (job_id,) in self.state.execute(
                "SELECT job_id FROM drafts WHERE state='waiting' AND carded_on IS NOT ? ORDER BY job_id",
                (self.today.isoformat(),)).fetchall():
            self.send("Draft waiting for review:\n\n" + self.card(job_id),
                      [(APPROVE_LABEL, f"a:{job_id}"), ("Skip", f"s:{job_id}")])
            self.state.execute("UPDATE drafts SET carded_on=? WHERE job_id=?", (self.today.isoformat(), job_id))


def tick(api_factory, *, career_dir=CAREER_DIR, secrets_path=SECRETS, now=None, log=print):
    """Read the phone, then send what is due. Does nothing at all while settings.json says off."""
    career_dir = Path(career_dir)
    folder = career_dir / "step6"
    enabled, digest_at, problem = read_settings(folder)
    if problem:  # one line a minute in the cron run record until the file is fixed
        log(f"Phone alerts are OFF: {problem}. Fix the file or set \"enabled\": false.")
        return
    if not enabled:  # silent: cron records any output, and this runs every minute
        return
    token, owner = load_secrets(secrets_path)
    try:
        with open(folder / "tick.lock", "a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:  # the previous minute's tick is still running
                return
            raw = (career_dir / "step4" / "cv_facts.json").read_bytes()
            cv = json.loads(raw)
            with closing(open_state(folder)) as state, closing(tracker.connect(career_dir / "career.db")) as db:
                bot = Bot(api_factory(token), owner, db, state, cv, folder / "drafts",
                          now or datetime.now().astimezone(), log)
                bot.read_phone()
                if bot.paused():
                    return
                bot.rescore_if_cv_changed(hashlib.sha256(raw).hexdigest())
                bot.score_new_ads()
                bot.send_alerts()
                bot.send_digest(digest_at)
    except Exception as error:  # last line of defence: nothing printed may carry the token
        raise AlertError(redact(error, token)) from None


def main(argv=None, api_factory=Telegram):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("tick",))
    parser.add_argument("--career-dir", type=Path, default=CAREER_DIR)
    parser.add_argument("--secrets", type=Path, default=SECRETS)
    args = parser.parse_args(argv)
    try:
        tick(api_factory, career_dir=args.career_dir, secrets_path=args.secrets)
    except (AlertError, tracker.TrackerError) as error:
        # One line on stdout: the cron run record keeps it, so a failed send is never silent.
        print("Phone alerts failed: " + " ".join(str(error).split()))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
