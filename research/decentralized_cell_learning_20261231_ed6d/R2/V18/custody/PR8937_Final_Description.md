## Why this change is needed

PR #8935 predates the c35 native-owner integration. This draft combines the reviewed source on a fixed base and repairs concrete failures observed in its normal CI: a duplicate admission method, Objective expressions referring to unavailable variables, inconsistent Worker test-crate identities, platform-specific test fixtures, stale HIA source bindings, and the zbus dependency advisory.

## Integration behavior

The initial 64-source integration retains c35's single admission permit and original deadline. Cell/history loading shares the invocation budget and rejects the unsupported CurrentMemory combination. Native capture-state storage, complete retained-byte accounting, typed replay comparisons, RunStart checks, and failure-prefix handling remain in the combined source. The original 20 research files retain their bytes.

The final repair batch changes 103 paths relative to `b38ef5db4647304d0163ad4d409d0e9b76a8cbdf`, with three additional raw stderr paths replaced by lossless compressed copies:

- Generate Cargo and Bazel locks with the original tools, resolving zbus to 6.12.0 and adding the explicit Windows test helper dependency.
- Align the Worker test variant with the existing Ledger and Intelligence test-crate identities.
- Use private Windows fixture directories, a drive-qualified authored CLI path, and the existing `cargo_bin("codex")` for the canonical runtime fixture.
- Read owner-locked fixture bytes between owner lifetimes while preserving payload comparisons, scope/fence checks, and empty regular lock-file checks. This validates post-shutdown net bytes; it does not add a live atomic snapshot guarantee.
- Run the original formatter on the final source and regenerate 54 current HIA contracts and eight inverse projections from the final inputs.
- Extend the exact NDU feature closure by its four already-enabled dependencies and bind Codespell diagnostics to explicit source identities without broad exclusions.

## Source identity

- Fixed base: `c35d156a427628d229815809c625285c86841741` on `audit/pr8935-c35-base-ed6d`.
- Final repair commit: `3b2d0c82b5ca7c85303dcf84e29bdf4e368a9795`; parent: `b38ef5db4647304d0163ad4d409d0e9b76a8cbdf`.
- Final tree: `92d833a6829845ba36829cb331993303a077052c`. All 106 changed paths and all 103 changed payloads were read back against the sealed source; the MODULE payload had already received complete remote readback and its new path identity was confirmed.
- HIA final independent review: `21aad1ec05b5dd934a3803d22d7b7eee809028b5`; 241 original members, all 74 contracts, and independent replay of all eight inverse projections verified.
- No force update or main/HIA branch merge is part of this draft.

## Actual validation and remaining gates

Cargo005 completed successfully. Bazel023 ran the original `just bazel-lock-update` to natural exit 0 in 720.273445 seconds, with successful shutdown and unchanged frozen inputs; it was not interrupted or redispatched. The final MODULE lock is `fb7c41e3dcdfe872877c5355b66be4e1f9baee12`.

The first format attempt failed while obtaining the fixed buildifier. After restoring the same version and digest, the original `just fmt` completed in the independent APFS copy: 29 Rust files and one BUILD file selected. Both the initial failure and complete formatting diff remain in the evidence.

The original HIA refresh produced 62 changed paths and 321 current fields. The before-check failed as expected, the normal write and after-check succeeded, and all 45 metadata tests passed with no skips. Module count is 189 for this fixed b38 source; newer main qualifications are separate.

Codespell's 35 local tests and exact limited-scope diagnostic check passed. Full-repository diagnostics, new Windows/Linux compilation/tests, native owner checks, and all required checks must be evaluated on this new commit. The historical b38 architecture source run passed its 1,103 test invocations, but those results are not transferred to the final repair. Historical b38 failures and the original three-method remote diagnostic's UNKNOWN outcome remain recorded.

This stays a draft pending actual qualification. Live multi-operator learning, useful-work payment eligibility, and full foundation-model capability are not established by these engineering repairs. Full source, proofs, actual logs, failures, and current CI observations are indexed in PR #8911.

## Latest normal CI observation

At 2027-01-01 13:59:30 UTC, six new runs on this exact head were queued: architecture 53148203745, typed YAML 53148203688, NDU 53148203739, native owners 53148203705, v8 53148203714, and blocking-ci 53148203747. CLA run 53148199079 reported startup_failure. No queued result is counted as passed. The run records and the actual source publication receipt are retained in the V18 evidence.
