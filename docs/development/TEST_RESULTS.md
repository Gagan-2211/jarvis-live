# Test results

## 2026-12-19 No timed reminders (branch `step9-quiet`, offline)

Cores 0-1 with `nice`. One reading of 91 C came before a test run of under a second; work then paused until the CPU was below 80 C.

| Command | Result |
|---|---|
| `cd research_agent && python3 -m unittest discover -p 'test_*.py'` | 142 run: 137 passed, 5 modules skipped (they need the Hermes interpreter) |
| `test_whatsnew_plugin`, `test_mentor_plugin`, `test_german_plugin` with the Hermes test interpreter (each in its own process) | 1, 3 and 3 passed |
| `test_tracker_plugin test_cron_no_agent` with the Hermes test interpreter | 9 passed |

New or changed tests:
- **Tracker `FollowUpTest`:** applied sets the date with no reminder, leaving applied clears it, a note keeps it, moving it keeps the applied date, and an old reminder is removed when the status moves on.
- **The tracker plugin test:** Allow once on applied creates no cron job, and the follow-up list shows the application.
- **`DigestOffTest`:** with `"digest": false`, three days of ticks send only the one instant 85+ alert.
- **`test_whats_new.py`** (5 tests):
  - the first ask covers a week; new, unacted, unblocked, active 60-84 ads only
  - the second ask shows only newer ads
  - overdue follow-ups, German words due and the next project milestone
  - only `state.json` is written, and the sources are byte-identical
  - a link at the state file is refused

## 2026-12-19 Step 8 project mentor (branch `step8-mentor`, offline)

Cores 0-1 with `nice`, maximum 88 C sampled. The model is a fake, and sockets are blocked.

| Command | Result |
|---|---|
| `cd research_agent && python3 -m unittest discover -p 'test_*.py'` | 136 run: 132 passed, 4 modules skipped (they need the Hermes interpreter) |
| `test_mentor_plugin` with the Hermes test interpreter (own process) | 3 passed |
| `test_german_plugin` with the Hermes test interpreter (own process) | 3 passed |
| `test_tracker_plugin test_cron_no_agent` with the Hermes test interpreter | 9 passed |

`test_project_mentor.py` (13 tests) covers:
- **Write limit:** only the two note files and their folders are written, no process is started, a link at LOG.md is refused, and the code folder is byte-identical afterwards.
- **Code folders:** secrets, `.git` internals (config with a token, hooks) and the 1 MB file never reach the model. The README, file list and commit messages do.
- **Privacy:** no CV line, email, phone number or token is sent.
- **Resume lines:** only completed milestones and log lines are offered, an invented "40%" is flagged, and nothing logged means no lines.
- **Gaps:** projects are ranked by the ads their milestones cover.
- **Reminder:** a line only when nothing was logged since Monday, and a failed phone send is one line.

## 2026-12-19 Step 7 German tutor (branch `step7-german`, offline)

Cores 0-1 with `nice`, maximum 86 C sampled. The cloud model, speaker, microphone and Whisper are fakes, and sockets are blocked.

| Command | Result |
|---|---|
| `cd research_agent && python3 -m unittest discover -p 'test_*.py'` | 122 run: 119 passed, 3 modules skipped (they need the Hermes interpreter) |
| `test_german_plugin` with the Hermes test interpreter (own process) | 3 passed |
| `test_tracker_plugin test_cron_no_agent` with the Hermes test interpreter | 9 passed |

`test_german_tutor.py` (15 tests) covers:
- **Saving progress:** placement, lessons and progress are read back through a new connection.
- **The Leitner schedule:** box moves and due dates, the daily new-card limit, and that cards not shown cannot be answered.
- **Writing:** a correction is parsed, scored out of 20, and the next lesson picks the point with the mistakes. An unreadable model reply saves nothing.
- **Speaking:** the question is spoken, the answer recorded, transcribed and corrected.
- **Privacy:** only the redacted practice text is sent; no CV line, email or phone number is.
- **Write limit:** every action writes only `german.db`, starts no process and creates no temp file, and a link at the database path is refused.
- **Reminder:** one reminder a day, none after practice, no phone message while alerts are off or paused, and a failed phone send prints one line.

`test_german_plugin.py` covers:
- the tool loads and is offered to the HUD's sessions
- it writes its database without any approval prompt
- bad input returns a tool error

## 2026-12-19 Step 6 safety fixes (branch `step6-safety`, offline)

| Command | Result |
|---|---|
| `cd research_agent && python3 -m unittest discover -p 'test_*.py'` | 106 run: 104 passed, 2 modules skipped (they need the Hermes interpreter) |
| `test_cron_no_agent test_tracker_plugin` with the Hermes test interpreter | 9 passed |

New tests in `SafetyTest`:
- A `chat_id` equal to the bot's ID is refused before any Telegram call, and the error does not show the ID.
- A send that Telegram refuses with 403 prints exactly one line, "Phone alerts failed: Telegram sendMessage failed: 403 Forbidden: bot was blocked by the user", exits 2, and the token appears nowhere.

## 2026-12-19 Step 6 audit fixes (branch `step6-fixes`, offline)

Cores 0-1 with `nice`. The temperature was sampled before and after each run, maximum 88 C.

