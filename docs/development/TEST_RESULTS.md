# Test results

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
