# Architecture

As of 2026-12-14. Paths below are relative to `~/JARVIS_LIVE`.

| Component | Entry point or source | Current role |
| --- | --- | --- |
| Hermes CLI | `start_hermes.sh` | Sets `HERMES_HOME` to `hermes_data/`, activates `references/hermes-agent/`, and forwards arguments to `hermes`. |
| Packaged desktop | `launch_jarvis_hud.sh` | Starts `interfaces/jarvis-hud/apps/desktop/release/linux-unpacked/Hermes` with the default profile. It uses the existing Hermes backend under `references/hermes-agent/`, desktop state under `interfaces/jarvis-desktop-state/`, and `workspace/` as the working directory. |
| JARVIS HUD source | `interfaces/jarvis-hud/apps/desktop/` | Hermes Electron checkout with JARVIS changes. `src/main.tsx` and `src/app/contrib/wiring.tsx` connect the HUD via `src/app/jarvis/jarvis-surface.tsx`. `JarvisHud.tsx` renders chat, input and controls. `electron/jarvis-telemetry.ts` exposes host metrics through the desktop bridge. |
| Voice | `apps/desktop/src/app/jarvis/use-jarvis-voice.ts` inside the HUD checkout | Coordinates recording, transcription, turn observation and queued speech. `voice-turn.ts` tracks the matching turn and prepares speakable text. `src/lib/voice-playback.ts` handles playback and speaker selection. The live profile configures local STT and Edge TTS. |
| Hermes backend and gateway | `references/hermes-agent/` | Existing Hermes runtime and clean upstream source reference. The desktop uses Hermes session and gateway controls for submitting turns, receiving events and handling approvals. The live profile selects `openai-codex` with `gpt-6.2-sol` as its default model. |
| Routing prototype | `router_development/routing-policy.ts` and `build/routing-policy.js` | Standalone, pure decision function. It returns `native`, `local`, `cloud`, `approval` or `blocked`. The launchers and current HUD/gateway path do not invoke it. |
| Local state and backups | `hermes_data/`, `interfaces/jarvis-desktop-state/`, `backups/` | Profile, sessions, application state and historical backup files. The top-level Git allowlist excludes these directories and both nested repositories. |

## Routing policy

- `AUTO` uses native handling for exact deterministic requests when available and local handling for short allowlisted text when availability and isolation are confirmed. Ambiguous or context-dependent requests follow cloud policy.
- `LOCAL` can use available native handling for allowlisted tasks. Local model execution requests require a verified isolation flag. The prototype blocks attachments and text matching its live-research keywords in this mode.
- `SMART` uses cloud with low reasoning. `DEEP THINK` uses cloud with high reasoning. The prototype targets `ollama` / `qwen2.5:3b` for local decisions and `openai-codex` / `gpt-6.2-sol` for cloud decisions.
- Cloud decisions use the lower of the session and weekly percentages when the sample is valid and at most five minutes old. Zero blocks. Missing, invalid, stale or below-25% usage requires approval for that request.

The runtime still needs to supply real capability and usage signals, enforce isolation and execute route decisions. See [development state](DEVELOPMENT_STATE.md) for the next milestone.