| Command | Result |
|---|---|
| `cd research_agent && python3 -m unittest discover -p 'test_*.py'` | 104 run: 102 passed, 2 modules skipped (they need the Hermes interpreter) |
| `test_cron_no_agent test_tracker_plugin` with the Hermes test interpreter | 9 passed |

The five new tests in `test_phone_alerts.py` (`AuditFixTest`):
- **Acted-on ads:** the digest leaves out an ad you shortlisted, and it does not come back after you move it back to `found`. An ad tracked only as `found` is still listed.
- **digest_time:** a bad value such as "9.15" uses 09:15 and prints nothing.
- **Broken settings:** invalid JSON, a non-boolean `enabled`, a JSON list, and an unreadable encoding each stay off and print one "Phone alerts are OFF" line. A missing file, or `enabled: false`, prints nothing.
- **Changed CV facts:** an ad blocked for German C1 becomes an alert after `cv_facts.json` changes. Ads already alerted or in a digest are not repeated, and an unchanged file scores nothing again.

## 2026-12-19 Step 6: phone alerts (branch `step6-alerts`, offline)

Everything ran on cores 0-1 with `nice`. The CPU temperature was sampled before and after each run, maximum 88 C; the runs are seconds long. No network was used: Telegram is replaced by a fake, and the tests make any socket use fail.

| Command | Result |
|---|---|
| `cd research_agent && python3 -m unittest discover -p 'test_*.py'` | 99 run: 97 passed, 2 modules skipped (`test_tracker_plugin` and `test_cron_no_agent` need the Hermes interpreter) |
| `test_tracker_plugin test_cron_no_agent` with the Hermes test interpreter, temporary `HOME` and `HERMES_HOME`, in both orders | 9 passed |
| Offline dry run of `tick` on a copy of today's `career.db` | 138 ads scored in 3.4 s, 0 alerts, 1 digest with 2 ads; the live `career.db` hash is unchanged (`63e78d19…`) |

`test_phone_alerts.py` (33 tests) proves:
- **Strangers are ignored:** another chat, a forged chat ID, a group or a channel gets no reply and changes nothing, even with a valid button or confirmation.
- **No CV data:** no CV line, phone number, email, address or profile value (grade, language levels, availability date) appears in any outgoing call. A dump of the outgoing text from the dry run on today's real data had no `cv_facts.json` line, profile value or owner answer in it.
- **Nothing can submit:** phone statuses are only `found` and `ready_for_approval`. Forged buttons write nothing, applications at `applied` or later are refused, and only the methods `getUpdates`, `sendMessage` and `answerCallbackQuery` are called.
- **The token stays hidden:** it appears in no log, error, message or state file, including when `urlopen` fails with the full URL.
- **Under 60 is never sent.**

It also covers:
- a tap alone writes nothing, and a confirmation works once, expires after 10 minutes and is refused if the application changed
- Skip and Approve add a row to `tracker_history`
- the kill switch: `settings.json` off, missing or broken means no calls at all, and "pause alerts" stops everything until "resume alerts" is confirmed
- a secrets file with loose permissions, a link or bad content is refused
- a digest goes out once a day after 09:15, and a failed send is retried
- a draft moved on in the HUD leaves the phone, and a strong ad that is already applied gets no alert
- **No model calls:** a full cycle runs with the model judge set to fail and sockets blocked. `test_cron_no_agent.py` runs a real tick through the real Hermes cron runner (`--no-agent`) and shows that no agent or model client module is loaded.
- **Offline:** Telegram unreachable before reading the phone, at the alert, at the digest, at a draft card or at a confirmation question leaves nothing half-written. The next tick sends exactly what is missing, once.
- **Skip:** a skipped draft is absent from the next two digests.

Two existing tracker tests changed on purpose: a note-only change now adds a history row, and the writer check now looks for SQL writes instead of any mention of the table.

## 2026-12-16 overnight: the 49 remaining Hermes test files

Run by `~/JARVIS_LIVE/backups/overnight-tests/2026-12-16-step5/run.sh`: one file at a time, one worker, uv on `PATH`, `UV_OFFLINE=1`, temporary `HOME`. It waits below 70 C before each file, pauses the test (SIGSTOP) above 88 C and resumes below 70 C, allows 20 minutes of running time per file and tries a failed or timed-out file once more. Rows are added as files finish; `Time` includes pauses.

