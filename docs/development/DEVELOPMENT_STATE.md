# Development state

## 2026-12-14 continuity baseline

- The existing CLI launcher, packaged Linux desktop launcher and Hermes runtime are present. The packaged binary, archive, runtime executable and profile configuration satisfy the desktop launcher's file checks.
- HUD source implements the desktop surface, transcript and input, approval and stop controls, host telemetry, audio device selection and streaming voice playback. The working tree includes 15 modified and 12 new source files, all preserved by the HUD checkpoint in the [handoff](HANDOFF.md).
- The standalone router supports four modes, route selection and conservative cloud approval. Its TypeScript compiles to the existing JavaScript, and all 21 policy cases passed.
- Codex and Claude Code now share this directory as the source for architecture, state, handoff, results and decisions. The live root has a local Git baseline for the launchers and router and a separate continuity documentation commit.

## Open issues

- The selected-speaker sentence-playback test fails in jsdom because the existing `FakeAudio` setup belongs to a sibling suite. The runtime fails on the test's real jsdom `Audio` object, which has no `setSinkId`. Real Electron speaker selection still needs a smoke test.
- The existing package was checked for file prerequisites only. Its source parity, launch, real text and voice turns, and actual device behavior remain unverified.
- The prototype has no live routing integration. Ollama availability, provider selection, strict local isolation, native execution, and real usage percentages have no end-to-end verification.

## Next milestones

1. Stabilise voice verification. Reuse `FakeAudio` in the sentence-playback suite with scoped setup and teardown. Rerun the isolated case, focused suite and desktop typecheck. Then smoke-test the existing package before deciding whether a rebuild is needed.
2. Trace the existing desktop submission and backend admission path once, starting at the files listed in the [handoff](HANDOFF.md). Prove per-turn model/provider selection and usage freshness with a temporary Hermes profile and test doubles.
3. Keep the current launch path as the default while testing opt-in routing. Verify that strict local works without cloud or hosted tool activity, that approvals are bound to the exact request, and that unavailable or exhausted routes yield the intended result. Record the evidence before enabling live routing.
