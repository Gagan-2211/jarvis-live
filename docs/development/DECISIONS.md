# Decisions

## 2026-12-14

| Decision | Reason |
| --- | --- |
| Use these five files as the shared record and keep both root agent guides identical. | Either agent can resume from the same files without redoing source discovery or relying on chat history. |
| Keep Git history local and split responsibility by checkout. | The live root had no Git metadata. Its allowlist protects private runtime state while recording JARVIS-owned launchers, the standalone router and continuity docs. The HUD source checkpoint preserves in-flight work without moving its branch or staging changes. The upstream Hermes checkout remains the backend reference. |
| Retain the existing Linux package and runtime during verification. | The launcher's prerequisites exist. Smoke-testing that package first avoids rebuilding a working install and identifies where source or packaging work is actually needed. |
| Keep classification separate from dispatch. | The pure router can be tested using synthetic inputs. Real provider selection, quota and local isolation belong at the execution boundary and need integration evidence before activation. |
| Keep the prototype's conservative budget policy. | An exact allowlist limits local guesses in `AUTO`. Missing or low allowance requires explicit per-request approval, and exhausted allowance blocks. This protects the available cloud budget while usage measurement and routing are being proven. |

The last two entries record existing prototype choices. Future changes should record the reason, affected components and verification in this file.
