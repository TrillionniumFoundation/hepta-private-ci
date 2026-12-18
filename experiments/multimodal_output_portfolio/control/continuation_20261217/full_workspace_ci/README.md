# Full-workspace nextest partition repair

## Observed failure

At source `65e8125f14742f2a3685ec012a3c0c842cbc7a1e`, blocking CI run
49970140787 / job 154026710291 assigned all 196 packages to shard zero.
After preparation and a cold build, nextest discovered 20,872 tests in
411 binaries. The retained log contains 14,212 PASS lines and no FAIL
line before the unchanged 3,600-second command deadline returned 124.
There is no final nextest summary; this is a timeout, not a full pass.
The other three empty plans did not establish full-workspace coverage.

## Change

Full-workspace fallback now preserves the complete Cargo workspace and feature
graph on every test shard, then adds `--partition hash:1/4` through
`hash:4/4` to the existing `just test --locked --workspace` command.
Formatting and clippy still run once on shard zero. Existing package-scoped
selection and the single-shard command remain intact. Runtime binaries are
prepared and verified for each full-workspace shard.

The original 3,600-second command deadline and nextest no-tests failure
semantics remain unchanged. All four outer jobs receive the existing
120-minute preparation/artifact budget, since each may need a cold build.

## Verification and remaining gate

The final fixed-Ruff source passed 53 actual Python regression checks
(4.492 seconds in unittest, 4.722 seconds wall) and four AST parses.
The checked formatter is Ruff 0.15.13 from the exact repository lock wheel;
its actual receipt and complete regression log are retained here.

A new dependency-free native fixture uses the actual justfile and nextest
wrapper, checks 33 tests across the complete run and all four partitions,
requires exact union and no overlap, checks unified features and ignored
tests, and requires three empty single-test buckets to remain failures.
The pinned toolchain is prepared before its bounded subprocesses.
This native fixture and the full four-shard repository run still require
the newly triggered CI; no successful native result is asserted here.
