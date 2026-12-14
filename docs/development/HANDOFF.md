# Agent handoff

## Resume here

1. Open `~/JARVIS_LIVE` as the working directory in Codex or Claude Code. Read [development state](DEVELOPMENT_STATE.md) and [test results](TEST_RESULTS.md). Use the [architecture map](ARCHITECTURE.md) to jump directly to the component in scope.
2. Check the three repositories. The expected December 14 baseline is a clean root, a dirty `jarvis-hud` branch whose working source matches the HUD checkpoint, and a clean Hermes reference checkout. Treat newer commits or edits as existing work and inspect only the relevant changed files.

   ```bash
   cd ~/JARVIS_LIVE
   git status --short --branch
   git -C interfaces/jarvis-hud status --short --branch
   git -C references/hermes-agent status --short --branch
   git -C interfaces/jarvis-hud show --stat --oneline refs/checkpoints/jarvis/2026-12-14-hud
   ```

3. For the next stability milestone, read the nested `AGENTS.md` guides applicable to `apps/desktop/src/lib/voice-playback.test.ts`. Start with the misplaced `FakeAudio` setup described in [test results](TEST_RESULTS.md). Scope the stub to the sentence-playback test, then run the isolated case, focused suite and typecheck using the recorded commands.
4. From a graphical session, open the existing package with `~/JARVIS_LIVE/launch_jarvis_hud.sh`. Verify startup and gateway state, a short text turn in a test conversation, a short microphone turn and the first spoken reply, selected speaker playback and Stop. Record actual behavior and any missing device or provider access. Try the installed package before rebuilding.
5. For routing work, first rerun `node router_development/test.cjs`. Use `interfaces/jarvis-hud/apps/desktop/src/api/canonical-protocol.ts` and `references/hermes-agent/gateway/session_controls.py` for the desktop submission and gateway dispatch seams. Read `gateway/session_cli_turn.py` and `gateway/run_turn_prepare.py` in the reference checkout to trace `model_override`. The `session.account_usage` handler is registered in `gateway/session_controls.py`. Verify that these contracts work from the actual desktop admission path with an isolated profile before choosing where to install the policy. Start from the policy already in `router_development/`.

## Git checkpoints

| Scope | Local checkpoint | Expected commit |
| --- | --- | --- |
| Root launchers and router before adding the continuity files | `refs/checkpoints/jarvis/2026-12-14-root-baseline` | `577f9fd25fb52693136bc3f8716388f521e327ca` |
| Root continuity documentation milestone | `refs/checkpoints/jarvis/2026-12-14-continuity` | Resolve this ref in the live root. |
| HUD source including pre-existing working changes | `refs/checkpoints/jarvis/2026-12-14-hud` in `interfaces/jarvis-hud` | `3a26aabc0b43d5bf0e50fa36663cf8201e9e3f87` |
| HUD checkpoint parent and clean Hermes reference baseline | `jarvis-hud` original HEAD and `references/hermes-agent` `main` at handoff | `5816e79b69fc1d1f96cf5cdff4a599dc51b5d8de` |

Resolve refs with `git rev-parse --verify <ref>` from their own checkout. The root branch is `codex/development-continuity`. The custom refs and both root commits are local. Git records source and documentation. Packaged binaries and profile state require separate backups.

## Rollback

- **Committed root milestone.** From the live root, check `git status --short` and review `git show <milestone-commit>`. Save any overlapping edits, then run `git revert <milestone-commit>` to reverse that commit while keeping history. To recover a root launcher or router file, preview `git show <checkpoint>:<path>` and restore only that path with `git restore --source <checkpoint> --worktree -- <path>` after saving newer edits.
- **HUD source.** List the preserved paths with `git -C interfaces/jarvis-hud show --name-status --oneline refs/checkpoints/jarvis/2026-12-14-hud`. Review and checkpoint any newer work first. Restore selected paths from the HUD checkpoint with `git -C interfaces/jarvis-hud restore --source refs/checkpoints/jarvis/2026-12-14-hud --worktree -- <paths>`. Preview any path with `git -C interfaces/jarvis-hud show refs/checkpoints/jarvis/2026-12-14-hud:<path>`. The HUD checkpoint includes the original untracked JARVIS source files.
- **Packaged HUD or configuration.** Before replacing the Linux package, save the whole `interfaces/jarvis-hud/apps/desktop/release/linux-unpacked/` directory to a new private backup under `backups/` and verify that the copy contains executable `Hermes` and readable `resources/app.asar`. To roll back, quit the desktop, move the current directory aside under a distinct name, copy the verified package back to `release/linux-unpacked/`, then rerun the launcher smoke checks. Before changing profile configuration, make a permission-preserving private backup of the affected files and restore only those files if needed. Historical `config_before_router_20261211_124645.yaml` and `launcher_before_router_20261211_124645.sh` exist under `backups/`. Confirm compatibility before using either historical file. Keep profile and desktop state intact.

## Close each milestone

1. Run the smallest relevant functional checks and record the date, exact commands, results, failures and limitations in [test results](TEST_RESULTS.md). Include the runtime command and reproduction steps when testing live behavior.
2. Update [architecture](ARCHITECTURE.md), [development state](DEVELOPMENT_STATE.md), this handoff, [test results](TEST_RESULTS.md) and [decisions](DECISIONS.md). Where a document's subject did not change, record that briefly against the milestone. Put the next action and exact checkpoint references in this handoff.
3. Review the scoped diff and stage specific paths in their owning repository. Record the implementation checkpoint in the root documentation commit. For a docs-only milestone, name a local `refs/checkpoints/jarvis/` ref in the handoff and point it to the documentation commit after committing. Keep both agent entry points linked to the same five files. Exclude credentials, environment files, raw logs, sessions, profile contents, and private backups from all commits and documentation.
