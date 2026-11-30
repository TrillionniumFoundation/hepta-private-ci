# Small process fixture for connected-peer FinalUse tests

## Problem and change

The Linux connected-peer test used the very large test runner as its pinned executable. The production peer checks hash that executable while a strict authority-exchange budget is running. This adds avoidable fixture cost to a test that should exercise socket ownership, process identity and the grant exchange.

A small standalone standard-library example now owns the test socket. It receives the already prepared exact request and independently signed fixture response as files, checks the complete request, returns the response, and waits on stdin until the real authorizer's post-read check finishes. The child contains no signer. The real authorizer, token entry, issuer timeout and trust checks are unchanged.

Bazel has an explicit test-only binary and ordinary test data list. The original CLI runtime data remains present. The fixture compiles with Unix and non-Unix entry points; the connected-peer test remains Linux-only. The test resolves the exact Bazel runfile or the Cargo example path. No new Rust dependency or feature was added, so the repository's dependency lock-update condition does not apply.

## Actual validation

- The small Cargo example was built and used by the real test.
- The complete original worker-host library target passed: **98 passed, 0 skipped**.
- Scoped `just fix` including strict await lint exited 0. Target source bytes did not change; an unrelated suggestion was preserved as a patch and restored.
- Explicit repository formatting covered the Rust fixture, original test and BUILD file.
- A later review found that this repository's Bazel macro iterates `test_data_extra`; the initial list-plus-select was invalid for that macro. Only BUILD was changed to a normal list and a portable fixture, then explicitly formatted. Rust bytes did not change at this step.
- Native Bazel execution remains pending in CI. No local Bazel or Bazelisk executable was available. Cargo success is not reported as Bazel success.
- The production authorizer SHA256 remains `10f58a0d05aea618fc54f14300053b94dd8a3ac7f8cf070a02aa53a9fcea3857`. Cargo.lock is unchanged.

The first original-suite run failed because the isolated temporary path had an unprotected ancestor and excessive socket-path length. The failure is preserved. Only the isolated test TMPDIR moved to a short protected path; source, production checks and time budgets stayed unchanged.

## Source and evidence

Canonical parent: `c3b6289468df220f76e9f46b3b66959f4eacbc09`. Tested local checkpoint: `8c240e65dcd535f3e5e60ace99262da45de824fc`. Final local checkpoint: `45f44398b533f4c757971abde1ddcd4ef5c04f1a`. Final Rust formatting and the later BUILD-only correction are separately recorded; tests were not rerun merely after formatting.

[Validation identity](VALIDATION.json) pins all four final source files, the original test command and source bytes before/after execution. [The member index](EVIDENCE_MEMBERS.json) lists the 24 exact records in [the lossless raw evidence archive](final-use-issuer-evidence.tar.gz).

This is a test fixture correction. It does not claim a new production FinalUse path, a live-user adoption, or proof that every earlier intermittent CI failure had the same cause.
