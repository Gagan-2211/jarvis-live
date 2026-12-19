# Agent handoff

## 2026-12-19 No timed reminders installed (03:17-03:19)

1. **Merge:** fast-forward to `1b08db1`.
2. **Reminders removed:** cron jobs `german-reminder` (`0a5799fc0de4`) and `project-reminder` (`48b490d1cc8d`), plus `hermes_data/scripts/german_reminder.py` and `project_reminder.py`.
3. **Digest off:** `"digest": false` added to `career/step6/settings.json`.
4. **New tool:** linked `jarvis-whatsnew` and added it to `plugins.enabled`. The old `config.yaml` and `settings.json` are in `backups/quiet-install-20261219-031812/`.
5. **Gateway restart:** PID 453833, `ready`. The tracker, German tutor, mentor and whats_new plugins all loaded.

Cron jobs left:
- `germany-robotics-internships` (09:00 daily, unchanged)
- `phone-alerts` (every minute; instant 85+ alerts and phone buttons only)
- the two disabled Step 3 test reminders from 2026-12-16, which never run again

**Unchanged after every step:**
- `career.db` (`a591d83d…`)
- the 09:00 scan's definition and scripts
- the tracker's reads (#101 shortlisted, no follow-ups)
- the phone-alerts job definition and wrapper
- the German tutor and mentor code and links (no `german.db` or project yet)

**Changed, as intended:** the tracker and phone-alerts code (merge), the settings file, and the two reminder jobs (gone).

