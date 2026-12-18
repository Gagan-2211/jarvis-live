"""The every-minute job, run by the real Hermes cron runner, never builds an agent or calls a model.

Needs Hermes on PYTHONPATH and its test interpreter; skips otherwise. Works in a temporary HERMES_HOME.
The job's script runs the real tick with the fake Telegram, so nothing touches the network.
"""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

HOME = tempfile.TemporaryDirectory()
# Before any Hermes import. Keep a temporary home another test module already chose; never the live profile.
if not os.environ.get("HERMES_HOME", "").startswith(tempfile.gettempdir()):
    os.environ["HERMES_HOME"] = HOME.name

try:
    from cron import jobs, scheduler
    from hermes_constants import get_hermes_home
except ImportError as error:
    raise unittest.SkipTest(f"Hermes is not importable: {error}")

from test_phone_alerts import make_career

HERE = Path(__file__).resolve().parent
AGENT_MODULES = ("run_agent", "openai", "anthropic", "google.genai", "ollama")

# Runs inside the cron runner's own subprocess: one real tick, Telegram faked, models made to fail.
WRAPPER = """
import json, sys
sys.path.insert(0, {here!r})
import cv_judge
cv_judge.ModelJudge.__init__ = lambda *a, **k: (_ for _ in ()).throw(AssertionError("model judge built"))
import phone_alerts
from test_phone_alerts import FakeTelegram
fake = FakeTelegram()
phone_alerts.tick(lambda token: fake, career_dir={career!r}, secrets_path={secrets!r}, log=print)
agents = [name for name in {modules!r} if name in sys.modules]
open({report!r}, "w").write(json.dumps({{"sent": len(fake.sent()), "agent_modules": agents}}))
"""


class NoAgentCronTest(unittest.TestCase):
    def test_tick_job_runs_without_any_model(self):
        work = Path(HOME.name) / "work"
        career, secrets = make_career(work)
        (career / "step6" / "settings.json").write_text(json.dumps({"enabled": True, "digest_time": "00:00"}))
        report = work / "report.json"
        scripts = get_hermes_home() / "scripts"  # another test module may have set the home first
        self.assertTrue(str(scripts).startswith(tempfile.gettempdir()), scripts)  # never the live profile
        scripts.mkdir(exist_ok=True)
        (scripts / "phone_alerts.py").write_text(WRAPPER.format(
            here=str(HERE), career=str(career), secrets=str(secrets), modules=AGENT_MODULES, report=str(report)))
        job = jobs.create_job(None, "* * * * *", name="phone-alerts", script="phone_alerts.py",
                              no_agent=True, deliver="local")
        self.assertTrue(job["no_agent"])
        before = [name for name in AGENT_MODULES if name in sys.modules]
        ok, document, response, error = scheduler.run_job(jobs.get_job(job["id"]))
        self.assertTrue(ok, error or document)
        self.assertIn("silent (empty output)", document)       # a normal tick prints nothing
        self.assertEqual([name for name in AGENT_MODULES if name in sys.modules], before)
        self.assertEqual(before, [])                            # the runner never imported an agent
        result = json.loads(report.read_text())
        self.assertGreater(result["sent"], 0)                   # the tick really ran
        self.assertEqual(result["agent_modules"], [])           # and loaded no model client


if __name__ == "__main__":
    unittest.main()
