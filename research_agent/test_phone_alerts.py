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

    def __init__(self, fail=None, fail_from=None):
        self.calls, self.updates, self.fail, self.next_id = [], [], fail, 1
        self.fail_from = fail_from  # every sendMessage from this one on fails, as when the network drops

    def call(self, method, **params):
        if self.fail and method == self.fail:
            raise alerts.AlertError("fake send failure")
        if method == "sendMessage" and self.fail_from and len(self.sent()) + 1 >= self.fail_from:
            raise alerts.AlertError("fake network down")
        self.calls.append((method, params))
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
        approve = self.fake.buttons(alerts.APPROVE_LABEL)[0]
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
        self.fake.tap(self.fake.buttons(alerts.APPROVE_LABEL)[0])
        self.tick(NOW + timedelta(minutes=1))
        confirm = self.fake.buttons("Confirm once")[0]
        self.fake.tap(confirm, sender=STRANGER, chat=OWNER)
        self.tick(NOW + timedelta(minutes=2))
        self.assertIsNone(self.status(1))


class ApprovalTest(Case):
    def start(self, label=alerts.APPROVE_LABEL):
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
        self.fake.tap(self.fake.buttons(alerts.APPROVE_LABEL)[0])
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
            tracker.change(db, 1, approve=lambda line: (True, None), cancel=alerts._never,
                           cv=PRIVATE_CV, now=NOW, status="shortlisted")
        self.fake.tap(self.fake.buttons("Confirm once")[0])
        self.tick(NOW + timedelta(minutes=2))
        self.assertEqual(self.status(1), "shortlisted")
        self.assertIn("changed since you were asked", self.fake.texts()[-1])


class OfflineTest(Case):
    """Telegram unreachable at each point of a tick: nothing half-written, and the next tick finishes the job."""

    def state_rows(self):
        with closing(alerts.open_state(self.career / "step6")) as state:
            return {table: [tuple(r) for r in state.execute(f"SELECT * FROM {table} ORDER BY 1")]
                    for table in ("seen", "drafts", "pending", "settings")}

    def assert_complete_after_retry(self, broken, expect_resent):
        with self.assertRaises(alerts.AlertError):
            self.tick(fake=broken)
        self.tick(NOW + timedelta(minutes=1))
        resent = [t.split("\n")[0] for t in self.fake.texts()]
        self.assertEqual(resent, expect_resent)
        everything = [t.split("\n")[0] for t in broken.texts()] + resent
        self.assertEqual(sorted(everything), sorted([
            "New strong match. A draft is saved on the laptop for your review.",
            "Daily digest 2026-12-21"]))                     # each sent exactly once overall
        self.tick(NOW + timedelta(minutes=2))
        self.assertEqual(len(self.fake.texts()), len(resent))  # and nothing more afterwards

    def test_unreachable_before_reading_the_phone(self):
        with self.assertRaises(alerts.AlertError):
            self.tick(fake=FakeTelegram(fail="getUpdates"))
        self.assertEqual({k: v for k, v in self.state_rows().items()},
                         {"seen": [], "drafts": [], "pending": [], "settings": []})
        self.tick(NOW + timedelta(minutes=1))
        self.assertEqual(len(self.fake.texts()), 2)

    def test_unreachable_at_the_alert(self):
        self.assert_complete_after_retry(FakeTelegram(fail_from=1),
                                         ["New strong match. A draft is saved on the laptop for your review.",
                                          "Daily digest 2026-12-21"])

    def test_unreachable_at_the_digest(self):
        self.assert_complete_after_retry(FakeTelegram(fail_from=2), ["Daily digest 2026-12-21"])

    def test_failed_confirmation_question_leaves_nothing_pending(self):
        self.tick()
        broken = FakeTelegram(fail_from=1)
        broken.tap(self.fake.buttons(alerts.APPROVE_LABEL)[0])
        with self.assertRaises(alerts.AlertError):
            self.tick(NOW + timedelta(minutes=1), fake=broken)
        self.assertEqual(self.state_rows()["pending"], [])
        self.assertIsNone(self.status(1))

    def test_failed_draft_card_is_sent_next_tick_without_repeats(self):
        self.tick(NOW.replace(hour=9, minute=5))           # the alert goes out before the digest time
        broken = FakeTelegram(fail_from=2)                  # digest arrives, its draft card does not
        with self.assertRaises(alerts.AlertError):
            self.tick(NOW + timedelta(days=1), fake=broken)
        self.assertEqual([t.split("\n")[0] for t in broken.texts()], ["Daily digest 2026-12-22"])
        count = len(self.fake.texts())
        self.tick(NOW + timedelta(days=1, minutes=1))
        self.assertEqual([t.split("\n")[0] for t in self.fake.texts()[count:]], ["Draft waiting for review:"])
        self.tick(NOW + timedelta(days=1, minutes=2))
        self.assertEqual(len(self.fake.texts()), count + 1)


