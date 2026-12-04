# Native Replay fixture binary phase diagnosis

Run `46597540897`, Ubuntu job `142470312343`, at exact source
`904e9608d4c950d512d8b38f11b49cc1380a9150` passed all 1202 original package
tests, with 13 skips, and all five required capture/Replay/physical cases.
Scoped fix, final format and source checks passed. The qualification then failed
because a fixture executable differed from its prebuild hash. The old artifact
has no intermediate binary identities and does not name the mismatching binary;
the exact historical replacement stage therefore remains unknown.

This independent driver checks out that unchanged source and observes the two
actual Cargo-reported fixture executable paths after their original prebuild,
after compiling the same seven complete test targets, after scoped fix, and
after final format. Every command uses the original `codex-rs` working directory
and its `.cargo` configuration, original build settings and pinned temporary-root
helper. The test-target compilation explicitly receives the original `just test`
environment exports and the same manifest-only Cargo metadata strategy.

The compilation-only command is `cargo nextest list --list-type binaries-only`.
It does not enumerate tests by executing their harnesses and does not run a test
or model. It is not reported as a `just test` execution. The pinned Nextest
0.9.152 source is commit `26ebeda79b9ae1d008cf64ddb01984bcaa6e1239`, specifically
`cargo-nextest/src/dispatch/core/list.rs` and `nextest-runner/src/test_command.rs`.
The latter also shows that Nextest sets runtime `CARGO_BIN_EXE_*` paths itself;
overriding the caller environment cannot establish issuer custody by assumption.

The original Replay qualification remains failed, and its active Mac job is not
cancelled or restarted. This driver adds observations for a new build epoch;
it cannot reconstruct missing facts from the old job or qualify a product.
Complete command stdout/stderr, manifest/source identities, phase hashes and
the small issuer's actual binary bytes are preserved. The large CLI is represented
by explicit hash receipts only. No binary is executed by this driver.

Native qualification must still run through the original full seven-package
`just test` command after a justified source/custody correction. No assertion,
deadline, retry, package or required-case gate is weakened here.