| File | Status | Passed | Failed | Errors | Skipped | Time | Max temp | Attempts |
|---|---|---|---|---|---|---|---|---|
| `tests/hermes_cli/test_plugins_admission_setter.py` | passed | 6 | 0 | 0 | 0 | 20s | 86 C | 1 |
| `tests/hermes_cli/test_plugins_auto_update_boundary.py` | passed | 6 | 0 | 0 | 0 | 20s | 74 C | 1 |
| `tests/hermes_cli/test_plugins_catalog_requires_hermes.py` | passed | 5 | 0 | 0 | 0 | 10s | 57 C | 1 |
| `tests/hermes_cli/test_plugins_cmd.py` | passed | 52 | 0 | 0 | 0 | 20s | 85 C | 1 |
| `tests/hermes_cli/test_plugins_cmd_catalog.py` | passed | 42 | 0 | 0 | 0 | 20s | 87 C | 1 |
| `tests/hermes_cli/test_plugins_cmd_enable_disable_nested.py` | passed | 15 | 0 | 0 | 0 | 20s | 77 C | 1 |
| `tests/hermes_cli/test_plugins_install_scan.py` | passed | 137 | 0 | 0 | 0 | 20s | 86 C | 1 |
| `tests/hermes_cli/test_plugins_picker_effective_state.py` | passed | 2 | 0 | 0 | 0 | 10s | 56 C | 1 |
| `tests/hermes_cli/test_plugins_update_sync.py` | passed | 6 | 0 | 0 | 0 | 10s | 57 C | 1 |
| `tests/tools/test_execute_code_local_session_approval.py` | passed | 30 | 0 | 0 | 0 | 20s | 83 C | 1 |
| `tests/tools/test_request_tool_approval.py` | passed | 13 | 0 | 0 | 0 | 10s | 55 C | 1 |
| `tests/tools/test_write_approval.py` | passed | 24 | 0 | 0 | 0 | 10s | 55 C | 1 |
| `tests/cron/test_scheduled_occurrence.py` | passed | 6 | 0 | 0 | 0 | 20s | 88 C | 1 |
| `tests/cron/test_scheduler_completion_verification.py` | passed | 3 | 0 | 0 | 0 | 10s | 55 C | 1 |
| `tests/cron/test_scheduler_cron_session_isolation.py` | passed | 1 | 0 | 0 | 0 | 10s | 55 C | 1 |
| `tests/cron/test_scheduler_media_voice_flag.py` | passed | 3 | 0 | 0 | 0 | 10s | 55 C | 1 |
| `tests/cron/test_scheduler_provider.py` | passed | 35 | 0 | 0 | 0 | 10s | 56 C | 1 |
| `tests/cron/test_scheduler.py` | passed | 90 | 0 | 0 | 0 | 20s | 88 C | 1 |
| `tests/cron/test_scheduler_session_title_nudge.py` | passed | 5 | 0 | 0 | 0 | 10s | 58 C | 1 |
| `tests/cron/test_scheduler_shutdown_guard.py` | passed | 3 | 0 | 0 | 0 | 10s | 56 C | 1 |
| `tests/cron/test_scheduler_storage_retry.py` | passed | 7 | 0 | 0 | 0 | 10s | 55 C | 1 |
| `tests/cron/test_scheduler_turn_verdict.py` | passed | 10 | 0 | 0 | 0 | 10s | 55 C | 1 |
| `tests/cron/test_scheduler_wrap_response.py` | passed | 3 | 0 | 0 | 0 | 10s | 53 C | 1 |
| `tests/cron/test_script_claim_heartbeat.py` | passed | 20 | 0 | 0 | 0 | 20s | 64 C | 1 |
| `tests/cron/test_sessiondb_init_hang.py` | passed | 10 | 0 | 0 | 0 | 10s | 53 C | 1 |
| `tests/cron/test_shutdown_interrupt.py` | passed | 25 | 0 | 0 | 0 | 10s | 53 C | 1 |
| `tests/cron/test_skill_blueprints.py` | passed | 4 | 0 | 0 | 0 | 10s | 53 C | 1 |
| `tests/cron/test_stale_module_leaf_imports.py` | passed | 1 | 0 | 0 | 0 | 10s | 53 C | 1 |
| `tests/cron/test_stale_running_recovery.py` | passed | 6 | 0 | 0 | 0 | 10s | 53 C | 1 |
| `tests/cron/test_suggestions.py` | passed | 16 | 0 | 0 | 0 | 10s | 53 C | 1 |
| `tests/cron/test_suppressed_session_lifecycle.py` | passed | 18 | 0 | 0 | 0 | 10s | 52 C | 1 |
| `tests/cron/test_terminal_job_rearm.py` | passed | 14 | 0 | 0 | 0 | 10s | 53 C | 1 |
| `tests/cron/test_ticker_stall.py` | passed | 7 | 0 | 0 | 0 | 10s | 53 C | 1 |
| `tests/cron/test_ticker_startup_survival.py` | passed | 4 | 0 | 0 | 0 | 10s | 52 C | 1 |
| `tests/cron/test_tick_without_gateway.py` | passed | 5 | 0 | 0 | 0 | 10s | 52 C | 1 |
| `tests/cron/test_timezone.py` | passed | 11 | 0 | 0 | 0 | 10s | 51 C | 1 |
| `tests/cron/test_transfer_paused_resume.py` | passed | 7 | 0 | 0 | 0 | 10s | 51 C | 1 |
| `tests/cron/test_unreachable_retry.py` | passed | 7 | 0 | 0 | 0 | 10s | 52 C | 1 |
| `tests/cron/test_upgrade_module_skew.py` | passed | 5 | 0 | 0 | 0 | 10s | 52 C | 1 |
| `tests/cron/test_usage_audit_logger.py` | passed | 7 | 0 | 0 | 0 | 10s | 52 C | 1 |
| `tests/cron/test_warning_delivery_policy.py` | passed | 4 | 0 | 0 | 0 | 10s | 51 C | 1 |
| `tests/cron/test_warning_execution_outcome.py` | passed | 12 | 0 | 0 | 0 | 10s | 51 C | 1 |
| `tests/cron/test_warning_transport_contract.py` | passed | 24 | 0 | 0 | 0 | 10s | 53 C | 1 |
| `tests/cron/test_worker_adoption_contention.py` | passed | 8 | 0 | 0 | 0 | 10s | 53 C | 1 |
| `tests/cron/test_worktree_maintenance_git.py` | passed | 2 | 0 | 0 | 0 | 10s | 52 C | 1 |
| `tests/cron/test_worktree_maintenance_isolation.py` | passed | 1 | 0 | 0 | 0 | 10s | 52 C | 1 |
| `tests/cron/test_worktree_maintenance_once_per_repo.py` | passed | 2 | 0 | 0 | 0 | 10s | 51 C | 1 |
| `tests/cron/test_worktree_maintenance_one_sweep_at_a_time.py` | passed | 2 | 0 | 0 | 0 | 10s | 52 C | 1 |
| `tests/cron/test_wrap_response_override.py` | passed | 18 | 0 | 0 | 0 | 10s | 52 C | 1 |
<!-- overnight rows above -->