A read-only dry run of "what's new" on live data found one new 60-84 match from the last week (#136, 77), with nothing overdue, no German started and no project. The state file was not written, so the owner's first ask still covers the last week.

To get the digest back, remove `"digest": false` from `settings.json`.

## 2026-12-19 No timed reminders: JARVIS speaks only when asked (branch `step9-quiet`)

The owner decided that JARVIS should not start conversations on a timer. Changes:

1. **German and project reminders removed.** The 19:00 German job (`0a5799fc0de4`) and the Sunday 18:00 project job (`48b490d1cc8d`) go, with their wrapper scripts. The `remind` functions in `german_tutor.py` and `project_mentor.py` are left in place but nothing runs them.
2. **Daily digest off.** `"digest": false` in `hermes_data/career/step6/settings.json` turns the 09:15 digest, and its daily draft cards, off. Instant alerts for 85+ matches still go out with their buttons. Without the key, the digest behaves as before.
3. **No follow-up reminders.** Marking an application applied still sets a follow-up date 7 days later (shown in the confirmation as "follow-up <date>"), but no reminder job is created. Ask "what's waiting for a follow-up" or "what's new". Old reminders are still removed when the status moves on; none exist on the live database.
4. **New tool `whats_new`** (plugin `plugins/jarvis-whatsnew/`, logic in `research_agent/whats_new.py`). Ask "what's new" any time for:
   - new 60-84 matches since you last asked (the first ask covers the last week), leaving out ads you have acted on and blocked ads
   - applications past their follow-up date
   - German words due today
   - the next open milestone of the most recently active project

   It uses no model, reads `career.db`, `german.db` and the project notes read-only, and writes only `hermes_data/whatsnew/state.json` (the time of the last ask, mode 600, no link).

## 2026-12-19 Step 8 installed (03:00-03:02, owner pre-approved the install)

1. **Merge:** fast-forward to `882cf42`.
2. **Plugin:** the link `hermes_data/plugins/jarvis-mentor -> ~/JARVIS_LIVE/plugins/jarvis-mentor`, plus `  - jarvis-mentor` in `plugins.enabled`. The old `config.yaml` is in `backups/mentor-install-20261219-030053/`.
3. **Gateway restart:** new PID 450113, `ready`. The log shows jarvis-mentor, jarvis-german and jarvis-tracker loading. The sync reported "already in sync".
4. **Reminder:** the wrapper `hermes_data/scripts/project_reminder.py` and the cron job `project-reminder`, ID `48b490d1cc8d`: `0 18 * * 0`, `--no-agent`, delivered to the owner's HUD chat. The first run is 2026-12-20 at 18:00.

After every step these were unchanged:
- `career.db` (`a591d83d…`)
- the 09:00 scan job and its scripts
- the tracker's code and reads
- the phone-alerts job, wrapper, settings and code
- the German tutor's code, wrapper, link and reminder job (`german.db` does not exist yet)

No project folder exists yet; it appears on the first "start project".

Undo:

```bash
~/JARVIS_LIVE/start_hermes.sh --profile default cron remove 48b490d1cc8d
rm ~/JARVIS_LIVE/hermes_data/scripts/project_reminder.py ~/JARVIS_LIVE/hermes_data/plugins/jarvis-mentor
cp -p ~/JARVIS_LIVE/backups/mentor-install-20261219-030053/config.yaml ~/JARVIS_LIVE/hermes_data/config.yaml
~/JARVIS_LIVE/start_hermes.sh --profile default gateway restart --detach
```

Not verified yet:
- the live model choosing actions from plain language
- a real cloud reply for the mentor (the same `call_llm` path worked for the German tutor)
- the Sunday 18:00 delivery

## 2026-12-19 Step 8: project mentor (branch `step8-mentor`)

The mentor is one chat tool, `project`, in toolset `project_mentor`. Hermes already has a Desktop toolset called `project`, and that name collision hid the tool from HUD sessions, so the toolset has its own name. The plugin is `plugins/jarvis-mentor/`, and the logic is in `research_agent/project_mentor.py`.

**Actions:**
- **start:** three templates (`ur5e-pick-place`, `mujoco-imitation`, `warehouse-nav`, each with milestones of 1-3 h) or a free goal.
- **link:** registers a code folder, read-only.
- **next:** one 1-2 hour task, with steps and a "done when".
- **log:** a dated line in LOG.md, optionally marking a milestone done.
- **review:** Done, Stuck, Drop, Next.
- **quiz / quiz_answer:** five interview questions, then feedback on the owner's answers.
- **resume:** 2-3 bullets from completed milestones and log lines only. Any number not in the log is flagged `[needs evidence]` by code, whatever the model says.
- **gaps:** skill names from `career/step4/out/missing_skills.csv` matched against each project's milestones and the templates, with no model involved. On today's data `mujoco-imitation` covers the most ads (41).
- **templates:** lists the three templates.

**Write limit:**
- The tool writes only `workspace/projects/<name>/PROJECT.md` and `LOG.md` (and creates those folders), never through a link, and asks for no Allow once.
- A test intercepts file, folder, process and temp-file calls through every action, and checks that the linked code folder's contents and modes are byte-identical afterwards.

**Code folders:** read only.
- Never written, run or built.
- Skipped: `.env*`, key, token, secret, credential and password files, `.git` (except reading `.git/logs/HEAD` as text for commit messages; git itself is never run), build, venv and node_modules folders, and anything over 1 MB.

**Cloud model:**
- It sees project notes, the README, file names and commit messages, with email addresses, phone numbers, links, private keys and token-like strings removed.
- It never sees the CV or `career.db`.

**Reminder:** a script-only cron job, `project-reminder`, runs on Sundays at 18:00 through `hermes_data/scripts/project_reminder.py`. When no LOG.md has a line dated since Monday:
- it prints one line, which goes into the owner's HUD chat
- it sends one phone message through the Step 6 bot, only while alerts are on and not paused (the same switch as the German reminder)

## 2026-12-19 Step 7 installed (02:05-02:08, owner pre-approved the install)

1. **Merge:** fast-forward to `12d2f49`.
2. **Plugin:** the link `hermes_data/plugins/jarvis-german -> ~/JARVIS_LIVE/plugins/jarvis-german`, plus `  - jarvis-german` in `plugins.enabled`. The old `config.yaml` is in `backups/german-install-20261219-020526/`.
3. **Gateway restart:** new PID 444656, `gateway ensure --json` reports `ready`, and the log shows `plugin=jarvis-german` loading. The launcher's sync reported "already in sync".
4. **Reminder:** the wrapper `hermes_data/scripts/german_reminder.py` and the cron job `german-reminder`, ID `0a5799fc0de4`: `0 19 * * *`, `--no-agent`, delivered to the owner's HUD chat. The first run is 2026-12-19 at 19:00.

After every step these were unchanged:
- `career.db` (`a591d83d…`)
- the 09:00 scan job and its scripts
- the tracker's code and reads (#101 shortlisted)
- the phone-alerts job, its wrapper, settings and code

The phone-alerts ticks stayed `ok`.

Live checks without the speaker or microphone:
- Edge TTS made the first question in `de-DE-KatjaNeural`.
- The local Whisper `base` model, set to German, transcribed it word for word.
- One cloud correction of a fixed test sentence returned the expected word-order fixes.

None of this created `german.db`. It appears on the first use.

Undo:

```bash
~/JARVIS_LIVE/start_hermes.sh --profile default cron remove 0a5799fc0de4
rm ~/JARVIS_LIVE/hermes_data/scripts/german_reminder.py ~/JARVIS_LIVE/hermes_data/plugins/jarvis-german
cp -p ~/JARVIS_LIVE/backups/german-install-20261219-020526/config.yaml ~/JARVIS_LIVE/hermes_data/config.yaml
~/JARVIS_LIVE/start_hermes.sh --profile default gateway restart --detach
```

Not verified yet:
- the tool chosen from plain language by the live model
- the speaker and microphone in a real session
- the 19:00 delivery into the HUD chat

## 2026-12-19 Step 7: German tutor, A2 to B1 (branch `step7-german`)

The tutor is one chat tool, `german`. The plugin is `plugins/jarvis-german/`, and the logic is in `research_agent/german_tutor.py`, with 384 B1 nouns in `german_words.py`.

**What it does:**
- **Placement:** 10 questions. A score of 8 or more means B1, 5 or more A2, otherwise A1.
- **Daily lesson:** one of 10 B1 grammar points, with a short explanation, 5 examples and 5 checked exercises. These run offline, with no model.
- **Flashcards:** Leitner boxes 1-5, with reviews after 1, 2, 4, 8 and 16 days. Ten new words a day and at most 20 cards per review. A wrong answer goes back to box 1, and a card counts as learnt from box 3.
- **Writing:** a B1 email or opinion task of about 80 words. The cloud model corrects it sentence by sentence, explains each mistake in English, and scores the four B1 marking points from 0 to 5 each.
- **Speaking:** the tutor speaks a B1 question through the laptop speaker (Edge TTS, `de-DE-KatjaNeural`) and records the microphone for 20 seconds. The local multilingual Whisper `base` model transcribes the answer with language German, and the cloud model corrects it.
- **Progress:** days practised, streak, words learnt, common mistakes and weak grammar points.
- **How mistakes feed lessons:** the next lesson picks the grammar point with the most mistakes in the last 14 days of writing and speaking, then any point not practised yet, then the weakest. It is never the same point twice in a row.

**Write limit:**
- The tool writes only `hermes_data/german/german.db`: mode 600, in a mode 700 folder, and a link there is refused. It asks for no Allow once.
- Speech is played and recorded in memory, never saved to a file.
- `test_german_tutor.py` runs every action with file, folder, database, process and temp-file calls intercepted, and shows that the only write target is `german.db`.

**Cloud model:**
- The tool calls Hermes's `call_llm` with task `german_tutor`, which uses the configured main model.
- It sends a fixed instruction plus the owner's German text, with email addresses, phone numbers, links and IBANs replaced by placeholders.
- It never reads the CV, `cv_facts.json` or `career.db`, and a test checks this.
- Edge TTS sends only the fixed German question to Microsoft's speech service.

**Reminder:** a script-only cron job, `german-reminder`, runs at 19:00 through `hermes_data/scripts/german_reminder.py`. If there is no practice today and no reminder yet today:
- it prints one reminder line, which the cron job delivers into the owner's HUD chat
- it sends one phone message through the Step 6 bot, but only while Step 6 is enabled and not paused

A failed phone send prints one line.

Hermes's literal Inbox reminders cannot be skipped conditionally, and a cron script cannot import Hermes (its PYTHONPATH is removed). So the reminder uses delivery to the HUD chat (`local:<chat id>`), the same chat the Step 3 reminder test came from.

## 2026-12-19 Step 6 chat ID fixed, safety fixes on branch `step6-safety` (not merged)

The first `telegram.json` had the bot's own ID as `chat_id`, so Telegram refused every send with "403 Forbidden: the bot can't send messages to the bot".

With alerts paused, the bot's waiting messages were read once (without confirming them). The sender ID of the owner's latest private `/start`, which differs from the bot's ID, was written as `chat_id`, keeping mode 600. One test message, "JARVIS alerts test, no action needed", was then delivered (message 5). Alerts are still off (`"enabled": false`).

That `/start` is still waiting on Telegram's side. When alerts are turned on, the first tick reads it and replies with the short help text.

Branch `step6-safety` (not merged):
- `load_secrets` refuses a `chat_id` equal to the bot's own ID (the number before the colon in the token).
- A failed Telegram call now carries Telegram's own reason, such as "403 Forbidden: bot was blocked by the user".
- `main` prints that as one line on stdout, which the cron run record keeps, and exits 2.

Merge (owner's decision):

```bash
git -C ~/JARVIS_LIVE merge --ff-only step6-safety
```

## 2026-12-19 Step 6 installed, alerts off (owner approved each step)

From 01:28 to 01:35 the owner approved each step one at a time. Nothing was pushed, and the gateway was not restarted.

1. **Merge.** `codex/development-continuity` fast-forwarded to `abf4a65` (Step 6), then to `abede18` (audit fixes from branch `step6-fixes`). The fixes:
   - the digest skips ads you have acted on
   - a broken `settings.json` stays off with one line of output
   - ads are scored again after `cv_facts.json` changes
2. **Wrapper.** `hermes_data/scripts/phone_alerts.py`. A dry run with the Hermes Python printed nothing and did nothing.
3. **Cron job.** `phone-alerts`, ID `550244dd1dd0`: `* * * * *`, `--no-agent`, `--deliver local`, grace 0. The first run (01:34:08) was a silent success. The launcher's dependency sync reported "already in sync".
4. **Settings.** `hermes_data/career/step6/settings.json` contains `{"enabled": false, "digest_time": "09:15"}`. The 01:35:08 run read it and stayed silent: nothing read from Telegram, nothing sent, no `alerts.db`.

After each step these were unchanged:
- `career.db`: `a591d83d…`. It changed at 01:21:57, before the install, when you shortlisted #101 in the HUD with Allow once.
- The 09:00 scan job's definition and scripts.
- The tracker's reads.

`~/.config/jarvis/telegram.json` exists with mode 600, and the Step 6 loader accepts its format.

The running gateway still has the tracker code from its last start. The note-history change in `application_tracker.py` takes effect at the next restart.

Turn alerts on (owner's decision). The digest waits until 09:15. Earlier ticks only score ads and answer the phone.

```bash
sed -i 's/"enabled": false/"enabled": true/' ~/JARVIS_LIVE/hermes_data/career/step6/settings.json
```

Remove Step 6 entirely:

```bash
~/JARVIS_LIVE/start_hermes.sh --profile default cron remove 550244dd1dd0
rm ~/JARVIS_LIVE/hermes_data/scripts/phone_alerts.py
rm -r ~/JARVIS_LIVE/hermes_data/career/step6
```

Not verified yet: a real Telegram call and the buttons on a phone.

## 2026-12-19 Step 6: phone alerts and daily batch approval (installed 2026-12-19 with alerts off, see above)

Worktree: `~/JARVIS_LIVE/worktrees/step6-alerts`, branched from `codex/development-continuity` at `c184f61`. Nothing was installed, merged or pushed, and no network call was made. Telegram was never contacted: every test uses a fake.

### Design

One script, `research_agent/phone_alerts.py`, talks to the Telegram Bot API with the Python standard library (no new package). A single command, `tick`, does everything that is due. It is meant to run every minute from a script-only Hermes cron job (`--no-agent`), which is not installed yet.

**No AI model is involved.** The tick scores ads with the Step 4 keyword matcher, so no model judge runs, and it calls only Telegram. A `--no-agent` Hermes job runs its script and returns before Hermes even imports its agent code (`_prepare_job_prompt` in `cron/scheduler.py`). The daily scan already runs this way.

I chose this over a systemd user timer. A timer would be a new unit outside Hermes, so it would be a second scheduler to install, watch and stop. The Hermes job uses the scheduler that already runs the 09:00 scan and shows in `cron list`.

Two tests prove there are no model calls:
- `test_cron_no_agent.py` runs a real tick through the real Hermes cron runner in a temporary profile. It shows that no agent or model client module is loaded, in the runner or in the script.
- `test_phone_alerts.py` makes building or calling the model judge fail, and blocks all sockets, during a full alert, confirm and digest cycle.

1. **Who may talk to it.** Only your own chat. An update counts only if it is in a private chat and both the chat ID and the sender ID equal your chat ID. Everything else is skipped without a reply.
2. **Secrets.** The bot token and chat ID are read from `~/.config/jarvis/telegram.json`, outside the repo, a file you create. The script refuses to run if the file is a link, is not owned by you, or is not mode 600. The token is never printed, logged, stored in the state database or committed, and any error text is cleaned of it before it is shown.
3. **What a message contains.** Only the ad number, company, title, location, match score and band, and up to 3 gaps (requirement names taken from the ad, not from your CV). No CV text, phone, email or address. Ad text is reduced to one printable line, and messages are sent as plain text, so an ad cannot inject formatting or links into a button.
4. **Alert rules.** These use the Step 4 score and the Step 4 matcher's actions:
   - **85-100, not blocked:** an immediate alert, plus a draft saved on the laptop in `hermes_data/career/step6/drafts/<ad>.md`. The draft holds the matching CV lines, so it never leaves the laptop. The phone only gets "draft saved".
   - **60-84, not blocked:** only in the daily digest.
   - **Under 60, blocked or unscored:** never sent.

   Each ad is scored once, when `tick` first sees it, and is never alerted twice.

   When `cv_facts.json` changes (the state keeps its SHA-256), ads that were never alerted or put in a digest are forgotten and scored again with the new facts. For example, an ad blocked for German C1 becomes an alert once your German level says C1. Ads already reported are not repeated.

   Only ads that were on their job board at the last scan count (`active=1`), as in the tracker's summary.

   **Why #35 (78) is missing from today's digest.** Agile Robots' "Intern (m/f/d) Robot Learning" was last seen on the board on 2026-12-16 at 08:00. The 2026-12-17 and 2026-12-18 scans did not find it, so the scan marked it inactive. The 78 comes from the Step 4 score files, which score every stored ad, inactive ones included. This is intended, not a bug: an ad that has left the board cannot be applied to. If it comes back, the next scan makes it active again, and the next tick scores and reports it as new.
5. **Daily digest.** Sent once a day at or after 09:15 (`digest_time` in the settings file; a value that cannot be read falls back to 09:15), after the 09:00 scan. It lists:
   - the new 60-84 ads since the last digest, leaving out ads the tracker has with any status other than `found` (the same rule as the tracker's summary)
   - applications due for a follow-up
   - drafts waiting for your review
6. **Batch approval.** Each draft gets **Mark ready (I'll review on laptop)** and **Skip** buttons.
   - A tap does nothing on its own. The bot answers with the same one-line confirmation the HUD shows, plus **Confirm once** and **Cancel**. This matches the HUD's Allow Once.
   - A confirmation works once and only for 10 minutes, and only if the application has not changed in between.
   - **Mark ready** sets the tracker status to `ready_for_approval` with the note "Draft approved on phone; owner sends it". It means ready for you to review on the laptop and send yourself.
   - **Skip** records the note "Skipped on phone", and the draft leaves all future digests (tested over the next two days). An ad scoring 60-84 is listed in one digest only, so it has no buttons and never comes back.
   - The script can set no other status, so no button can reach `applied`. JARVIS never submits or sends an application.
   - Phone actions also refuse an application that is already at `ready_for_approval` or later, or that has a follow-up reminder. Those stay with the HUD.
7. **Approval rules and history.** Phone writes go through the tracker's one writer, `change()`, with the same rules as the HUD. Each one lands in `tracker_history`. A small tracker change makes note-only changes (such as Skip on an ad that is already tracked) add a history row too. Before, only status changes did; this applies to the HUD as well. Pause and resume are logged in the alerts state database.
8. **Kill switch.** There are two:
   - **The message "pause alerts"** stops all alerts and digests right away. "resume alerts" starts them again, after a confirm tap.
   - **The settings flag:** `"enabled": false` in `hermes_data/career/step6/settings.json` stops everything, including reading the phone.
     - A missing file counts as off, quietly.
     - A file that cannot be read, is not valid JSON, or has no true/false `enabled` also counts as off. Each tick then prints one line, "Phone alerts are OFF: …", which the cron job records.
9. **State.** `hermes_data/career/step6/alerts.db` is a new private database owned by this script, so `career.db` needs no new migration. It holds the ads seen, drafts and their state, pending confirmations, the Telegram update offset, the pause flag and a small event log.

Guards:
- A lock file stops two ticks from running at once.
- Every Telegram call has a 20-second timeout.

**Offline or Telegram unreachable.** The tick stops at the failed call, and the next minute tries again. Each piece is recorded only after it reached the phone:
- Each alert is marked sent only after it went out.
- The digest is marked sent only after it went out.
- Each draft card is marked sent separately, once a day.
- A confirmation question is stored only after it was delivered.

So nothing is half-written, nothing is lost, and nothing that already arrived is sent twice. Tests cover failures before reading the phone, at the alert, at the digest, at a draft card and at a confirmation question.

Two limits:
- A digest longer than one message (about 3,500 characters; today's is about 500) is resent whole if a later part fails.
- A button tap that arrives while the connection drops is consumed without an answer. Tap again; nothing was written.

### Choices to accept or change

- **Mark ready maps to `ready_for_approval`.** It means you review the draft on the laptop and send it yourself. Skip on an ad that is not tracked yet starts tracking it as `found` with the skip note.
- **Confirm once is the script's own confirmation, not the Hermes approval gate the HUD uses.** It shares the tracker's writer, rules and one-line plan, and only an owner tap on the exact line shown writes. But the Step 5 gate tests (deny, session, always, YOLO) do not cover it; `test_phone_alerts.py` tests it instead.
- **Drafts superseded in the HUD.** A draft whose application you move to `ready_for_approval` or later in the HUD, close, or give a reminder leaves the phone, so you are never offered a button that must fail.
- **Use a dedicated bot.** Hermes has its own Telegram platform, which is off; the gateway logs "No messaging platforms enabled". Never put this bot's token into Hermes's Telegram settings. Two programs reading one bot get "409 Conflict" from Telegram.

### What you do by hand (not done, nothing here needs Claude)

These come after you approve installing Step 6, in your own terminal.

1. **Create the bot.** In Telegram, open a chat with `@BotFather` (check the blue tick), send `/newbot`, and choose a name and a username ending in `bot`. BotFather replies with a token. Keep it secret.
2. **Lock the bot down.** In BotFather, send `/setjoingroups`, pick your bot and choose `Disable`. Optionally send `/setprivacy` and choose `Enable`.
3. **Find your chat ID.** Send any message to your new bot. Then, in your own terminal, run the command below. Your token goes in the URL, so don't paste the output anywhere. Your chat ID is the number after `"chat":{"id":`.

   ```bash
   read -rs TOKEN && curl -s "https://api.telegram.org/bot$TOKEN/getUpdates"; unset TOKEN
   ```

4. **Create the private file.** The token is typed at a prompt, so it stays out of your shell history:

   ```bash
   mkdir -p -m 700 ~/.config/jarvis
   read -rs -p "Bot token: " TOKEN; echo; read -r -p "Chat ID: " CHAT
   ( umask 077; printf '{"token": "%s", "chat_id": %s}\n' "$TOKEN" "$CHAT" > ~/.config/jarvis/telegram.json ); unset TOKEN CHAT
   chmod 600 ~/.config/jarvis/telegram.json; ls -l ~/.config/jarvis/telegram.json
   ```

   The last line must show `-rw-------` and your user.
5. **If the token ever leaks**, send `/revoke` to BotFather and repeat step 4.

### Install steps (done 2026-12-19, kept for reference)

Do these one at a time, not around 09:00, and only after the steps above.

1. Merge into the main line:

   ```bash
   git -C ~/JARVIS_LIVE merge step6-alerts
   ```

2. Add the cron wrapper. Hermes runs scripts from `hermes_data/scripts/`, the same way as the scan:

   ```bash
   printf '%s\n' 'import runpy, sys' 'sys.argv = ["phone_alerts.py", "tick"]' 'runpy.run_path("/home/kgc/JARVIS_LIVE/research_agent/phone_alerts.py", run_name="__main__")' > ~/JARVIS_LIVE/hermes_data/scripts/phone_alerts.py
   ```

3. Create the job. It runs every minute with no model, and a normal tick prints nothing, so there are no notices. The launcher runs its dependency sync first.

   ```bash
   ~/JARVIS_LIVE/start_hermes.sh --profile default cron create "* * * * *" --name phone-alerts --script phone_alerts.py --no-agent --deliver local --grace-minutes 0
   ```

4. Turn it on. Until this file exists, every tick does nothing, and does not even read the token file.

   ```bash
   mkdir -p -m 700 ~/JARVIS_LIVE/hermes_data/career/step6 && printf '{"enabled": true, "digest_time": "09:15"}\n' > ~/JARVIS_LIVE/hermes_data/career/step6/settings.json
   ```

5. Check it: `~/JARVIS_LIVE/start_hermes.sh --profile default cron list` shows `phone-alerts`, and `germany-robotics-internships` is unchanged. Send "pause alerts" to the bot and expect the reply within a minute.

What the first run sends: on a copy of today's data, offline, the first tick scored 138 active ads in 3.4 s. 127 were blocked, 9 scored under 60 and 2 scored 60-84, so it sends no alert and one digest listing 2 ads. Later ticks only score new ads and take well under a second.

To stop:
- From the phone, send "pause alerts".
- On the laptop, set `"enabled": false` in `settings.json`, or delete it.
- To remove the job, use `~/JARVIS_LIVE/start_hermes.sh --profile default cron remove <id>` with the ID from `cron list`.

How the Hermes cron runner treats this job, read from its code (`cron/scheduler.py`, `cron/jobs.py`) and checked offline:
- It accepts `* * * * *`.
- A run with empty output is a silent success. It still saves a small run record in `hermes_data/cron/output/<id>/`, which keeps the last 50 (`cron.output_retention`).
- Every run updates `hermes_data/cron/jobs.json` (last run time), so that file's hash changes every minute once the job exists. Compare the scan job's definition, not the file hash.
- When the laptop is offline, the tick fails. With `--deliver local`, failure notices are not delivered; the failed state shows in `cron list`, and the next minute tries again.

`career.db` needs no migration for Step 6. Drafts and the alerts state live in `hermes_data/career/step6/`.

### Not verified

- A real Telegram call: there was no network, so the HTTPS client is only tested with a patched `urlopen`.
- The Hermes cron job running the wrapper every minute. The wrapper was run once by hand with the Hermes Python and a missing settings file, and did nothing, as expected.
- How the buttons look on a phone.

## 2026-12-19 Steps 4 and 5 live (owner approved each step)

The owner approved the four steps below one at a time, from 00:00 to 00:08. Nothing was pushed.

1. Merge: `c254712` (GitHub backup note), then `9cd4507` merges `step5-tracker` (with Step 4) into `codex/development-continuity`. The only conflict was the top of this file, and both sections were kept. The 63 tracker and CV tests pass in the merged checkout.
2. Migration: `career.db` went from `14434afd3ffdf0daf3ab1df49b9ec16f6749a3306a476c8845618cd09ef06698` to `63e78d197d3c7e261105241bf33d126c5ba4f3d1f25915354bc5672e4fd06927`. It added only `tracker_applications`, `tracker_history`, `tracker_log_insert` and `tracker_log_status`, and old row counts and integrity are unchanged. The backup is in `backups/tracker-migration-20261219-000212/`. SQLite's backup rewrites the file header, so the backup's hash (`97ee5bb2…`) differs from the original even though the contents are the same. To check a restore, compare against `contents.txt` there (row counts and SQL dump fingerprint `9162070af5e186b3`), not against the file hash. The owner chose to keep the migration.
3. Install: the link `hermes_data/plugins/jarvis-tracker -> ~/JARVIS_LIVE/plugins/jarvis-tracker`, plus `  - jarvis-tracker` added after `  - weixin` in `plugins.enabled`. The old `config.yaml` (`6943a1d4…`) is in `backups/tracker-install-20261219-000601/`.
4. Restart: the live gateway (home `hermes_data`) now runs as PID 421359, and `gateway ensure --json` reports `ready`. The gateway log shows `jarvis-tracker` loading alongside qqbot and weixin, with no errors. The other gateway (PID 168085, home `~/.hermes`) was not touched. The launcher's dependency sync reported "already in sync".

After each step, the 09:00 scan job (`germany-robotics-internships`, `0 9 * * *`) was unchanged: same definition, same scripts, next run 2026-12-19 09:00. The restart did not rewrite `config.yaml`.

Not verified yet: a real chat command through the tool, its approval card in the HUD, and a real reminder arriving.

Undo the install:

```bash
rm ~/JARVIS_LIVE/hermes_data/plugins/jarvis-tracker
cp -p ~/JARVIS_LIVE/backups/tracker-install-20261219-000601/config.yaml ~/JARVIS_LIVE/hermes_data/config.yaml
~/JARVIS_LIVE/start_hermes.sh --profile default gateway restart --detach
```

The tracker tables can stay; nothing else reads them.

## 2026-12-16 overnight Hermes test run (step5-tracker)

The script `~/JARVIS_LIVE/backups/overnight-tests/2026-12-16-step5/run.sh` runs the 49 Hermes test files that had not run. Rows go into `TEST_RESULTS.md`; heartbeat, per-file logs and before/after live checks are in the same folder. It changes nothing live, and restarting it skips files already in `results.tsv`.

Stop it early (the test in progress ends within 20 seconds):

```bash
kill "$(cat ~/JARVIS_LIVE/backups/overnight-tests/2026-12-16-step5/run.pid)"
```

Status:

```bash
tail -3 ~/JARVIS_LIVE/backups/overnight-tests/2026-12-16-step5/heartbeat.log
```

If it is still running at 09:00, the daily scan changes `career.db` and the cron store, so the before/after check will show that change.

## 2026-12-16 Step 5: application tracker (installed 2026-12-19, see above)

Worktree: `~/JARVIS_LIVE/worktrees/step5-tracker`, branched from `step4-career`. The live folder, daily scan, live `career.db`, Hermes checkout, HUD, config and reminders are unchanged. Nothing was merged or pushed.

Built:
- `research_agent/application_tracker.py`: tables `tracker_applications` (one row per ad) and `tracker_history`, filled by triggers on every status change; rules; reports; CSV export; the migration command. It never creates tables on its own.
- `plugins/jarvis-tracker/`: one chat tool, `applications` (list, set, history, follow_ups, summary, export). Every `set` and every `export` needs a one-line Allow Once. No other answer writes, and approvals `off` or YOLO mode do not skip it.

Rules as built:
- Statuses in order: found, shortlisted, drafted, ready_for_approval, applied, interview, offer; then rejected and withdrawn. A note is needed to move to an earlier one, or to leave rejected or withdrawn. Forward skips are allowed.
- `applied` sets a follow-up 7 days later with one literal Inbox reminder at 09:00, delivered late if the laptop was off (`catch_up`). Any status change removes it.
- The match score, band and blocker flag are computed with the Step 4 matcher and `hermes_data/career/step4/cv_facts.json` and stored when the ad is first tracked.
- "Not acted on" means an active ad with no row, or status `found`. Blocked ads in the 60-84 band are counted, not listed.

Phrases for the HUD (AUTO or SMART mode; LOCAL mode has no tools): "list my applications", "mark #35 applied", "what is waiting for a follow-up", "show history for #35", "give me the application summary", "export my applications".

### Live steps (done 2026-12-19, kept for reference)

Run these in order, not around 09:00 when the scan writes to the database.

1. Commit the uncommitted GitHub backup note in the main checkout, then merge. This also merges all of Step 4 (CV matching), which `step5-tracker` is built on and which has no separate approval yet. Both branches add sections at the top of `HANDOFF.md` and `TEST_RESULTS.md`, so expect to keep both sides there.

```bash
git -C ~/JARVIS_LIVE commit -m "Record the GitHub backup remotes" docs/development/HANDOFF.md
git -C ~/JARVIS_LIVE merge step5-tracker
```

2. Migrate the live database. It backs up the database into `backups/tracker-migration-<time>/`, writes the SHA-256 before, of the backup and after into `sha256.txt` there, and only adds tables and triggers.

```bash
cd ~/JARVIS_LIVE/research_agent && python3 application_tracker.py migrate --db ~/JARVIS_LIVE/hermes_data/career/career.db --backup-dir ~/JARVIS_LIVE/backups --live
```

3. Install the tool as a link (a copy would not find the tracker code), then add `- jarvis-tracker` under `plugins.enabled` in `hermes_data/config.yaml` (back the file up first).

```bash
ln -s ~/JARVIS_LIVE/plugins/jarvis-tracker ~/JARVIS_LIVE/hermes_data/plugins/jarvis-tracker
```

4. Restart the gateway.

```bash
~/JARVIS_LIVE/start_hermes.sh --profile default gateway restart --detach
```

```bash
~/JARVIS_LIVE/start_hermes.sh --profile default gateway ensure --json
```

Undo: remove the link and the config line and restart. The added tables can stay; nothing else reads them.

### Not verified

- Whether the live model picks the right action from plain language: no model ran (no cloud calls).
- The approval card and tables in the installed HUD, and a real reminder arriving.
- The full Hermes suite (about 9,300 files); see `TEST_RESULTS.md`.
- The tool asks before every write, but it guards only itself. The model has no terminal and its file tools stay in the workspace; `computer_use` is enabled and relies on its own approvals.

### Owner decisions (2026-12-16)

- The CSV export asks for Allow Once like every other workspace write; a denied export writes nothing.
- Tracker rows and match scores may go to the cloud model. CV text, phone, email and address must not. The tool's replies contain only ad numbers, company, ad title, scores, statuses, dates and the owner's own notes; a test checks that no CV line appears in them. Notes and CV version are whatever the owner types.

### Choices to accept or change

- The status order, including `offer` before `rejected` and `withdrawn`.

## 2026-12-16 Step 4: CV-to-job matching (merged 2026-12-19 with Step 5)

This exists only on branch `step4-career`, checked out at `~/JARVIS_LIVE/worktrees/step4-career`. The live folder, daily job, config and live `career.db` were not changed. Nothing was pushed or sent.

Built in `research_agent/`: `cv_match.py` (requirement split, blockers, score, bands, outputs, CLI), `cv_judge.py` (keyword judge used now; model judge behind the same interface, tested with a mock, no provider connected), `test_cv_match.py`.

Private, ignored by Git, in `hermes_data/career/step4/`: `cv_facts.json` (verbatim resume lines and the owner's answers), `build_cv_facts.py`, `career.copy.db`, `out/scores.csv`, `out/judgements.csv` (every requirement with its verdict and resume line), `out/missing_skills.csv`, `out/alerts.txt`, `out/drafts/`. `out_v1/` is the run before the owner's answers.

Result on 141 stored ads after the owner's answers: 129 blocked (almost all because the title is not an internship, working-student or thesis role), 4 unscored, no role at 85 or above. 12 unblocked, the same as before: #35 (78), #136 (77), #101 (60) at 60-84; #87 (59) just under. 18 roles changed score (listed in `TEST_RESULTS.md`); one changed band (#54, blocked, hide to list).

Behaviour choices: `met` counts 1, `partly` counts 0.5, `missing` 0; a blocked role keeps its score but its action is `blocked`; no requirements means `unscored`, never 100; a skill listed on the resume but shown in no project is `partly` unless the owner marked it `met` (`met_skills` in the private facts file).

Owner answers applied (2026-12-16): all earlier confirm items are answered. CAD through the listed CAD tools is `met`; C++ and ROS 1 stay `partly` (owner confirms experience, no project evidence now; no project details were added); MoveIt or inverse kinematics give motion planning `partly`; a GitHub link gives Git `partly`; thesis titles are accepted and the date, enrolment and German checks still apply. A grade cut-off is compared by number against the best resume grade (owner's choice). Claude Code chose one rule the owner can change: `SolidWorks Electrical`, `E-CAD`, `GitHub Actions` and `GitLab CI` earn no credit from CAD tools or a GitHub link.

Uncertain:
- Scores come from a keyword judge and are provisional. Anything outside its vocabulary, including soft skills, counts as missing (see the `unchecked` column), so scores lean low. It can also lean high: it matches terms, not the whole sentence (in #35, a machine-learning project "where you designed the evaluation" counts as met from one YOLO line), and a generic wording match briefly gave one role a false 90 during review.
- The requirement parser was tuned on the stored ads from four companies. Other layouts are untested.
- Alerts are a text file and drafts only quote resume lines. No notification or cron wiring.

Build note: Codex wrote the first version and ran out of workspace credits before finishing; Claude Code reviewed, fixed and tested it. The resume was not given to Codex, but the task brief's example held some profile values (language levels, current grade, degree level and field, availability). Codex's command log shows no access to the resume, `cv_facts.json` or the database.

Next steps:
1. Owner: check the rule above; to change an answer, edit `build_cv_facts.py` and run it with `python3 -I`.
2. Owner: read ads #35, #136, #101, #87 and check their rows in `out/judgements.csv`. The database copy dates from before the 09:00 scan of 2026-12-16; refresh the copy to include newer ads.
3. Owner decides whether resume lines may go to a cloud model; if yes, connect `ModelJudge` to the GPT route and compare both judges on those ads.
4. After approval: merge `step4-career`, then call the matcher from the daily scan on a copy of the database.

Rerun (the output folder must be empty or new):

```bash
cd ~/JARVIS_LIVE/worktrees/step4-career/research_agent
D=~/JARVIS_LIVE/hermes_data/career/step4
python3 cv_match.py --db $D/career.copy.db --cv $D/cv_facts.json --out $D/out-new
```

## 2026-12-16 GitHub backup prepared, not pushed

Each repo has a new remote `backup` over SSH (`git remote -v` shows the URLs); existing remotes are unchanged. The account name in the URLs was taken from the owner's resume link: confirm it with `ssh -T git@github.com`. Claude Code did not push, use the SSH key or contact GitHub, so private and empty are the owner's statement. The owner also disabled Actions on `jarvis-hermes` and `jarvis-hud`.

| Local repo | GitHub repo | Branches to push |
|---|---|---|
| `~/JARVIS_LIVE` | `jarvis-live` | `codex/development-continuity`, `step4-career` |
| `references/hermes-agent` | `jarvis-hermes` | `main` |
| `interfaces/jarvis-hud` | `jarvis-hud` | `jarvis-hud`, `main` |

The owner runs, without force and without tags:

```bash
git -C ~/JARVIS_LIVE push backup codex/development-continuity step4-career
git -C ~/JARVIS_LIVE/references/hermes-agent push backup main
git -C ~/JARVIS_LIVE/interfaces/jarvis-hud push backup jarvis-hud main
```

Verify by bare-cloning each backup into a temporary folder and comparing `git rev-parse <branch>` with the local repo.

Secret scan on 2026-12-16 of the commits not from upstream (13 root, 3 Hermes, 4 HUD): no secret patterns, risky file names, owner name or personal email address found. Upstream Hermes history was not scanned.

Not backed up: tags, `refs/checkpoints/*`, and everything Git ignores, including `hermes_data/` (config, memory, conversations, login tokens, CV files and career database), `backups/` and the installed HUD package.

## 2026-12-16 Step C approved after the live tests

The owner tested Step C live and approved it. Results are in [TEST_RESULTS.md](TEST_RESULTS.md).

- Code: Hermes checkout `16f9dbc582`. The HUD checkout has no Step C change.
- Adds: literal-text HUD reminders to the Inbox, file tools confined to `~/JARVIS_LIVE/workspace` with one-time approval for changes, and local page extraction. `agent.max_turns` is now 30.
- Live config: the owner applied Step C's config by hand and restarted the backend. That copy lacked `web.extract_char_limit: 60000`. Claude Code added it to the live `config.yaml` at 02:10 with the owner's approval. No restart since; the code rereads the file when it changes. Not tried on a long page.
- Config backups (ignored by Git): `backups/step-c-config.RM0BCb/` before Step C, `backups/page-limit.zxqCpw/` before the page limit.
- Undo (not tried): revert `16f9dbc582`, restore the Step C config backup, restart the gateway.
- Open: the live outside-workspace request was refused by the model without calling a file tool, so the lock itself has automated and isolated-gateway evidence only.
- Open: `ARCHITECTURE.md`, `DEVELOPMENT_STATE.md` and `DECISIONS.md` have no Step C entry.
- Open at the time: nothing was pushed (see the GitHub backup section above).

## 2026-12-15 Step A approved after the live test

The owner tested Step A live in the HUD and approved it. Results are in [TEST_RESULTS.md](TEST_RESULTS.md). This supersedes every "Step A is not approved", "do not commit" and "pending" line below. Step B has not been started.

Commit state: check `git log` and `git status` in the root, `references/hermes-agent` and `interfaces/jarvis-hud`. No push.

## 2026-12-15 02:35 Step A code installed for a live test

With the owner's permission the HUD was rebuilt and reinstalled and the gateway restarted (supersedes the "no restarts" line below). The installed package now contains the preview approval code, and the gateway (PID 105998) started after the last source edit. No commit, no sudo. Step A is still not approved. Previous package: `backups/stepA-preinstall.g7RlkA/` (same rollback procedure as below). The new package got no packaged smoke beyond reaching renderer-ready.

Live test (deny a click, deny a type with submit, password masking) against a local page on `127.0.0.1:8765`: done, see the section above.

## Stop point, 2026-12-15 02:25 (read this first)

**Step A is NOT approved.** Do not commit or checkpoint it, and do not start Step B. The owner asked for work to stop: no new changes and no restarts.

This section was written from git state, file times and the existing notes. No tests were run and nothing was restarted to write it.

### Finished (committed, root `90468b2`)

- Per-turn routing deployed; one live Qwen turn and one live default GPT turn completed.
- Daily 09:00 internship cron job `germany-robotics-internships`, four company boards.

### Half-done (uncommitted)

- **Step A, browser action approvals.** Described as ready for review in the section below. Root docs, Hermes and HUD changes are all uncommitted.
- **Changes newer than the Step A notes.** HUD files under `apps/desktop` (preview-act, preview channels, `preload.ts`, server requests, `gateway-contract.*`, two new tests) were modified 02:04-02:12, after this file was last written (01:55). `tools/drive_preview_tool.py` in Hermes was modified at 02:03. The docs do not describe these edits and no result for them is recorded. Their state (complete or not) is unknown.
- The running gateway (PID 95980) started at 01:54, before the 02:03 edit, so it may not run the latest preview code. The installed HUD package predates the 02:04-02:12 edits, so it does not contain them.

### Tests

| Item | Status |
| --- | --- |
| Routing: packaged HUD smoke, 18 gateway files, live Qwen and GPT turns | Passed (before the Step A edits). Not rerun since those edits |
| Internship agent: unit test, live scan, gateway cron run with a match | Passed. Desktop notification not seen on screen |
| Step A: 26 Hermes tests, 2 HUD Vitest checks, gateway type and click denial, live restart in manual mode | Recorded as passed in [test results](TEST_RESULTS.md) by the Step A author; not rerun for this note |
| Anything covering the 02:03-02:12 edits, including the two new HUD test files | No recorded run |
| HUD typecheck, package build and packaged smoke for Step A; full Hermes suite; physical voice; live Codex usage | Not run, or no record |

### Where the remaining Step A gap stands (02:28)

Codex is out of quota. No code was changed and no test was run for this entry. Read, not executed:

| Requirement | In the code | Tests present, no recorded run |
| --- | --- | --- |
| Unidentified page or element: the prompt says so and the action stays blocked | `tools/drive_preview_tool.py` returns "Page could not be identified" / "Target element could not be identified" as a tool error before any approval is requested, so no approval prompt appears | `test_unidentified_preview_fails_closed_before_approval` in Hermes; "refuses an unidentifiable control" in `approval-in-page.test.ts` |
| Approval not reusable after the page or target changes | `act-in-page.ts` `approved_input` deletes the grant on first use and rechecks document, root, expiry, intent and element state | `approval-in-page.test.ts`: other document, swapped node, changed title, URL, label, sensitivity or form destination, expired handle |

Owner decision, 2026-12-15: blocking with an error that says the target could not be identified is enough; no approval prompt is needed in that case.

To finish: run `approval-in-page.test.ts` and the neighbouring `preview-act` tests, the HUD typecheck, and the Hermes tests listed in [test results](TEST_RESULTS.md) (add `HERMES_DISABLE_LAZY_INSTALLS=1`; stop at 90 °C). No gateway restart, app reinstall or commit.

### Test run after the note above (no code changes)

| Check | Result |
| --- | --- |
| Hermes: preview approval, preview tool, computer-use isolation, gateway approval projection | 40 passed, 0 failed |
| HUD `src/lib/preview-act` (4 files, includes unidentified-control and changed page/target cases) | 137 passed |
| HUD `server-requests.test.ts` | 50 passed |
| HUD `approval.test.tsx` | 41 passed |
| HUD typecheck (`node scripts/typecheck.mjs`) | Passed |

Peak 87 C. Not run: package build, packaged smoke, gateway restart, a live preview click with the current code, full test suites. The running gateway and installed app may still lack the 02:03-02:12 edits. Step A is still not approved.

### Next step

Owner reviews Step A. First account for the 02:03-02:12 edits: check that no other session is still writing, read their diff, then run their tests and the HUD typecheck. Do that only when the owner says to resume.

## 2026-12-15 browser action approvals

Step A is ready for owner review. The live profile uses manual approvals and retains the existing real-browser profile setting. The two background input grants were removed after a private config backup. In the Hermes working tree, `drive_preview` requires a fresh one-time approval for click, type and press. The [test results](TEST_RESULTS.md) record the background typing and preview click denials.

The root documentation and Hermes source changes are uncommitted. The current root base is `90468b2`, and the Hermes base is `5816e79b69` with pre-existing routing work in its working tree. Owner approval is the next step before recording checkpoints or starting Step B.

## 2026-12-15 routing deployed

Checkpoint: `refs/checkpoints/jarvis/2026-12-15-routing-deployed`.

Per-turn routing is installed and live. The candidate passed the packaged HUD smoke, was copied to `release/linux-unpacked`, and the gateway was restarted through `gateway ensure` (it now runs detached, no longer in a terminal). The previous package is in `backups/routing-preinstall.ZZvhdd/` (`linux-unpacked` is a verified copy, `replaced` the moved original). To roll back, follow "Packaged HUD or configuration" below with that directory, and restart the gateway; the backend change lives in the Hermes working tree (checkpoint `2026-12-14-turn-routing`, parent `5816e79b69`).

The "Routing continuation" steps below are complete and kept for reference. Open items: native deterministic execution, physical voice test, live Codex usage measurement.

Next: see [Hermes capabilities and the internship agent](HERMES_CAPABILITIES.md). Checkpoint: `refs/checkpoints/jarvis/2026-12-15-internship-agent`.

## Routing continuation

The routing source checkpoints below are verified with real local Qwen and focused desktop tests. Start from those checkpoints and the results table. The installed package and active gateway still correspond to the stable core deployment.

1. Use the existing prepared Electron and native inputs for a single Linux candidate. Once built, stage it in the temporary launcher layout described below and point that layout's runtime at the Hermes routing checkpoint. Use the real HUD selector to send two short Local turns in one chat. Check recall, the chosen model label and the recovered transcript. Cancel a Codex confirmation and confirm that no admission was created. Native deterministic execution is deferred. Do not spend a Codex model request solely to repeat the verified quota parser tests.
2. Before any live activation, make a private package backup, close the HUD normally and restart Hermes through its own lifecycle so it imports the new backend. Preserve the active Hermes home and approval settings. After activation verify the runtime capability `jarvis-local-ollama-v1`, the HUD controls and live-profile readiness. A stable runtime can keep serving ordinary conversations while the isolated candidate is tested.
3. If gateway or transcript behavior changes, rerun the real Qwen smoke with a new isolated profile. It uses only the existing loopback Ollama service and artificial prompts. Monitor the package and core CPU sensors and stop heavy validation at 90 °C. With the prepared runtime on this host the command is:

   ```bash
   cd ~/JARVIS_LIVE
   jarvis_probe=$(mktemp -d /tmp/jarvis-route.XXXXXX)
   mkdir -m 700 "$jarvis_probe/profile" "$jarvis_probe/workspace"
   printf '%s\n' '{}' > "$jarvis_probe/profile/config.yaml"
   ln -s "$PWD/hermes_data/tools" "$jarvis_probe/profile/tools"
   for jarvis_install in "$PWD"/hermes_data/installs/*; do
     test -f "$jarvis_install/facts.json" || continue
     jarvis_state="$jarvis_probe/profile/installs/${jarvis_install##*/}"
     mkdir -p "$jarvis_state"
     cp -p "$jarvis_install/facts.json" "$jarvis_state/facts.json"
     ln -s "$jarvis_install/environments" "$jarvis_state/environments"
   done
   jarvis_probe_script="$PWD/router_development/smoke_gateway.py"
   jarvis_python="$PWD/hermes_data/tools/python-3.14.9+20261021-linux-x64/bin/python3"
   cd references/hermes-agent
   HERMES_HOME="$jarvis_probe/profile" HERMES_DISABLE_LAZY_INSTALLS=1 \
     "$jarvis_python" -c 'import hermes_bootstrap, runpy, sys; runpy.run_path(sys.argv[1], run_name="__main__")' "$jarvis_probe_script"
   ```

## Resume here

1. Open `~/JARVIS_LIVE` as the working directory in Codex or Claude Code. Read [development state](DEVELOPMENT_STATE.md) and [test results](TEST_RESULTS.md). Use the [architecture map](ARCHITECTURE.md) to jump directly to the component in scope.
2. Check the three repositories. The live root tracks the launcher and continuity docs. `jarvis-hud` retains its existing working changes and the stable core work. The Hermes reference checkout was kept clean. Treat newer commits or edits as existing work and inspect only the relevant changed files.

   ```bash
   cd ~/JARVIS_LIVE
   git status --short --branch
   git -C interfaces/jarvis-hud status --short --branch
   git -C references/hermes-agent status --short --branch
   git -C interfaces/jarvis-hud show --stat --oneline refs/checkpoints/jarvis/2026-12-14-stable-core
   ```

3. Use the existing package with `~/JARVIS_LIVE/launch_jarvis_hud.sh`. Read [test results](TEST_RESULTS.md) for outstanding smoke checks before rebuilding. For lifecycle changes, start at `apps/desktop/electron/main.ts` and `local-gateway.ts` in the HUD checkout. Hermes `hermes_cli/gateway_runtime.py` owns discovery, stale state and process arbitration.
4. Isolate cold-start, crash and stale-state tests from the live profile. In a temporary launcher layout, supply an empty `hermes_data/config.yaml`, the existing tools, and a copy of the active install's `facts.json` with an `environments` symlink to its prepared dependencies. The Hermes shim needs this metadata even when the profile has no provider credentials. Use separate Electron state. Only stop a process after verifying its temporary `HERMES_HOME` and gateway identity. Monitor CPU package and core sensors and stop heavy validation at 90 °C.
5. For routing changes, start at `apps/desktop/src/app/jarvis/turn-routing.ts` and `jarvis-surface.tsx` in the HUD checkout. `apps/desktop/src/app/session/hooks/use-prompt-actions/submit.ts` records the immutable prepared payload. In the Hermes checkout use `gateway/session_cli_turn.py` for the one-turn route and `gateway/session_jarvis_local.py` for bounded local inference. `session.account_usage` is registered in `gateway/session_controls.py`.

## Git checkpoints

| Scope | Local checkpoint | Expected commit |
| --- | --- | --- |
| Routing deployed (root) | `refs/checkpoints/jarvis/2026-12-15-routing-deployed` | `6b92ec8` |
| Internship agent (root) | `refs/checkpoints/jarvis/2026-12-15-internship-agent` | Resolve this ref in the live root. |
| Root routing handoff and Qwen smoke | `refs/checkpoints/jarvis/2026-12-14-turn-routing` | Resolve this ref in the live root. |
| HUD routing source | `refs/checkpoints/jarvis/2026-12-14-turn-routing` in `interfaces/jarvis-hud` | `54406a6d4ccd85fa54060f9e8b4e93ec3c68cd9f` |
| Hermes routing source | `refs/checkpoints/jarvis/2026-12-14-turn-routing` in `references/hermes-agent` | `24644bd23449b8d0b8029c2cf74509cfc443fff6` |
| Root launchers and router before adding the continuity files | `refs/checkpoints/jarvis/2026-12-14-root-baseline` | `577f9fd25fb52693136bc3f8716388f521e327ca` |
| Root continuity documentation milestone | `refs/checkpoints/jarvis/2026-12-14-continuity` | Resolve this ref in the live root. |
| Root stable core launcher and documentation | `refs/checkpoints/jarvis/2026-12-14-stable-core` in the live root | Resolve this ref in the live root. |
| HUD stable core source | `refs/checkpoints/jarvis/2026-12-14-stable-core` in `interfaces/jarvis-hud` | `c2b742b7c816695703667a9317d55cc47e8e2894`, with the previous HUD source checkpoint as its parent. |
| HUD source including pre-existing working changes | `refs/checkpoints/jarvis/2026-12-14-hud` in `interfaces/jarvis-hud` | `3a26aabc0b43d5bf0e50fa36663cf8201e9e3f87` |
| HUD checkpoint parent and clean Hermes reference baseline | `jarvis-hud` original HEAD and `references/hermes-agent` `main` at handoff | `5816e79b69fc1d1f96cf5cdff4a599dc51b5d8de` |

Resolve refs with `git rev-parse --verify <ref>` from their own checkout. The root branch is `codex/development-continuity`. The custom refs and both root commits are local. Git records source and documentation. Packaged binaries and profile state require separate backups.

## Rollback

- **Routing source.** Keep the routing refs until replaced by a new checkpoint. The HUD parent is `c2b742b7c8`; the Hermes parent is `5816e79b69`. Inspect `git show refs/checkpoints/jarvis/2026-12-14-turn-routing` in each nested checkout before selectively restoring changed paths from its parent. Move files added by the checkpoint into a private backup if backing out the work. Neither nested HEAD or index was moved by creating these refs. The stable installed package remains available at its existing launcher path.

- **Committed root milestone.** From the live root, check `git status --short` and review `git show <milestone-commit>`. Save any overlapping edits, then run `git revert <milestone-commit>` to reverse that commit while keeping history. To recover a root launcher or router file, preview `git show <checkpoint>:<path>` and restore only that path with `git restore --source <checkpoint> --worktree -- <path>` after saving newer edits.
- **HUD source.** List the preserved paths with `git -C interfaces/jarvis-hud show --name-status --oneline refs/checkpoints/jarvis/2026-12-14-hud`. Review and checkpoint any newer work first. Restore selected paths from the HUD checkpoint with `git -C interfaces/jarvis-hud restore --source refs/checkpoints/jarvis/2026-12-14-hud --worktree -- <paths>`. Preview any path with `git -C interfaces/jarvis-hud show refs/checkpoints/jarvis/2026-12-14-hud:<path>`. The HUD checkpoint includes the original untracked JARVIS source files.
- **Packaged HUD or configuration.** Before replacing the Linux package, save the whole `interfaces/jarvis-hud/apps/desktop/release/linux-unpacked/` directory to a new private backup under `backups/` and verify that the copy contains executable `Hermes` and readable `resources/app.asar`. To roll back, quit the desktop, move the current directory aside under a distinct name, copy the verified package back to `release/linux-unpacked/`, then rerun the launcher smoke checks. Before changing profile configuration, make a permission-preserving private backup of the affected files and restore only those files if needed. Historical `config_before_router_20261211_124645.yaml` and `launcher_before_router_20261211_124645.sh` exist under `backups/`. Confirm compatibility before using either historical file. Keep profile and desktop state intact.
- **Rollback of this installation.** The previous verified package files are in `backups/stable-core-preinstall.7mTXvV/linux-unpacked/`. Use that directory as the source for the package copy above. For source rollback, preview the HUD stability delta with `git -C interfaces/jarvis-hud show --stat refs/checkpoints/jarvis/2026-12-14-stable-core` and recover the affected paths from its parent checkpoint. Revert the root stable core commit to restore the previous launcher. Keep the detached live gateway running when rolling back only the HUD.

  ```bash
  cd ~/JARVIS_LIVE
  jarvis_release=interfaces/jarvis-hud/apps/desktop/release
  jarvis_rollback_copy=$(mktemp -d "$PWD/backups/stable-core-rollback.XXXXXX")
  mv -- "$jarvis_release/linux-unpacked" "$jarvis_rollback_copy/"
  cp -a -- backups/stable-core-preinstall.7mTXvV/linux-unpacked "$jarvis_release/"
  ./launch_jarvis_hud.sh
  ```

## Close each milestone

1. Run the smallest relevant functional checks and record the date, exact commands, results, failures and limitations in [test results](TEST_RESULTS.md). Include the runtime command and reproduction steps when testing live behavior.
2. Update [architecture](ARCHITECTURE.md), [development state](DEVELOPMENT_STATE.md), this handoff, [test results](TEST_RESULTS.md) and [decisions](DECISIONS.md). Where a document's subject did not change, record that briefly against the milestone. Put the next action and exact checkpoint references in this handoff.
3. Review the scoped diff and stage specific paths in their owning repository. Record the implementation checkpoint in the root documentation commit. For a docs-only milestone, name a local `refs/checkpoints/jarvis/` ref in the handoff and point it to the documentation commit after committing. Keep both agent entry points linked to the same five files. Exclude credentials, environment files, raw logs, sessions, profile contents, and private backups from all commits and documentation.
