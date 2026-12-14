# Agent handoff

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
5. When a separate routing milestone is authorised, use `interfaces/jarvis-hud/apps/desktop/src/api/canonical-protocol.ts` and `references/hermes-agent/gateway/session_controls.py` for submission and dispatch. Read `gateway/session_cli_turn.py` and `gateway/run_turn_prepare.py` in the reference checkout to trace `model_override`. `session.account_usage` is registered in `gateway/session_controls.py`. Start from the existing policy in `router_development/`.

## Git checkpoints

| Scope | Local checkpoint | Expected commit |
| --- | --- | --- |
| Root launchers and router before adding the continuity files | `refs/checkpoints/jarvis/2026-12-14-root-baseline` | `577f9fd25fb52693136bc3f8716388f521e327ca` |
| Root continuity documentation milestone | `refs/checkpoints/jarvis/2026-12-14-continuity` | Resolve this ref in the live root. |
| Root stable core launcher and documentation | `refs/checkpoints/jarvis/2026-12-14-stable-core` in the live root | Resolve this ref in the live root. |
| HUD stable core source | `refs/checkpoints/jarvis/2026-12-14-stable-core` in `interfaces/jarvis-hud` | `c2b742b7c816695703667a9317d55cc47e8e2894`, with the previous HUD source checkpoint as its parent. |
| HUD source including pre-existing working changes | `refs/checkpoints/jarvis/2026-12-14-hud` in `interfaces/jarvis-hud` | `3a26aabc0b43d5bf0e50fa36663cf8201e9e3f87` |
| HUD checkpoint parent and clean Hermes reference baseline | `jarvis-hud` original HEAD and `references/hermes-agent` `main` at handoff | `5816e79b69fc1d1f96cf5cdff4a599dc51b5d8de` |

Resolve refs with `git rev-parse --verify <ref>` from their own checkout. The root branch is `codex/development-continuity`. The custom refs and both root commits are local. Git records source and documentation. Packaged binaries and profile state require separate backups.

## Rollback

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