Result: all 49 files passed on the first attempt (744 tests passed, 0 failed, 0 errors, 0 skipped, 0 timeouts). No pauses were needed; maximum 88 C. Started 15:08:21, finished 15:18:56 (10 min 35 s, most of it the first cool-down).

Live check before and after (`live-before.txt`, `live-after.txt` in the run folder): live `career.db`, `cron/jobs.json` and `config.yaml` SHA-256 unchanged, installed plugins unchanged, Hermes checkout clean.

With the earlier runs, all 361 targeted files have now passed: `tests/cron`, `tests/approval`, the 36 plugin-loading files and the 14 approval tool files. These cover code this step did not change; the full Hermes suite was not run.

## 2026-12-16 Step 5: application tracker (branch `step5-tracker`)

| Check | Result |
|---|---|
| `cd research_agent && python3 -m unittest discover` | 65 run: 64 passed, 1 module skipped (`test_tracker_plugin` needs the Hermes interpreter) |
| `test_tracker_plugin` with the Hermes test interpreter, temporary `HERMES_HOME` | 8 passed (after the export approval change) |
| `node router_development/test.cjs` | 21 passed |
| End-to-end on a fresh copy of the live `career.db` (`hermes_data/career/step5/career.copy.db`), temporary `HERMES_HOME` | Migration kept every existing row; mark applied, shortlist, list, follow-ups, history, summary and export gave the expected tables; one catch-up reminder for 2026-12-23 09:00 |
| Daily scan code (`~/JARVIS/career/workflow.py`) with a fake job board, on a plain and a migrated copy | Completed on both; tracker rows unchanged |
| Hermes `tests/cron`, `tests/approval`, plugin and approval tool tests, `-j 2` | Stopped by the 90 C guard at 92 C after 274 of 361 files: 5,634 passed, 0 failed. All of `tests/approval` ran |
| The 87 files not reached, `-j 1` | Stopped by the guard at 90 C after 2 files: 26 passed, 0 failed |
| Live checks afterwards | Hermes checkout clean; `cron/jobs.json` last written 09:00 with no tracker reminders; live `career.db` SHA-256 unchanged (`b45423b504b7aca9...`); installed plugins unchanged |

Rule tests (`test_application_tracker.py`): a denied, missing, non-boolean or other non-"yes" approval writes nothing and creates no reminder; the confirmation is one line and is shown before any write; a change made while the owner is deciding is refused; going back needs a note; every status change is logged with a time, also for direct SQL; `applied` makes one reminder 7 days later at 09:00 and leaving it removes the reminder; reading and exporting never write; only the tracker module writes its tables and it imports no network or process modules; the migration only adds, backs up with SHA-256, refuses `career.db` without `--live`, and running it twice changes nothing.

Plugin tests (`test_tracker_plugin.py`): the tool loads and is offered to the HUD's `cli` sessions; only Allow Once writes (deny, session and always answers write nothing); with nobody to ask it writes nothing; approvals `off` plus YOLO still ask; the reminder is an Inbox reminder with `catch_up` and is still due 10 days later.

Run the plugin tests with:

```bash
cd ~/JARVIS_LIVE/worktrees/step5-tracker/research_agent
PYTHONPATH=~/JARVIS_LIVE/references/hermes-agent HERMES_DISABLE_LAZY_INSTALLS=1 ~/JARVIS_LIVE/hermes_data/installs/ae0c3c27b3ea3354/test-environment/gen-7145b5ef73aa4f5987334f5c7ee3d312/venv/bin/python -m unittest test_tracker_plugin
```

The Hermes runs cover code this step did not change. They show that the APIs the tracker relies on behave as tested; they cannot show that Hermes is unbroken. The 85 files not run here were rerun later; see below. The full Hermes suite was not run. Peak temperatures: 86 C in the tracker tests, 92 C in the Hermes run before the guard stopped it.

### Re-run of the 85 unrun Hermes files (fan on overboost, one worker, 90 C guard)

Order: plugin-loading tests, approval tool tests, cron.

| Group | Result |
|---|---|
| 36 plugin-loading files | 27 passed. 9 errored in setup only (91 errors, 0 test failures): "the worker contract requires real uv" and `[None, 'lock']`. The test run cleared `PATH`, which hid the existing `uv`. Retried with `uv` on `PATH` and `UV_OFFLINE=1`: the guard stopped it at 90 C before any file finished |
| 12 approval tool files | 9 passed, 498 tests across the 36 files that passed. Guard stopped at 92 C |
| 37 cron files | Not started |

