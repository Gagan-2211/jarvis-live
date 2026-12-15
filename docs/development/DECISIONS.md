# Decisions

## 2026-12-15 browser action approvals

Keep the configured browser profile so the user retains their browser logins across gateway restarts. Use manual approval for desktop input under the live profile and require a fresh human decision for each preview click, type or key press. Preview approvals cover one action and omit the typed text from the prompt.

## 2026-12-14

| Decision | Reason |
| --- | --- |
| Use these five files as the shared record and keep both root agent guides identical. | Either agent can resume from the same files without redoing source discovery or relying on chat history. |
| Keep Git history local and split responsibility by checkout. | The live root had no Git metadata. Its allowlist protects private runtime state while recording JARVIS-owned launchers, the standalone router and continuity docs. The HUD source checkpoint preserves in-flight work without moving its branch or staging changes. The upstream Hermes checkout remains the backend reference. |
| Retain the existing Linux package and runtime during verification. | The launcher's prerequisites exist. Smoke-testing that package first avoids rebuilding a working install and identifies where source or packaging work is actually needed. |
| Keep classification separate from dispatch. | The pure router can be tested using synthetic inputs. Real provider selection, quota and local isolation belong at the execution boundary and need integration evidence before activation. |
| Keep the prototype's conservative budget policy. | An exact allowlist limits local guesses in `AUTO`. Missing or low allowance requires explicit per-request approval, and exhausted allowance blocks. This protects the available cloud budget while usage measurement and routing are being proven. |

The last two entries record existing prototype choices. Future changes should record the reason, affected components and verification in this file.

## Stable JARVIS core

| Decision | Reason |
| --- | --- |
| Use the existing Hermes `gateway ensure` path for local boot. | `gateway attach` could only discover an existing owner. Hermes already validates profile ownership and stale PID identity and serialises gateway ownership with its runtime lock. |
| Keep a per-profile single flight and cap automatic local redials. | Window and transport callers share expensive backend discovery. Bootstrap failures stop at recovery and socket retries use the existing jittered backoff and manual recovery action. |
| Scope speaker permission to the packaged native main frame. | The chosen device is used only by the speech element. Preview guests retain their existing policy and JARVIS never changes the default system sink. |
| Sample the external GPU command every 15 seconds. | The HUD retains its visual behaviour and frequent lightweight host readings while reducing process launches for GPU telemetry. |
| Package using the existing runtime, Electron cache and native inputs. | Isolated smoke runs exercise natural gateway ownership and restart without modifying live authentication, model settings, memories, or conversations. |

## Per-turn routing

| Decision | Reason |
| --- | --- |
| Bind the choice to the canonical admission and keep its prepared payload on retries. | Conversation identity, model selection and queued recovery stay together. The same logical submission cannot silently change providers. |
| Use the installed Qwen endpoint through a dedicated local gateway branch. | An ordinary Ollama agent override could still invoke auxiliary models or tools. The dedicated path sends only bounded text to loopback and uses the existing transcript pipeline. |
| Use Codex account windows for the HUD budget decision and pin the approved route. | A known exhausted window stops a HUD send. A fresh low or uncertain reading requires a confirmation for that submission. Hermes's other provider controls and approvals retain their existing scope. |
| Keep native deterministic tasks and live activation out of this checkpoint. | Delivering native commands safely still needs a persisted execution path. The isolated Qwen smoke and focused source tests preserve a useful checkpoint before the next package build. |

## Internship agent

| Decision | Reason |
| --- | --- |
| Run as a no-agent cron job. | No model usage or paid service. |
| Reuse `~/JARVIS/career`. | Filtering, memory and approval-gated drafts already existed and were tested. |
| Give the job no apply or contact path. | Applications require the owner. |
