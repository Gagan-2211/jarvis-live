# Development state

## 2026-12-15 browser action approvals

Step A applied manual approval mode, removed the persistent background click and type grants and preserved the configured real browser profile. Hermes preview click, type and press each require one-time consent. Gateway tests exercised denial for background type and preview click on a loopback fixture. Owner review is pending.

## 2026-12-15 internship agent

Live, daily at 09:00, four company boards, no open-web discovery. Failures and new matches raise a desktop notice.

## 2026-12-15 routing deployed

Per-turn routing is installed and live; the "not yet deployed" note below is superseded. Architecture and decisions are unchanged by the deployment.

## 2026-12-14 per-turn routing checkpoint

- The HUD source has `AUTO`, `LOCAL`, `SMART` and `DEEP THINK` controls. Its canonical submit path carries the prepared route on the original admission and preserves it when an acknowledgement is lost. No persistent model, provider or reasoning setting is changed by a routed turn.
- Local Qwen executes over the loopback Ollama API with bounded text history and no agent tools or provider fallback. An isolated real gateway test proved two turns on one durable conversation, contextual recall, replay deduplication and transcript recovery after reconnect.
- Codex source routing fixes the configured subscription model for one turn, disables provider fallback and keeps approval controls. The HUD requires confirmation for an unknown or low allowance and blocks known exhaustion. Test coverage uses synthetic usage and a stubbed model resolver. No live Codex generation was used for this milestone.
- The installed package and live gateway process are still the stable core deployment. Remaining activation work is to build one isolated candidate package, confirm the HUD-to-gateway path with the routing-enabled gateway, and deploy only after that smoke. Native deterministic execution, physical voice testing and live Codex usage measurement are still open.

## 2026-12-14 stable core implementation

- The packaged launcher pins the installed runtime. Local HUD boot now uses Hermes `gateway ensure` to attach or start. Concurrent clients for a profile share one startup request. The renderer caps automatic local reconnection and offers manual recovery. Explicit restart drains through the gateway's own lifecycle.
- The sentence-playback test has its own audio setup. It checks that selection precedes playback and that an unavailable selection yields an error without playback on the default sink. HUD audio tests verify that capture and playback use saved selections. The native speaker permission is limited to the packaged main frame.
- GPU telemetry runs a separate, slower sample cycle. Host temperature is still affected by other applications. See [test results](TEST_RESULTS.md) for measured resource use and the verified launch cases.
- The updated Linux package is installed. It connected to the existing live owner after the original HUD was closed, and the isolated package recovered both stale gateway state and a previously killed HUD. Native capture and playback on separately selected PulseAudio test devices survived a HUD restart. Physical-device and provider-backed transcription, model and speech turns remain unverified.
- The existing application data and Hermes checkout were retained. Routing stays at the standalone prototype stage. The [handoff](HANDOFF.md) records the source checkpoints and package rollback path.

## 2026-12-14 continuity baseline

- The existing CLI launcher, packaged Linux desktop launcher and Hermes runtime are present. The packaged binary, archive, runtime executable and profile configuration satisfy the desktop launcher's file checks.
- HUD source implements the desktop surface, transcript and input, approval and stop controls, host telemetry, audio device selection and streaming voice playback. The working tree includes 15 modified and 12 new source files, all preserved by the HUD checkpoint in the [handoff](HANDOFF.md).
- The standalone router supports four modes, route selection and conservative cloud approval. Its TypeScript compiles to the existing JavaScript, and all 21 policy cases passed.
- Codex and Claude Code now share this directory as the source for architecture, state, handoff, results and decisions. The live root has a local Git baseline for the launchers and router and a separate continuity documentation commit.

## Limitations at the previous continuity baseline

- The selected-speaker sentence-playback test fails in jsdom because the existing `FakeAudio` setup belongs to a sibling suite. The runtime fails on the test's real jsdom `Audio` object, which has no `setSinkId`. Real Electron speaker selection still needs a smoke test.
- The existing package was checked for file prerequisites only. Its source parity, launch, real text and voice turns, and actual device behavior remain unverified.
- The prototype has no live routing integration. Ollama availability, provider selection, strict local isolation, native execution, and real usage percentages have no end-to-end verification.

## Deferred work from the previous continuity baseline

The routing checkpoint above supersedes this baseline. See the [handoff](HANDOFF.md) for the remaining activation and verification steps.
