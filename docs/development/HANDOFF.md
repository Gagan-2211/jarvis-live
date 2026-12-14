# Agent handoff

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
