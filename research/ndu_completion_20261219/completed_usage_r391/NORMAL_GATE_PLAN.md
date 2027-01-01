# Normal gate plan — UNRUN

Base: 8835664f9220e3d598daf6cfa5aa5d1f5d7916ae. Apply the three exact existing before files and the two absent new paths only. All other checkout files, lock, features and sandbox behavior remain at this full source base unless Root separately qualifies a later exact applicability join.

Commands from the complete isolated repository checkout, in this order:
1. `just test --locked -p codex-core`
2. `just test --locked`
3. `just fix --locked -p codex-core`
4. `just fmt`

Both TEST gates must succeed before FIX/FMT. No automatic post-FIX/FMT test rerun. These commands use the repository's original justfile, run-nextest.py, just-shell.py, local nextest profile and no-fail-fast behavior. Retain all existing retries and timeout policy. Toolchain remains1.96.0 with clippy/rustfmt/rust-src; Cargo.lock remains a85fff734f48c1661b2ebb6c98e167c55f8756ac. No custom feature/menu/filter/sandbox relaxation, cargo test substitute, helper skip, CI alteration or lock rewrite is authorized by this SOURCE_ONLY packet.

Real core/full runtime prerequisites and executable helpers must be verified at the eventual owner. An earlier failure or success from unrelated b336/448/c43 trees does not qualify this base. Root owns concrete resource admission and actual H execution; this packet issues no H request. Preserve actual command, complete stdout/stderr, actual final job status, source-before/after identity, and tested/final diffs. A skipped loopback test does not demonstrate its intended regression.

The changes are core-only but reach ordinary agent execution. The complete core integration suite includes existing rollout_budget and the new tests appended there. Two private unit tests are registered via the new turn child module. The old session/tests.rs contributor test remains byte-identical. Root's earlier state/rollout/thread-store/hooks actual results are not this candidate's Rust test results.
