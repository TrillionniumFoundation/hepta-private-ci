# Population update qualification, 2026-12-30

## Result and exact scope

**395 tests run, 395 passed, 0 skipped.** The command exited 0. Nextest's test phase took 43.667 seconds. One existing trained-prediction test was marked slow and passed in 40.335 seconds. The four added population tests all appear individually in [original-lock-test.log](original-lock-test.log) and [RESULT.json](RESULT.json).

This qualifies the `codex-hepta-neuron` package in a source-identical three-crate workspace containing `hepta-neuron`, `hepta-types`, and `hepta-infer-core`. It does **not** certify the full original workspace, Agentd production wiring, an actual training job, or RSI task gains. The other two crates were compiled as dependencies; their independent test suites were not requested.

The original workspace attempts failed during dependency resolution/fetch before target tests ran. [FORMAL_WORKSPACE_ATTEMPTS.json](FORMAL_WORKSPACE_ATTEMPTS.json) is a summary transcribed from observed tool output, explicitly not a retained raw log. The offline attempt lacked the pinned crossterm Git revision; the online attempt encountered `No space left on device` fetching the unrelated workspace `rules_rust`/runfiles dependency.

## Source, dependencies and configuration

- [TEST_SOURCE_IDENTITY.json](TEST_SOURCE_IDENTITY.json) records SHA-256 and byte identity for all 254 source/package/fixture files copied from the working tree before the final test.
- [HARNESS_SUPPORT_IDENTITY.json](HARNESS_SUPPORT_IDENTITY.json) verifies the original justfile, nextest wrapper, shell wrapper and Rust toolchain file. It also verifies the original workspace Cargo.toml, Cargo.lock and nextest configuration remained byte-identical to baseline `adb081b28a1daa46552f022510e37db7a520270b`.
- [LOCK_PROJECTION.json](LOCK_PROJECTION.json) verifies each of the 24 registry dependencies has the exact name, version, source and checksum present in the original lock. This is a projection, not a newly updated dependency set.
- [HARNESS_Cargo.toml.gz](HARNESS_Cargo.toml.gz), [HARNESS_Cargo.lock](HARNESS_Cargo.lock) and [HARNESS_nextest.toml.gz](HARNESS_nextest.toml.gz) retain the exact qualification configuration. The two TOML snapshots are losslessly compressed to preserve original trailing blank lines without treating frozen data as newly formatted source; the reproduction script restores the original bytes. Package manifests were unchanged. Workspace package metadata, the four inherited dependency declarations, workspace lints and build profiles were retained.
- [CONFIG_SCOPE.json](CONFIG_SCOPE.json) lists the removed nextest overrides whose packages are absent from the projected workspace. No target-package override, timeout or assertion was relaxed. Original repository configuration was untouched.

The first `cargo generate-lockfile` attempt changed dependency versions. Its 394-test diagnostic run passed, but it is not used as original-lock evidence. The drift is explicit in [DIAGNOSTIC_DRIFT.json](DIAGNOSTIC_DRIFT.json) and [diagnostic-drift-test.log](diagnostic-drift-test.log). The original lock was then restored and projected with `cargo update --workspace --offline`, which retained every selected dependency identity.

The first original-lock compilation received SIGKILL in rustc's lib-test process. [original-lock-test-sigkill.log](original-lock-test-sigkill.log) preserves it. No compiler semantic error preceded that termination; its exact cause was not established because the queried cgroup counters were unavailable. Only this task's generated incremental cache was removed (526,720,447 bytes), and the same command was continued with one build job and incremental compilation disabled. [RESOURCE_RETRY.json](RESOURCE_RETRY.json) records the resource adjustment.

## Executed command

Working directory: `/tmp/hepta-cell-0a2c-qualification/source/codex-rs`.

```bash
CARGO_HOME=/tmp/hepta-cell-0a2c-qualification/cargo-home \
CARGO_TARGET_DIR=/tmp/hepta-cell-0a2c-qualification/target \
CARGO_BUILD_JOBS=1 CARGO_INCREMENTAL=0 \
just test -p codex-hepta-neuron --locked --offline --retries 0
```

The command used Rust/cargo 1.96.0, just 1.60.0 and cargo-nextest 0.9.155. Their exact build identities are in RESULT.json. The original just wrapper selected nextest profile `local` and `RUST_MIN_STACK=8388608`; the wrapper's defaults were retained. There were seven test binaries. No source tests were skipped.

## Reproduce the qualified crate scope

Use the final tree carrying the source identities in this directory. The preparation script refuses to overwrite an existing destination or accept mismatched package source. It copies the three complete original packages and the frozen harness metadata; it does not build or execute anything.

```bash
python3 research/cell_system_review_20261230/rust_validation/prepare_harness.py \
  /tmp/hepta-cell-validation-replay
cd /tmp/hepta-cell-validation-replay/codex-rs
CARGO_BUILD_JOBS=1 CARGO_INCREMENTAL=0 \
just test -p codex-hepta-neuron --locked --retries 0
```

Install/use the pinned Rust toolchain plus just and cargo-nextest as recorded above. A fresh Cargo cache requires downloading the exact registry packages; add `--offline` only when they are present. The script uses the final post-format source identity. The pre-test identity and any subsequent fix/format differences remain separately recorded, following the repository instruction not to rerun tests after fix/fmt.

## Post-test lint and formatting

The scoped `just fix -p codex-hepta-neuron --locked --offline --allow-no-vcs` exited 0 in the qualification harness. The original repository's `just fmt` exited 0. Neither command changed any of the 254 package files: the final source is byte-identical to the tested source. No tests were rerun after fix/fmt, as required by AGENTS.md.

The lint run retains existing warnings in integration/unit tests and is **not** a warning-free result. See [fix.log](fix.log), [FIX_RESULT.json](FIX_RESULT.json), [fmt.log](fmt.log), [POST_TEST.json](POST_TEST.json), and [FINAL_SOURCE_IDENTITY.json](FINAL_SOURCE_IDENTITY.json). `fmt.log` and `POST_TEST.diff` are empty because formatting produced no output or source differences.

## What the new tests establish

The original owner is used for a mixed Sparse/Temporal V1/V2 run; NoUpdate and Candidate are returned without adopting anything. Scope/bundle mismatches reject before the learner. Role update modes survive reopen. A durable parent fence blocks proposals after reopen. After an explicit frontier reset, requests naming the old frontier reject before the learner, while the current frontier can propose a Candidate with the original frozen definition table.

These paths use real file journals, independent witnesses, kernel steps, resets and cold reopen. The learner itself is a recording test implementation. Therefore the tests establish integration and state-contract behavior, not a learned model improvement or production learning deployment.