Passed (36): `hermes_cli/test_plugins_auto_update.py`, `test_plugins_cadence.py`, `test_plugins_check_updates.py`, `test_plugins_cmd_activation_keys.py`, `test_plugins_cmd_category_discovery.py`, `test_plugins_cmd_git_resolution.py`, `test_plugins_cmd_inspect.py`, `test_plugins_cmd_list.py`, `test_plugins_cmd_remove_bookkeeping.py`, `test_plugins_context.py`, `test_plugins_disable_reaches_gateway.py`, `test_plugins_hub_live_catalog.py`, `test_plugins_hub_perf_guard.py`, `test_plugins_install_provider_notice.py`, `test_plugins_install_reserved_name.py`, `test_plugins_install_scan_block_reason.py`, `test_plugins_install_scan_docstring_prose.py`, `test_plugins_linked_update_hint.py`, `test_plugins_live_notice.py`, `test_plugins_loader.py`, `test_plugins_middleware_chain.py`, `test_plugins_provenance.py`, `test_plugins.py`, `test_plugins_tool_start_and_attribution.py`, `test_plugins_transcription_registration.py`, `test_plugins_tts_registration.py`, `test_plugins_update_all.py`; `tools/test_approval_answer_allowlist.py`, `test_approval_lifecycle_guard_parity.py`, `test_approval_outcome_parity.py`, `test_approval_plugin_hooks.py`, `test_approval_provenance.py`, `test_approval_sensitive_home_writes.py`, `test_async_approval_lease.py`, `test_cli_approval_exec_ask_leak.py`, `test_execute_code_approval_cluster.py`.

Still not passed (49): the 9 plugin files that need `uv` (`test_plugins_admission_setter.py`, `test_plugins_auto_update_boundary.py`, `test_plugins_catalog_requires_hermes.py`, `test_plugins_cmd.py`, `test_plugins_cmd_catalog.py`, `test_plugins_cmd_enable_disable_nested.py`, `test_plugins_install_scan.py`, `test_plugins_picker_effective_state.py`, `test_plugins_update_sync.py`); 3 approval tool files (`test_execute_code_local_session_approval.py`, `test_request_tool_approval.py`, `test_write_approval.py`); 37 cron files from `test_scheduled_occurrence.py` to `test_wrap_response_override.py` in name order.

Live checks afterwards: Hermes checkout clean, `cron/jobs.json` unchanged since 09:00, live `career.db` hash unchanged, installed plugins unchanged.

Fixed on this branch only: four Step 4 tests wrote into an ignored `scratch/` folder that only the `step4-career` worktree has. They now use the system temp folder. `step4-career` still has the old test code.

## 2026-12-16 Step 4: CV matching (branch `step4-career`)

| Check | Result |
|---|---|
| `python3 -m unittest test_cv_match` | 33 passed |
| `python3 -m unittest test_internship_scan` | 1 passed |
| Matcher on a copy of `career.db` | 141 roles: 129 blocked, 4 unscored, 5 at 60-84 (2 of them blocked), none at 85 or above |
| Live `career.db` SHA-256 before and after | Unchanged (`2c65ee4f640c55cb...`) |
| CV evidence lines against the resume text | 32 of 32 verbatim |

### Re-run after the owner's answers

| Check | Result |
|---|---|
| `python3 -m unittest test_cv_match test_internship_scan` | 40 passed (six new tests) |
| Matcher on the same database copy | 141 roles: 129 blocked, 12 unblocked, 4 unscored, none at 85 or above |
| CV evidence lines against the resume text | 34 of 34 verbatim |
| Live `career.db` | Not opened by this re-run; its hash differs from the earlier one and its modification time is 09:00, the daily scan |

