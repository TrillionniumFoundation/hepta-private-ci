# Explicitly keep the owner revocation fixture test-only

## Why this follow-up is needed

PR #7631's repository caller proof failed in job [141763238489](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46393930246/job/141763238489). The per-file lexical scanner saw the fixture's `LearningArtifactOwnerHost::open` call as an undeclared product caller. The helper was already reached only through a `#[cfg(test)]` parent module, but the scanner deliberately does not infer parent-module configuration across files.

## Change

Add an explicit `#[cfg(test)]` to the helper's `impl Case`. This is the only Rust source change relative to `a381f6baab6dc0eb969acd36ace17755daa02cc7`. The fixture remains compiled for tests and cannot be compiled as a product impl. No production body, caller manifest, scanner, privileged boundary, permission, assertion or threshold changes.

## Validation

- Reproduced the exact original caller-proof failure, then ran the unchanged verifier over 6,280 Rust files: `PASS_HEPTA_CALLER_CLOSED_SET`, `authorityGranted=false`.
- Original workspace command `just test --locked -p codex-hepta-learning-artifacts --retries 0`: 130 passed, 0 failed, 1 original ignored subprocess worker. The existing parent fault test still invokes that worker. Nextest 4.279 s; complete command 20.186788096 s; original test profile/features/lock, jobs=1, no profile override.
- The exact source was unchanged during native execution. Root compared 6,468 Rust and guard-related source files against the published tree; only the one annotated helper differed.
- Final `just fmt` and `just fmt --check` passed without changing that source. No tests were rerun after final formatting, following AGENTS.md. This one-line follow-up does not introduce another large-change Clippy cycle; the original component's fix/fmt observations remain in the preceding qualification.

The full CI log also records the independent Intel macOS Bazel dependency-fetch/analysis failure: `remote.buildbuddy.io` DNS resolution failed. This source correction does not establish that remote CI is green or repair its dependency service. Other jobs were cancelled by the failed workflow and are not treated as passed.

`MANIFEST.json` binds the raw red/green caller output, full CI logs, native receipt/log/source manifest, exact before/after fixture and unchanged guard sources. The archive contains observations, not production authority or proof of usefulness.