class NoModelTest(Case):
    def test_a_tick_makes_zero_model_calls(self):
        import sys

        import cv_judge
        model_clients = ("run_agent", "openai", "anthropic", "google.genai", "google.generativeai", "ollama")
        before = {name for name in model_clients if name in sys.modules}
        with mock.patch.object(cv_judge.ModelJudge, "__init__", side_effect=AssertionError("model judge built")), \
                mock.patch.object(cv_judge.ModelJudge, "judge", side_effect=AssertionError("model called")):
            self.tick()                                      # alert, digest, card
            self.fake.tap(self.fake.buttons(alerts.APPROVE_LABEL)[0])
            self.tick(NOW + timedelta(minutes=1))
            self.fake.tap(self.fake.buttons("Confirm once")[0])
            self.tick(NOW + timedelta(minutes=2))
        self.assertEqual(self.status(1), "ready_for_approval")
        self.assertEqual({name for name in model_clients if name in sys.modules}, before)
        source = (Path(alerts.__file__)).read_text()
        self.assertNotIn("ModelJudge", source)
        # Every outside call went to the fake Telegram; sockets fail in these tests.
        self.assertEqual({m for m, _ in self.fake.calls}, {"getUpdates", "sendMessage", "answerCallbackQuery"})


class SkipTest(Case):
    def test_skip_removes_the_ad_from_future_digests(self):
        self.tick()
        self.fake.tap(self.fake.buttons("Skip")[0])
        self.tick(NOW + timedelta(minutes=1))
        self.fake.tap(self.fake.buttons("Confirm once")[0])
        self.tick(NOW + timedelta(minutes=2))
        count = len(self.fake.texts())
        for day in (1, 2):
            self.tick(NOW + timedelta(days=day))
        later = "\n".join(self.fake.texts()[count:])
        self.assertEqual(later.count("Daily digest"), 2)
        self.assertNotIn("Strong GmbH", later)
        self.assertNotIn("#1", later)
        self.assertEqual(later.count("Drafts waiting for your review: none"), 2)


