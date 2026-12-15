# Architecture

As of 2026-12-14. Paths below are relative to `~/JARVIS_LIVE`.

| Component | Entry point or source | Current role |
| --- | --- | --- |
| Hermes CLI | `start_hermes.sh` | Sets `HERMES_HOME` to `hermes_data/`, activates `references/hermes-agent/`, and forwards arguments to `hermes`. |
| Packaged desktop | `launch_jarvis_hud.sh` | Starts `interfaces/jarvis-hud/apps/desktop/release/linux-unpacked/Hermes` with the default profile. It pins the existing runtime checkout and executable under `references/hermes-agent/`, desktop state under `interfaces/jarvis-desktop-state/`, and `workspace/` as the working directory. |
| JARVIS HUD source | `interfaces/jarvis-hud/apps/desktop/` | Hermes Electron checkout with JARVIS changes. `src/main.tsx` and `src/app/contrib/wiring.tsx` connect the HUD via `src/app/jarvis/jarvis-surface.tsx`. `JarvisHud.tsx` renders chat, input and controls. `electron/jarvis-telemetry.ts` exposes host metrics through the desktop bridge. |
| Voice | `apps/desktop/src/app/jarvis/use-jarvis-voice.ts` inside the HUD checkout | Coordinates recording, transcription, turn observation and queued speech. The desktop renderer persists device choices in its user-data partition. Capture requests use the exact selected device, and `src/lib/voice-playback.ts` sets the sink on the individual speech element. The native main frame can request speaker selection. The live profile configures local STT and Edge TTS. |
| Hermes backend and gateway | `references/hermes-agent/` | Existing Hermes runtime and clean upstream source reference. The desktop uses Hermes session and gateway controls for submitting turns, receiving events and handling approvals. The live profile selects `openai-codex` with `gpt-6.2-sol` as its default model. |
| Turn routing | `apps/desktop/src/app/jarvis/routing-policy.ts` in the HUD checkout and `references/hermes-agent/gateway/session_jarvis_local.py` | The HUD port of the standalone policy prepares a per-admission model override. The gateway dispatches local text to Ollama and preserves the conversation through its normal transcript pipeline. The stable installed package predates these source changes. |
| Local state and backups | `hermes_data/`, `interfaces/jarvis-desktop-state/`, `backups/` | Profile, sessions, application state and historical backup files. The top-level Git allowlist excludes these directories and both nested repositories. |

## Browser input approvals

`computer_use` uses the shared approval gate. The live profile requires manual approval and omits the former persistent background click and type grants. The Hermes `drive_preview` tool uses the gateway's approval queue for click, type and key press before sending an action to the preview renderer. Its available choices are one-time approval and denial. The prompt describes the action and target without including the typed text.

## Gateway lifecycle

- Electron uses one desktop instance per user-data directory. `electron/main.ts` coalesces concurrent Hermes `gateway ensure` calls for the same profile through `electron/local-gateway.ts`. Normal boot and explicit restart skip default-plugin installation preflight.
- Hermes owns the gateway PID, profile lock and control socket. `ensure` discovers existing owners, evaluates stale state and starts a detached owner when needed. The CLI has a 40-second startup deadline, and Electron bounds its wait to 50 seconds plus up to one second for forced termination. Electron cancels only its CLI client when quitting.
- Ticket minting re-discovers a lost local owner once per dial. The renderer backs off and pauses after six scheduled automatic local reconnect attempts. Its recovery action starts a fresh attempt. A failed local boot is latched until explicit recovery.
- Closing the HUD leaves its detached owner available for other clients and subsequent launches. An explicit Hermes gateway stop or restart owns the drain and shutdown. HUD CPU and memory telemetry remain separate from the gateway. The external GPU probe samples at most once every 15 seconds while the HUD polls.

## Routing policy

- The HUD sends `model_override` on canonical `prompt.submit`. A prepared retry preserves the prior target and request identity. Routed submissions refuse legacy identityless fallback. The selected mode is stored in the desktop renderer, separate from the conversation's model settings.
- The gateway advertises `jarvis-local-ollama-v1`. The HUD checks capability, profile and conversation identity before submitting a routed turn. `jarvis-local` selects fixed `qwen2.5:3b` at `127.0.0.1:11434`; it uses bounded plain-text context and bypasses the agent, tools, fallback providers and per-turn agent hooks. Its reply is stored in the existing session. `jarvis-codex` selects `gpt-6.2-sol` for one admission, keeps Hermes's usual approval controls, and disables provider fallback for that turn.
- The HUD reads Codex's session and weekly values from the account-usage response when the current session reports Codex. Both named windows must parse. A known zero blocks; a missing, invalid or low allowance requires a one-request confirmation. Another provider's usage and Nous balances are ignored. The check is per HUD submission and is subject to concurrent use of the same subscription elsewhere.

## Standalone policy baseline

- `AUTO` uses native handling for exact deterministic requests when available and local handling for short allowlisted text when availability and isolation are confirmed. Ambiguous or context-dependent requests follow cloud policy.
- `LOCAL` can use available native handling for allowlisted tasks. Local model execution requests require a verified isolation flag. The prototype blocks attachments and text matching its live-research keywords in this mode.
- `SMART` uses cloud with low reasoning. `DEEP THINK` uses cloud with high reasoning. The prototype targets `ollama` / `qwen2.5:3b` for local decisions and `openai-codex` / `gpt-6.2-sol` for cloud decisions.
- Cloud decisions use the lower of the session and weekly percentages when the sample is valid and at most five minutes old. Zero blocks. Missing, invalid, stale or below-25% usage requires approval for that request.

The packaged integration leaves native deterministic tasks disabled pending an execution and persistence path. The root prototype remains the standalone baseline. Use the HUD port for active UI policy changes and see [development state](DEVELOPMENT_STATE.md) for activation status.

## Internship agent

Hermes cron job `germany-robotics-internships` runs `research_agent/internship_scan.py` without a model. See [capabilities](HERMES_CAPABILITIES.md).
