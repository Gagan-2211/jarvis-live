"""Offline tests for phone_alerts.py. Telegram is replaced by FakeTelegram; nothing touches the network."""

import contextlib
import io
import json
import os
import socket
import sqlite3
import tempfile
import unittest
import urllib.error
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import application_tracker as tracker
import phone_alerts as alerts
from test_cv_match import CV, ad

OWNER, STRANGER = 111222333, 999888777
TOKEN = "123456789:AAHfakeTOKENfakeTOKENfakeTOKEN12345"
NOW = datetime(2026, 12, 21, 9, 30, tzinfo=timezone.utc)
PHONE, EMAIL, STREET = "+49 170 5550123", "owner.private@example.org", "Beispielweg 7, 12345 Teststadt"
PRIVATE_CV = dict(CV, lines=CV["lines"] + [{"id": "contact-1", "section": "contact",
                                            "text": f"{PHONE} | {EMAIL} | {STREET}"}])
ADS = [  # id, company, ad, active
    (1, "Strong GmbH", ad("Requirements:\n- Python", title="Robotics Intern"), 1),        # 100 -> alert
    (2, "Middle AG", ad("Requirements:\n- Python\n- Git", title="Vision Intern"), 1),     # 75 -> digest
    (3, "Weak KG", ad("Requirements:\n- Rust\n- Haskell\n- Erlang", title="Low Intern"), 1),  # 0 -> never
    (4, "Closed SE", ad("Requirements:\n- Python", title="Old Intern"), 0),              # inactive
]


class FakeTelegram:
    """Records every call. Has no network code at all."""

    def __init__(self, fail=None):
        self.calls, self.updates, self.fail, self.next_id = [], [], fail, 1

    def call(self, method, **params):
        self.calls.append((method, params))
        if self.fail and method == self.fail:
            raise alerts.AlertError("fake send failure")
        if method == "getUpdates":
            return [u for u in self.updates if u["update_id"] >= params["offset"]]
        return {"message_id": len(self.calls)} if method == "sendMessage" else True

    def sent(self):
        return [params for method, params in self.calls if method == "sendMessage"]

    def texts(self):
        return [params["text"] for params in self.sent()]

    def buttons(self, label):
        return [button["callback_data"] for params in self.sent()
                for row in params.get("reply_markup", {}).get("inline_keyboard", []) for button in row
                if button["text"] == label]

    def _add(self, kind, body):
        self.updates.append({"update_id": self.next_id, kind: body})
        self.next_id += 1

    def text(self, text, sender=OWNER, chat=OWNER, chat_type="private"):
        self._add("message", {"text": text, "from": {"id": sender}, "chat": {"id": chat, "type": chat_type}})

    def tap(self, data, sender=OWNER, chat=OWNER):
        self._add("callback_query", {"id": f"q{self.next_id}", "data": data, "from": {"id": sender},
                                     "message": {"chat": {"id": chat, "type": "private"}}})


def make_career(folder, enabled=True):
    career = Path(folder) / "career"
    (career / "step4").mkdir(parents=True)
    (career / "step6").mkdir(mode=0o700)
    (career / "step4" / "cv_facts.json").write_text(json.dumps(PRIVATE_CV))
    path = career / "career.db"
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE career_jobs (id INTEGER PRIMARY KEY, url TEXT, company TEXT, payload TEXT, active INTEGER)")
        db.executemany("INSERT INTO career_jobs VALUES (?, ?, ?, ?, ?)",
                       [(i, f"https://example.com/{i}", c, json.dumps(a), active) for i, c, a, active in ADS])
    tracker.migrate(path, Path(folder) / "backups", live=True)
    (career / "step6" / "settings.json").write_text(json.dumps({"enabled": enabled, "digest_time": "09:15"}))
    secrets = Path(folder) / "telegram.json"
    secrets.write_text(json.dumps({"token": TOKEN, "chat_id": OWNER}))
    secrets.chmod(0o600)
    return career, secrets