Score changes (old to new; only #54 changed band, hide to list, and it is blocked):

| Reason | Roles |
|---|---|
| CAD tools now `met` | #38 28-33, #40 40-52, #54 48-62, #80 17-22, #88 0-25, #94 24-32, #96 17-27, #100 18-27, #109 0-4, #111 15-20, #117 25-32, #120 19-25, #121 19-25; #102 18-22 (`partly`, other skills missing) |
| Motion planning `partly` | #17 36-44, #76 40-42, #87 56-59 |
| Git `partly` | #82 25-27 |

Grade cut-offs are compared by number (owner's choice after first seeing #101 at 68 and #134 at 39), so both are back at 60 and 34: 18 roles differ from the first run.

#67 kept its score: Git went from `missing` to `partly` and SolidWorks Electrical from `partly` to `missing`. No stored ad has a thesis title, so allowing thesis roles changed nothing. Unchanged among those asked about: #35 (78, list), #136 (77, list).

Fixtures are synthetic. The model judge ran only against a mock; no model judged real data. Requirement verdicts were read by eye for ads #35, #87, #101 and #136 only. Blocker decisions were spot-checked against the ad text for the accepted-role-type rows, not for all 141. Peak CPU temperature 89 C, under the 90 C stop; later runs used two cores.

Not tested: real model judge, other companies' ad layouts, a real alert or draft (no role reached 85).

## 2026-12-16 Step C live tests (installed HUD, restarted backend)

The owner approved Step C after these. "Log" means the local chat history or cron records.

| Check | Result | Evidence |
|---|---|---|
| Approved file write in the workspace | Pass | Log: 7 bytes written and read back. |
| Denied file write | Blocked | Log: "BLOCKED: Action denied by user"; `denied_test.txt` does not exist. |
| Write outside the workspace | Refused | `~/outside_test.txt` does not exist. The model refused without calling a file tool, so the lock was not exercised. |
| One-minute reminder | Delivered | Owner saw it arrive; log: job completed `ok`. |
| Reminder with extra program fields | Rejected | Log: `cronjob_manage` refused `deliver`, `enabled_toolsets` and `wrap_response`. |
| Local page extraction (`example.com`) | Returned content | Log only. |

Automated: `tests/tools/test_hud_file_workspace.py`, 8 passed on the committed code, including outside-path and link refusals. `tests/cron/test_hud_reminders.py`, 2 passed after a two-line lint fix. The Codex build session reported 351 tests passing before that fix; not rerun here.

Not tested live: edit, move and delete approvals, long-page extraction with the 60000 limit.

## 2026-12-15 Step A live test (installed HUD, SMART route)

Owner-run against a local test page on `127.0.0.1:8765`. The owner approved Step A afterwards.

| Check | Result | Evidence |
|---|---|---|
| Deny a `drive_preview` click | Blocked | Tool returned "BLOCKED: Action denied by user"; no click event reached the page server. |
| Deny a type with submit (`hello`, Note) | Blocked | Same tool error; no input or submit event. |
| Deny a password type (fake value) | Blocked | Same tool error; no input event. |
| Password shown as `[hidden]` in the prompt | Pass | Owner observation only; prompts are not logged. |

The model did not retry or use another tool after any denial. Page events logged before the first agent click request were not made by agent tool calls.

Limits: masking covers the approval prompt only. The value was typed into chat, so it is in the local chat history and was sent to the model. Not tested live: allowing an action, key press, reuse after the page changes, unidentified target.

## 2026-12-15 browser action approvals

| Check | Result | Evidence |
| --- | --- | --- |
| Profile configuration | Pass | A byte-verified private backup preceded the edit. The YAML comparison found manual mode and removal of the two persistent background grants. The browser profile setting matched the backup. |
| Hermes approval and preview tests | Pass | 26 tests passed across the new preview approval regression, existing preview dispatch, computer-use approval isolation and gateway approval projection. The new tests confirmed one-time grants and blocked renderer dispatch on denial. |
| Gateway background type | Pass | A native viewer subscribed to an isolated real gateway and received an approval request for a background type. Its Deny response settled the prompt and the tool returned a denial. The input fixture used no physical device. |
| Gateway preview click | Pass | The initial test reproduced renderer dispatch without approval. The fixed gateway offered only one-time approval and denial, rejected a persistent approval choice and blocked the click before the renderer request. Both gateway tests used a scripted loopback model endpoint. |
| HUD approval choices | Pass | Two Vitest checks confirmed how the HUD renders approval choices supplied by the gateway and hides the persistent choice when disallowed. |
| Live gateway restart | Pass | The detached restart replaced the gateway owner. The replacement reached ready state and reported manual approval mode through `session.info`. |

From the Hermes checkout, run `scripts/run_tests.sh -j 1 --file-retries 0 tests/tools/test_drive_preview_approval.py tests/tools/test_drive_preview_tool.py tests/tools/test_computer_use_approval_isolation.py tests/gateway/test_authority_approval_projection.py` with `HERMES_DISABLE_LAZY_INSTALLS=1` and `HERMES_PYTHON` set to the existing test interpreter. The live gateway lifecycle command is `hermes --profile default gateway restart --detach` followed by `hermes --profile default gateway ensure --json`.

## 2026-12-15 internship agent

`python3 -m unittest test_internship_scan` passed (filter, memory, silent repeat). A live scan of four boards listed six student roles in Germany; the cron job ran once through `hermes cron run` and sent nothing because nothing was new. The desktop notification was not visually confirmed.

## 2026-12-15 routing deployment

| Check | Result | Evidence |
| --- | --- | --- |
| Packaged HUD smoke, isolated profile | Pass | Two LOCAL turns recalled a codeword in one chat. SMART asked for confirmation, cancel kept the draft and admitted nothing. Limited to two physical cores, peak 89 °C. |
| Gateway regression, 18 files | Pass | Local route, model override, one-turn publish, admission, setup stop, session commands and neighbours. Run in batches because of thermal stops; not the full suite. |
| Live deployment | Pass | Gateway advertises `jarvis-local-ollama-v1`. One live Qwen turn and one default `gpt-6.2-sol` turn completed (two chats titled "Deploy check ..."). |

## 2026-12-14 per-turn routing checkpoint

| Check | Result | Evidence |
| --- | --- | --- |
| Desktop typecheck | Pass | Renderer, Electron, E2E and builder typechecks exited 0 after the routing changes. |
| HUD and routing policy | Pass | Seven tests. The HUD exposes four modes, and the policy pins each turn, gates unknown, low and stale readings, and blocks exhausted allowance. Foreign-provider, incomplete and inconsistent usage rows were rejected. |
| Desktop prepared admission retry | Pass | The focused submission-destination case retried the same submission ID with a different requested override. The wire payload retained its original local route. A different composer issued a distinct submission. |
| Hermes local and model override | Pass | Five tests. The local adapter bypasses the agent and proxy, admits only the fixed route, carries bounded text history, and refuses an HTTP redirect. The guarded Codex route rejects a different resolved model or alias endpoint. |
| Actual Qwen over a temporary canonical gateway | Pass | Two `qwen2.5:3b` turns recalled a synthetic codeword in the same conversation. Replaying a submission ID did not add another turn. A new gateway connection read two turns from the durable transcript. Timings were 5.8 s and 0.4 s at an 88 °C CPU peak. Ollama reported about 2.0 GiB of VRAM in use for the model. |
| Linux routing candidate package | Pass | The first attempt reached the 90 °C cutoff after Vite finished. Reused the complete staged renderer, finished the Electron bundle and packaged it from prepared inputs. The continuation took 13.90 s and peaked at 86 °C. |

The first live probe used the wrong canonical creation label and then an unsupported empty wire attachment list. The successful probe used `gui` and omitted the attachment field for text-only turns. No live Codex generation, reset or purchase was exercised.

```bash
cd ~/JARVIS_LIVE/interfaces/jarvis-hud/apps/desktop
node scripts/typecheck.mjs
./node_modules/.bin/vitest run --project ui-node --maxWorkers=1 src/app/jarvis/turn-routing.test.ts
./node_modules/.bin/vitest run --project ui --maxWorkers=1 src/app/jarvis/JarvisHud.test.tsx
./node_modules/.bin/vitest run --project ui --maxWorkers=1 src/app/session/hooks/use-prompt-actions/submission-destination.test.tsx -t 'separate mounted composers'
cd ~/JARVIS_LIVE/references/hermes-agent
scripts/run_tests.sh tests/gateway/test_session_jarvis_local.py tests/gateway/test_session_model_override_routing.py -q
```

Run the gateway tests with the existing prepared `HERMES_PYTHON`. The [handoff](HANDOFF.md) has the exact isolated Qwen smoke command. Grouped desktop runs hit the thermal limit and stopped. The listed focused runs passed separately.

## 2026-12-14 stable core

The focused desktop run used the installed Node 26.12.1 and Vitest 4.1.12. It passed typecheck and all 108 tests across 12 files, including audio routing, unavailable-device handling, startup single flight, CLI cancellation, HUD, telemetry, and gateway and wake recovery contracts.

The final checkpoint sources passed a second desktop typecheck plus all 11 targeted tests in the ensure deadline, session permission policy and detached gateway restart suites. The follow-up took 21.89 s wall time, peaked at 1,210,104 KiB RSS and stayed at or below 87 °C.

```bash
cd ~/JARVIS_LIVE/interfaces/jarvis-hud/apps/desktop
node scripts/typecheck.mjs
./node_modules/.bin/vitest run --maxWorkers=1 src/app/jarvis src/lib/voice-playback.test.ts electron/jarvis-telemetry.test.ts electron/local-gateway-deadline.test.ts electron/local-gateway.test.ts electron/local-gateway-unsafe-path.test.ts electron/backend-start-failure.test.ts electron/session-permission-policy.test.ts src/app/gateway/hooks/use-gateway-boot-initial-connect.test.ts src/app/gateway/hooks/wake-recovery.test.ts
./node_modules/.bin/vitest run --maxWorkers=1 electron/local-gateway-deadline.test.ts electron/session-permission-policy.test.ts electron/local-gateway-restart-detach.test.ts
```

| Check | Result | Evidence |
| --- | --- | --- |
| Linux desktop build and packaging | Pass | `node scripts/build.mjs` then `node scripts/run-electron-builder.mjs --prepared build/packager/linux-x64/prepared.json --native-deps build/native-deps --linux --x64 --dir -c.directories.output=<candidate directory>`. Existing runtime and prepared inputs were reused. The installed archive SHA-256 is `354db8786178a4ed18fa65eb37e210f1a855cbf21de86a596f5c87c3dd779c12`. |
| Packaged launcher with no gateway owner | Pass | Isolated profile, real Electron and Hermes, no model prompt. The HUD reached connected and the renderer reported ready. One gateway owned the profile. A second launcher targeting the same desktop state exited and left the owner unchanged. |
| Shutdown of the old installed HUD before package replacement | Pass | Normal window-close request removed its process. The live Hermes owner stayed up. The old package was backed up before the exchange. |
| Installed launcher with a healthy gateway | Pass | Standard `~/JARVIS_LIVE/launch_jarvis_hud.sh` reached renderer-ready with the same live gateway PID and process start identity. |
| Packaged launcher with stale gateway state | Pass | Started from the archived runtime lock of a terminated fixture owner and a stale PID record pointing at a live unrelated test process. The HUD reached connected with a new sole owner. The unrelated process remained alive. |
| Packaged launcher after the previous HUD was killed | Pass | Started with the same isolated Electron state after the previous HUD was killed with `SIGKILL`. The resulting HUD reached connected, then closed normally and left its owner running. |
| Graceful gateway stop | Pass | The isolated owner exited on `SIGTERM` and cleared its PID file. The live profile's gateway was outside the test. |
| Packaged restart after a graceful stop | Pass | The launcher started a fresh owner and reached connected in the same fixture after the previous gateway had stopped. The HUD closed normally and the new owner also stopped cleanly. |
| Native Electron device selection across HUD restarts | Pass | Two packaged renderer launches used the exact stored device IDs. Capture and a silent WAV routed to the chosen PulseAudio test microphone and separate sink. The isolated server's default sink stayed unchanged. Both HUDs exited normally. This exercised Chromium and PulseAudio without mocking browser media methods. It did not exercise a physical device or a provider-backed voice turn. |

The first empty-profile fixture failed before gateway discovery because it had no installed dependency record. Its model and profile state stayed isolated after borrowing only prepared dependency state and tools. One packaged test attempted to click a window control under the unconfigured-provider onboarding overlay. The overlay intercepted the click. Subsequent runs used the native window control directly.

| Workload | Wall time | CPU time | Peak RSS and temperature |
| --- | --- | --- | --- |
| Focused suite and desktop typecheck, throttled | 113.49 s | 38.98 s user, 3.87 s system | 1,212,408 KiB peak per process, 87 °C |
| Successful renderer, Electron and package build, throttled | 57.25 s | 23.69 s user, 3.80 s system | 2,836,144 KiB peak per process, 89 °C |
| Successful isolated cold packaged launch, throttled | 31.49 s to connected | Main 1.90 CPU s and gateway 9.71 CPU s | Main 187 MiB RSS, gateway 354 MiB RSS at readiness |
| Packaged stale-state recovery, throttled | 30.45 s to connected | Main 1.73 CPU s and gateway 10.62 CPU s | Main 200 MiB RSS, gateway 343 MiB RSS at readiness |
| Packaged restart after the HUD was killed, throttled | 32.28 s to connected | Main 2.00 CPU s and gateway 10.08 CPU s | Main 181 MiB RSS, gateway 407 MiB RSS at readiness |
| Packaged start after a graceful gateway stop, throttled | 32.61 s to connected | Main 1.83 CPU s and gateway 10.12 CPU s | Main 184 MiB RSS, gateway 374 MiB RSS at readiness. Run peak 88 °C. |
| Installed live warm restart | 7.8 s to renderer-ready | Separate gateway was reused | Main 205,140 KiB RSS at readiness, 89 °C peak during the check |

CPU package and core sensors were monitored during workloads. Runs that reached 90 °C were stopped at the first qualifying sample. The earliest stopped attempt sampled 96 °C. With JARVIS validation stopped, desktop samples still ranged from 76 to 87 °C, with one Firefox content process using about 151% of one logical CPU and Firefox main about 104% in the same one-second sample. One installed HUD renderer sample reached 51%. These observations establish concurrent load and thermal headroom limits. They do not isolate the cause to any single process.

Stale state was tested by reusing records from an interrupted fixture and simulating PID reuse. The host was not rebooted. Test runs used temporary power and CPU constraints, so their times are observations from this host. The isolated PulseAudio server and test gateway were stopped after verification.

## 2026-12-14 continuity baseline

All commands ran from `~/JARVIS_LIVE` except where the desktop working directory is shown below. The router run used Node 24.22.3. Desktop tests used Vitest 4.1.12 with the installed checkout dependencies.

| Check | Result | Evidence or limitation |
| --- | --- | --- |
| `node router_development/test.cjs` | Pass | 21 synthetic policy cases, including exact native/local routing, blocked local cases, cloud approval, exhaustion and reasoning mode. No provider or native commands were executed. |
| Router TypeScript compile | Pass | Desktop-local TypeScript 6.0.3, strict mode, ES2020 and CommonJS. Compiled in a temporary directory with `--ignoreConfig`; output matched `router_development/build/routing-policy.js` byte for byte. |
| `bash -n start_hermes.sh` and `bash -n launch_jarvis_hud.sh` | Pass | Shell syntax. |
| Router collector Python AST parse | Pass | `collect_gateway.py` parses on Python 3.10.12. The collector was not run and created no archive. |
| Packaged launcher prerequisites | Pass | `Hermes` and the backend `hermes` are executable. `app.asar` and the profile config are readable. Package/source parity and launch were not tested. |
| Desktop `node scripts/typecheck.mjs` | Pass | Renderer, Electron, E2E and builder configuration checks exited 0. |
| Desktop focused Vitest run | Fail | 22 passed, 1 failed across five files. HUD, HUD voice, voice-turn and telemetry suites passed. The playback suite reported one unhandled rejection. |
| Desktop selected-speaker case in isolation | Fail | Same missing `setSinkId` and unhandled rejection. One failed, ten skipped. |
| Continuity files and rollback | Pass | Both agent guides match, all five local links resolve and Git ignores private runtime paths. The HUD checkpoint matches all 27 working files byte for byte. Restoring an originally untracked HUD file from the checkpoint succeeded in a temporary repository. |

```bash
cd ~/JARVIS_LIVE/interfaces/jarvis-hud/apps/desktop
node scripts/typecheck.mjs
./node_modules/.bin/vitest run src/app/jarvis electron/jarvis-telemetry.test.ts src/lib/voice-playback.test.ts
./node_modules/.bin/vitest run --project ui src/lib/voice-playback.test.ts -t 'starts on the selected speaker'
```

The failing test expects `playback-start` for clip 1 in `src/lib/voice-playback.test.ts`. `playSpeechDataUrl()` throws the unsupported-speaker error in `src/lib/voice-playback.ts` before playback starts. `FakeAudio` implements `setSinkId`, but the global stub is installed only under `voice-playback teardown (#91991)`. The `sentence playback` suite is its sibling. Its `onError` callback throws, which surfaces as an unhandled rejection in Vitest.

Live desktop launch and chat, microphone and physical speaker handling, cloud provider dispatch, quota measurement, strict local isolation and native operations remain unverified. Use the [handoff](HANDOFF.md) smoke checks for the next evidence update.