class AuditFixTest(Case):
    def set_status(self, job_id, status, note=None):
        with closing(tracker.connect(self.career / "career.db")) as db:
            tracker.change(db, job_id, approve=lambda line: (True, None), 
                           cancel=alerts._never, cv=PRIVATE_CV, now=NOW, status=status, note=note)

    def test_digest_skips_ads_already_acted_on(self):
        self.set_status(2, "shortlisted")
        self.tick()
        digest = [t for t in self.fake.texts() if t.startswith("Daily digest")][0]
        self.assertIn("New ads scoring 60-84: none", digest)
        self.assertNotIn("Middle AG", digest)
        self.set_status(2, "found", "not for me after all")  # back to "found" later: already settled, not repeated
        self.tick(NOW + timedelta(days=1))
        self.assertNotIn("Middle AG", "\n".join(self.fake.texts()))

    def test_digest_keeps_ads_tracked_only_as_found(self):
        self.set_status(2, "found")
        self.tick()
        digest = [t for t in self.fake.texts() if t.startswith("Daily digest")][0]
        self.assertIn("#2 Middle AG", digest)

    def test_bad_digest_time_falls_back_to_0915(self):
        settings = self.career / "step6" / "settings.json"
        settings.write_text(json.dumps({"enabled": True, "digest_time": "9.15"}))
        self.tick(NOW.replace(hour=9, minute=10))
        self.assertFalse([t for t in self.fake.texts() if t.startswith("Daily digest")])
        self.tick(NOW.replace(hour=9, minute=16))
        self.assertTrue([t for t in self.fake.texts() if t.startswith("Daily digest")])
        self.assertEqual(self.log, [])

    def test_broken_settings_stay_off_with_one_line(self):
        settings = self.career / "step6" / "settings.json"
        for content, reason in (("{broken", "is not valid JSON"), (json.dumps({"enabled": "true"}), "needs"),
                                (json.dumps(["enabled"]), "needs"), (b"\xff\xfe", "cannot read")):
            settings.write_bytes(content if isinstance(content, bytes) else content.encode())
            self.log.clear()
            self.tick()
            self.assertEqual(len(self.log), 1, content)
            self.assertTrue(self.log[0].startswith("Phone alerts are OFF:"), self.log)
            self.assertIn(reason, self.log[0])
            self.assertEqual(self.fake.calls, [])
        for quiet in (json.dumps({"enabled": False}), None):  # off on purpose, or never set up: no output
            settings.unlink(missing_ok=True)
            if quiet:
                settings.write_text(quiet)
            self.log.clear()
            self.tick()
            self.assertEqual((self.log, self.fake.calls), ([], []))

    def test_changed_cv_facts_rescore_unreported_ads(self):
        german = ad("Requirements:\n- Python\n- Fluent German (C1)", title="German Intern")
        with closing(sqlite3.connect(self.career / "career.db")) as db, db:
            db.execute("INSERT INTO career_jobs VALUES (5, 'https://example.com/5', 'Lang AG', ?, 1)",
                       (json.dumps(german),))
        self.tick()                                          # #5 is blocked (German A2): never sent
        self.assertNotIn("Lang AG", self.all_outgoing())
        before = len(self.fake.texts())
        self.tick(NOW + timedelta(minutes=1))                # same CV: nothing is scored again
        self.assertEqual(len(self.fake.texts()), before)
        facts = self.career / "step4" / "cv_facts.json"
        cv = json.loads(facts.read_text())
        cv["profile"]["german_level"] = "C1"
        cv["lines"].append({"id": "lang-2", "section": "languages", "text": "German C1."})
        facts.write_text(json.dumps(cv))
        self.tick(NOW + timedelta(minutes=2))
        new = self.fake.texts()[before:]
        self.assertEqual([t.split("\n")[0] for t in new],
                         ["New strong match. A draft is saved on the laptop for your review."])
        self.assertIn("#5 Lang AG", new[0])                  # rescored and alerted
        # Ads already reported (#1 alerted, #2 in the digest) are not repeated.
        self.assertNotIn("Strong GmbH", new[0])
        with closing(alerts.open_state(self.career / "step6")) as state:
            self.assertEqual(state.execute("SELECT COUNT(*) FROM seen WHERE job_id IN (1, 2)").fetchone()[0], 2)
            self.assertIn("CV facts changed", state.execute("SELECT event FROM events").fetchall()[-1][0])


class DigestOffTest(Case):
    def test_digest_off_keeps_instant_alerts(self):
        (self.career / "step6" / "settings.json").write_text(json.dumps({"enabled": True, "digest": False}))
        for day in range(3):
            self.tick(NOW + timedelta(days=day))
        texts = self.fake.texts()
        self.assertEqual([t.split("\n")[0] for t in texts],
                         ["New strong match. A draft is saved on the laptop for your review."])
        self.assertFalse([t for t in texts if t.startswith(("Daily digest", "Draft waiting"))])
        self.assertEqual(self.log, [])