class Case(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.career, self.secrets = make_career(self.folder)
        self.fake, self.log = FakeTelegram(), []
        # Any real socket use fails the test.
        patcher = mock.patch.object(socket, "socket", side_effect=AssertionError("network used"))
        patcher.start()
        self.addCleanup(patcher.stop)

    def tick(self, now=NOW, fake=None):
        alerts.tick(lambda token: fake or self.fake, career_dir=self.career, secrets_path=self.secrets,
                    now=now, log=self.log.append)

    def status(self, job_id):
        with closing(tracker.connect(self.career / "career.db")) as db:
            row = db.execute("SELECT status FROM tracker_applications WHERE job_id=?", (job_id,)).fetchone()
            return row[0] if row else None

    def history(self, job_id):
        with closing(tracker.connect(self.career / "career.db")) as db:
            return [tuple(r) for r in db.execute(
                "SELECT old_status, new_status, note FROM tracker_history WHERE job_id=? ORDER BY id", (job_id,))]

    def all_outgoing(self):
        return json.dumps([params for _, params in self.fake.calls], ensure_ascii=False)


class RulesTest(Case):
    def test_alert_digest_and_never_below_60(self):
        self.tick()
        texts = self.fake.texts()
        alert = [t for t in texts if t.startswith("New strong match")]
        self.assertEqual(len(alert), 1)
        self.assertIn("#1 Strong GmbH", alert[0])
        self.assertIn("Match 100 (85-100)", alert[0])
        digest = [t for t in texts if t.startswith("Daily digest")]
        self.assertEqual(len(digest), 1)
        self.assertIn("#2 Middle AG", digest[0])
        self.assertIn("Gaps: Git", digest[0])
        self.assertNotIn("#2", alert[0])
        outgoing = self.all_outgoing()
        for absent in ("Weak KG", "Low Intern", "#3", "Closed SE", "Old Intern"):
            self.assertNotIn(absent, outgoing)
        self.assertTrue((self.career / "step6" / "drafts" / "1.md").exists())
        self.assertFalse((self.career / "step6" / "drafts" / "2.md").exists())
        self.assertEqual(self.log, [])  # cron delivers any output, so a normal tick prints nothing

    def test_no_repeat_and_digest_once_a_day(self):
        self.tick()
        count = len(self.fake.sent())
        self.tick(NOW + timedelta(minutes=1))
        self.assertEqual(len(self.fake.sent()), count)
        self.tick(NOW + timedelta(days=1))
        new_digest = [t for t in self.fake.texts()[count:] if t.startswith("Daily digest")]
        self.assertEqual(len(new_digest), 1)
        self.assertIn("New ads scoring 60-84: none", new_digest[0])
        self.assertIn("Drafts waiting for your review: 1", new_digest[0])

    def test_digest_waits_for_its_time(self):
        self.tick(NOW.replace(hour=9, minute=5))
        self.assertFalse([t for t in self.fake.texts() if t.startswith("Daily digest")])
        self.assertTrue([t for t in self.fake.texts() if t.startswith("New strong match")])

    def test_failed_send_is_retried(self):
        with self.assertRaises(alerts.AlertError):
            self.tick(fake=FakeTelegram(fail="sendMessage"))
        self.tick()
        self.assertEqual(len([t for t in self.fake.texts() if t.startswith("New strong match")]), 1)


class StrangerTest(Case):
    def test_strangers_are_ignored(self):
        self.tick()
        approve = self.fake.buttons("Approve")[0]
        before = len(self.fake.calls)
        self.fake.text("pause alerts", sender=STRANGER, chat=STRANGER)
        self.fake.text("pause alerts", sender=STRANGER, chat=OWNER)        # forged chat
        self.fake.text("pause alerts", sender=OWNER, chat=-100, chat_type="group")
        self.fake.tap(approve, sender=STRANGER, chat=STRANGER)
        self.fake.tap(approve, sender=STRANGER, chat=OWNER)
        self.fake.updates.append({"update_id": self.fake.next_id, "channel_post": {"text": "pause alerts"}})
        self.fake.next_id += 1
        self.tick(NOW + timedelta(minutes=1))
        methods = [method for method, _ in self.fake.calls[before:]]
        self.assertEqual(methods, ["getUpdates"])           # no reply, no answer, no alert
        self.assertIn("Ignored 6 update(s) not from the owner.", self.log)
        with closing(alerts.open_state(self.career / "step6")) as state:
            self.assertEqual(alerts._get(state, "paused", "0"), "0")
            self.assertEqual(state.execute("SELECT COUNT(*) FROM pending").fetchone()[0], 0)
            self.assertEqual(int(alerts._get(state, "offset")), self.fake.next_id)

    def test_stranger_cannot_use_an_owner_confirmation(self):
        self.tick()
        self.fake.tap(self.fake.buttons("Approve")[0])
        self.tick(NOW + timedelta(minutes=1))
        confirm = self.fake.buttons("Confirm once")[0]
        self.fake.tap(confirm, sender=STRANGER, chat=OWNER)
        self.tick(NOW + timedelta(minutes=2))
        self.assertIsNone(self.status(1))


class ApprovalTest(Case):
    def start(self, label="Approve"):
        self.tick()
        self.fake.tap(self.fake.buttons(label)[0])
        self.tick(NOW + timedelta(minutes=1))

    def test_a_tap_alone_writes_nothing(self):
        self.start()
        self.assertIsNone(self.status(1))
        self.assertTrue(self.fake.texts()[-1].startswith("Confirm within 10 minutes:\n#1 Strong GmbH"))
        self.assertIn("status not tracked -> ready_for_approval", self.fake.texts()[-1])

    def test_confirm_approves_without_applying(self):
        self.start()
        self.fake.tap(self.fake.buttons("Confirm once")[0])
        self.tick(NOW + timedelta(minutes=2))
        self.assertEqual(self.status(1), "ready_for_approval")
        self.assertEqual(self.history(1), [(None, "ready_for_approval", alerts.APPROVE_NOTE)])
        self.assertIn("JARVIS does not send applications", self.fake.texts()[-1])

    def test_confirm_works_once(self):
        self.start()
        confirm = self.fake.buttons("Confirm once")[0]
        self.fake.tap(confirm)
        self.fake.tap(confirm)
        self.tick(NOW + timedelta(minutes=2))
        self.assertIn("expired or was used", self.fake.texts()[-1])
        self.assertEqual(len(self.history(1)), 1)

    def test_expired_and_cancelled_confirmations_write_nothing(self):
        self.start()
        self.fake.tap(self.fake.buttons("Confirm once")[0])
        self.tick(NOW + timedelta(minutes=12))
        self.assertIn("expired", self.fake.texts()[-1])
        self.fake.tap(self.fake.buttons("Approve")[0])
        self.tick(NOW + timedelta(minutes=13))
        self.fake.tap(self.fake.buttons("Cancel")[-1])
        self.tick(NOW + timedelta(minutes=14))
        self.assertEqual(self.fake.texts()[-1], "Cancelled. Nothing was written.")
        self.assertIsNone(self.status(1))

    def test_skip_is_logged_in_history(self):
        self.start("Skip")
        self.fake.tap(self.fake.buttons("Confirm once")[0])
        self.tick(NOW + timedelta(minutes=2))
        self.assertEqual(self.history(1), [(None, "found", alerts.SKIP_NOTE)])
        with closing(alerts.open_state(self.career / "step6")) as state:
            self.assertEqual(state.execute("SELECT state FROM drafts WHERE job_id=1").fetchone()[0], "skipped")

    def test_change_between_ask_and_confirm_is_refused(self):
        self.start()
        with closing(tracker.connect(self.career / "career.db")) as db:
            tracker.change(db, 1, approve=lambda line: (True, None), remind=alerts._never, cancel=alerts._never,
                           cv=PRIVATE_CV, now=NOW, status="shortlisted")
        self.fake.tap(self.fake.buttons("Confirm once")[0])
        self.tick(NOW + timedelta(minutes=2))
        self.assertEqual(self.status(1), "shortlisted")
        self.assertIn("changed since you were asked", self.fake.texts()[-1])


class StaleDraftTest(Case):
    def test_draft_moved_on_in_the_hud_leaves_the_phone(self):
        self.tick(NOW.replace(hour=9, minute=5))           # alert sent, no digest yet
        with closing(tracker.connect(self.career / "career.db")) as db:
            tracker.change(db, 1, approve=lambda line: (True, None), remind=lambda *a: "r1", cancel=lambda r: None,
                           cv=PRIVATE_CV, now=NOW, status="applied")
        self.tick()
        digest = [t for t in self.fake.texts() if t.startswith("Daily digest")][0]
        self.assertIn("Drafts waiting for your review: none", digest)
        self.assertFalse([t for t in self.fake.texts() if t.startswith("Draft waiting")])

    def test_already_applied_strong_ad_gets_no_alert(self):
        with closing(tracker.connect(self.career / "career.db")) as db:
            tracker.change(db, 1, approve=lambda line: (True, None), remind=lambda *a: "r1", cancel=lambda r: None,
                           cv=PRIVATE_CV, now=NOW, status="applied")
        self.tick()
        self.assertFalse([t for t in self.fake.texts() if t.startswith("New strong match")])
        self.assertFalse(self.fake.buttons("Approve"))


class NothingCanSubmitTest(Case):
    def test_phone_statuses_exclude_applied_and_later(self):
        self.assertEqual(alerts.PHONE_STATUSES, {"found", "ready_for_approval"})
        self.assertTrue(all(tracker.RANK[s] < tracker.RANK["applied"] for s in alerts.PHONE_STATUSES))

    def test_forged_buttons_change_nothing(self):
        self.tick()
        for data in ("applied:1", "a:1;applied", "c:nope", "a:3", "a:2", "s:4", "a:-1", "", "x" * 200):
            self.fake.tap(data)
        self.tick(NOW + timedelta(minutes=1))
        for job_id in (1, 2, 3, 4):
            self.assertIsNone(self.status(job_id))
        self.assertFalse(self.fake.buttons("Confirm once"))

    def test_applied_or_later_stays_with_the_hud(self):
        self.tick()
        with closing(tracker.connect(self.career / "career.db")) as db:
            tracker.change(db, 1, approve=lambda line: (True, None), remind=lambda *a: "r1", cancel=lambda r: None,
                           cv=PRIVATE_CV, now=NOW, status="applied")
        self.fake.tap(self.fake.buttons("Approve")[0])
        self.tick(NOW + timedelta(minutes=1))
        self.assertIn("use the HUD", self.fake.texts()[-1])
        self.assertEqual(self.status(1), "applied")

    def test_only_messaging_methods_are_called(self):
        self.tick()
        self.fake.tap(self.fake.buttons("Approve")[0])
        self.tick(NOW + timedelta(minutes=1))
        self.fake.tap(self.fake.buttons("Confirm once")[0])
        self.tick(NOW + timedelta(minutes=2))
        self.assertEqual({m for m, _ in self.fake.calls}, {"getUpdates", "sendMessage", "answerCallbackQuery"})
        self.assertTrue(all(p["chat_id"] == OWNER for p in self.fake.sent()))


class PrivacyTest(Case):
    def test_no_cv_data_in_any_message(self):
        self.tick()
        self.fake.tap(self.fake.buttons("Approve")[0])
        self.fake.text("hello")
        self.fake.text("pause alerts")
        self.fake.text("resume alerts")
        self.tick(NOW + timedelta(minutes=1))
        self.fake.tap(self.fake.buttons("Confirm once")[-1])
        self.tick(NOW + timedelta(days=1))
        outgoing = self.all_outgoing()
        self.assertGreater(len(self.fake.sent()), 5)
        for line in PRIVATE_CV["lines"]:
            self.assertNotIn(line["text"], outgoing)
        ad_text = json.dumps(ADS)  # a value the ad itself contains (like "Robotics") may appear
        profile = [str(v) for v in PRIVATE_CV["profile"].values()
                   if not isinstance(v, (bool, int, list)) and str(v) not in ad_text]
        self.assertIn("2027-01-15", profile)
        for secret in (PHONE, EMAIL, STREET, "5550123", "owner.private", "Beispielweg", "proj-1", "contact-1",
                       *profile, "2.4", "A2", "C1", "MSc"):
            self.assertNotIn(secret, outgoing)
        # The draft on the laptop does quote the CV; that is why it is never sent.
        self.assertIn("Built a controller", (self.career / "step6" / "drafts" / "1.md").read_text())


class TokenTest(Case):
    def test_token_never_in_logs_errors_or_state(self):
        urlopen_error = urllib.error.URLError(f"cannot reach https://api.telegram.org/bot{TOKEN}/getUpdates")
        stderr, stdout = io.StringIO(), io.StringIO()
        with mock.patch.object(alerts, "CAREER_DIR", self.career), \
                mock.patch("urllib.request.urlopen", side_effect=urlopen_error), \
                contextlib.redirect_stderr(stderr), contextlib.redirect_stdout(stdout):
            code = alerts.main(["tick", "--career-dir", str(self.career), "--secrets", str(self.secrets)])
        self.assertEqual(code, 2)
        self.assertIn("<token hidden>", stderr.getvalue())
        self.tick()
        self.fake.tap(self.fake.buttons("Approve")[0])
        self.tick(NOW + timedelta(minutes=1))
        printed = stderr.getvalue() + stdout.getvalue() + "\n".join(self.log) + self.all_outgoing()
        self.assertNotIn(TOKEN, printed)
        self.assertNotIn(TOKEN.split(":")[1], printed)
        for path in self.career.rglob("*"):
            if path.is_file():
                self.assertNotIn(TOKEN.encode(), path.read_bytes(), path)
        self.assertNotIn(TOKEN, repr(alerts.Telegram(TOKEN)))

    def test_telegram_errors_are_redacted(self):
        refusal = io.BytesIO(json.dumps({"ok": False, "description": f"bad bot{TOKEN}"}).encode())
        with mock.patch("urllib.request.urlopen", return_value=refusal):
            with self.assertRaises(alerts.AlertError) as caught:
                alerts.Telegram(TOKEN).call("getMe")
        self.assertNotIn(TOKEN, str(caught.exception))


class SecretsFileTest(Case):
    def test_loose_mode_link_and_bad_content_are_refused(self):
        self.secrets.chmod(0o644)
        with self.assertRaisesRegex(alerts.AlertError, "mode 600"):
            alerts.load_secrets(self.secrets)
        self.secrets.chmod(0o600)
        link = self.folder / "link.json"
        link.symlink_to(self.secrets)
        with self.assertRaisesRegex(alerts.AlertError, "must not be a link"):
            alerts.load_secrets(link)
        self.secrets.write_text(json.dumps({"token": TOKEN, "chat_id": "111"}))
        with self.assertRaises(alerts.AlertError) as caught:
            alerts.load_secrets(self.secrets)
        self.assertNotIn(TOKEN, str(caught.exception))
        self.secrets.write_text("{" + TOKEN)
        with self.assertRaises(alerts.AlertError) as caught:
            alerts.load_secrets(self.secrets)
        self.assertNotIn(TOKEN, str(caught.exception))


class KillSwitchTest(Case):
    def test_settings_off_or_missing_does_nothing(self):
        settings = self.career / "step6" / "settings.json"
        for content in (json.dumps({"enabled": False}), json.dumps({"enabled": "true"}), "{broken", None):
            if content is None:
                settings.unlink()
            else:
                settings.write_text(content)
            self.secrets.chmod(0o644)  # not even read: a bad secrets file would raise
            self.tick()
            self.assertEqual(self.fake.calls, [])
            self.assertFalse((self.career / "step6" / "alerts.db").exists())

    def test_pause_message_stops_everything_until_resumed(self):
        self.fake.text("pause alerts")
        self.tick()
        self.assertEqual(self.fake.texts(), ['Alerts paused. Nothing more is sent until you send "resume alerts".'])
        self.tick(NOW + timedelta(days=1))
        self.assertEqual(len(self.fake.sent()), 1)
        self.fake.text("Resume   Alerts")
        self.tick(NOW + timedelta(days=1, minutes=1))
        self.fake.tap(self.fake.buttons("Confirm once")[0])
        self.tick(NOW + timedelta(days=1, minutes=2))
        self.assertTrue([t for t in self.fake.texts() if t.startswith("New strong match")])

    def test_paused_buttons_write_nothing(self):
        self.tick()
        self.fake.tap(self.fake.buttons("Approve")[0])
        self.tick(NOW + timedelta(minutes=1))
        self.fake.text("pause alerts")
        self.fake.tap(self.fake.buttons("Confirm once")[0])
        self.tick(NOW + timedelta(minutes=2))
        self.assertIsNone(self.status(1))
        self.assertIn("Alerts are paused", self.fake.texts()[-1])


class TrackerNoteHistoryTest(unittest.TestCase):
    def test_note_only_change_adds_a_history_row(self):
        with tempfile.TemporaryDirectory() as folder:
            career, _ = make_career(folder)
            with closing(tracker.connect(career / "career.db")) as db:
                for fields in ({"status": "found"}, {"note": "called them"}):
                    tracker.change(db, 2, approve=lambda line: (True, None), remind=alerts._never,
                                   cancel=alerts._never, cv=PRIVATE_CV, now=NOW, **fields)
                rows = [tuple(r) for r in db.execute(
                    "SELECT old_status, new_status, note FROM tracker_history WHERE job_id=2 ORDER BY id")]
        self.assertEqual(rows, [(None, "found", None), ("found", "found", "called them")])


if __name__ == "__main__":
    os.environ.setdefault("TZ", "UTC")
    unittest.main()
