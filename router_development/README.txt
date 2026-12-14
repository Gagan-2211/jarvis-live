JARVIS router stage 10.2 — isolated policy prototype

This package does not install or activate anything in JARVIS. It contains a TypeScript pure decision function and compiled CommonJS version, local tests, and a read-only source collector. Run node test.cjs from this folder. To recompile: tsc --strict --target ES2020 --module commonjs --outDir build routing-policy.ts

Policy tests use synthetic capability/usage values; they do not prove provider isolation, actual model execution, native command handling or quota measurement. AUTO uses a narrow exact allowlist; ambiguous requests go to cloud if permitted. LOCAL refuses requests requiring live research or unsupported attachments; strict cloud isolation must be proven by integration before enabling it. For this prototype, cloud requests require confirmation below 25% or with unknown/stale usage; this is deliberately more conservative than the originally proposed graduated thresholds. No automatic reset or purchase. No network, credentials, or model calls in tests.

Run python3 collect_gateway.py to export source required for integration. Review the archive before uploading. It collects source only, not runtime credentials, configuration, memory or logs. No modification to installed application.