class StaleDraftTest(Case):
    def test_draft_moved_on_in_the_hud_leaves_the_phone(self):
        self.tick(NOW.replace(hour=9, minute=5))           # alert sent, no digest yet
        with closing(tracker.connect(self.career / "career.db")) as db:
            tracker.change(db, 1, approve=lambda line: (True, None), cancel=lambda r: None,
                           cv=PRIVATE_CV, now=NOW, status="applied")
        self.tick()
        digest = [t for t in self.fake.texts() if t.startswith("Daily digest")][0]
        self.assertIn("Drafts waiting for your review: none", digest)
        self.assertFalse([t for t in self.fake.texts() if t.startswith("Draft waiting")])

    def test_already_applied_strong_ad_gets_no_alert(self):
        with closing(tracker.connect(self.career / "career.db")) as db:
            tracker.change(db, 1, approve=lambda line: (True, None), cancel=lambda r: None,
                           cv=PRIVATE_CV, now=NOW, status="applied")
        self.tick()
        self.assertFalse([t for t in self.fake.texts() if t.startswith("New strong match")])
        self.assertFalse(self.fake.buttons(alerts.APPROVE_LABEL))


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
            tracker.change(db, 1, approve=lambda line: (True, None), cancel=lambda r: None,
                           cv=PRIVATE_CV, now=NOW, status="applied")
        self.fake.tap(self.fake.buttons(alerts.APPROVE_LABEL)[0])
        self.tick(NOW + timedelta(minutes=1))
        self.assertIn("use the HUD", self.fake.texts()[-1])
        self.assertEqual(self.status(1), "applied")

    def test_only_messaging_methods_are_called(self):
        self.tick()
        self.fake.tap(self.fake.buttons(alerts.APPROVE_LABEL)[0])
        self.tick(NOW + timedelta(minutes=1))
        self.fake.tap(self.fake.buttons("Confirm once")[0])
        self.tick(NOW + timedelta(minutes=2))
        self.assertEqual({m for m, _ in self.fake.calls}, {"getUpdates", "sendMessage", "answerCallbackQuery"})
        self.assertTrue(all(p["chat_id"] == OWNER for p in self.fake.sent()))


class PrivacyTest(Case):
    def test_no_cv_data_in_any_message(self):
        self.tick()
        self.fake.tap(self.fake.buttons(alerts.APPROVE_LABEL)[0])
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
        self.assertIn("<token hidden>", stdout.getvalue())
        self.tick()
        self.fake.tap(self.fake.buttons(alerts.APPROVE_LABEL)[0])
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


class SafetyTest(Case):
    def test_bot_id_as_chat_id_is_refused(self):
        self.secrets.write_text(json.dumps({"token": TOKEN, "chat_id": int(TOKEN.split(":")[0])}))
        with self.assertRaisesRegex(alerts.AlertError, "bot's own ID") as caught:
            alerts.load_secrets(self.secrets)
        self.assertNotIn(TOKEN.split(":")[0], str(caught.exception))
        with self.assertRaises(alerts.AlertError):
            self.tick()
        self.assertEqual(self.fake.calls, [])

    def test_failed_send_prints_one_line_with_telegram_reason(self):
        body = json.dumps({"ok": False, "description": "Forbidden: bot was blocked by the user"}).encode()
        refusal = urllib.error.HTTPError(f"https://api.telegram.org/bot{TOKEN}/sendMessage", 403, "Forbidden",
                                         {}, io.BytesIO(body))
        updates = io.BytesIO(json.dumps({"ok": True, "result": []}).encode())
        stdout, stderr = io.StringIO(), io.StringIO()
        with mock.patch("urllib.request.urlopen", side_effect=[updates, refusal]), \
                contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = alerts.main(["tick", "--career-dir", str(self.career), "--secrets", str(self.secrets)])
        lines = stdout.getvalue().splitlines()
        self.assertEqual(code, 2)                                  # the cron run is marked failed
        self.assertEqual(len(lines), 1, lines)
        self.assertEqual(lines[0], "Phone alerts failed: Telegram sendMessage failed: 403 "
                                   "Forbidden: bot was blocked by the user")
        self.assertNotIn(TOKEN, stdout.getvalue() + stderr.getvalue())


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
        self.fake.tap(self.fake.buttons(alerts.APPROVE_LABEL)[0])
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
                    tracker.change(db, 2, approve=lambda line: (True, None), 
                                   cancel=alerts._never, cv=PRIVATE_CV, now=NOW, **fields)
                rows = [tuple(r) for r in db.execute(
                    "SELECT old_status, new_status, note FROM tracker_history WHERE job_id=2 ORDER BY id")]
        self.assertEqual(rows, [(None, "found", None), ("found", "found", "called them")])


if __name__ == "__main__":
    os.environ.setdefault("TZ", "UTC")
    unittest.main()
