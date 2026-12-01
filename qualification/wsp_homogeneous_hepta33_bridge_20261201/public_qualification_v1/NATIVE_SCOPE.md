# Two public Hepta33 exact-interface controls — ordinary execution draft

## What this run can establish

The five Rust source files are the unchanged 5b84f3e460e8deb3810e4d2e6a9668fcc90cfe55 interface and exact-algebra draft. This run compiles them once as one standalone test crate, then invokes exactly the two previously reviewed public tests in separate processes. There is no external Rust crate dependency and no prior test suite is compiled or invoked.

The first control checks signed-wide exact dyadics against explicit integer identities, including the least F64 subnormal, a result smaller than any F64 subnormal, 1 + 2^-1074, cancellation, and the exact largest-finite square. It also retains the four separate work prefixes for fixed bit, operation, limb and nonfinite refusals. The main successful Work record must have 11 attempted and 11 returned operations; separate refusal counters are retained in the original stdout and checked by the original test assertions.

The second control feeds one deterministic 52,894-byte public capsule through the actual 33-to-34 decoder and exact maps. It keeps b independent from sum(m), uses the due-tick observation slot, full charge recipe, successor-terminal forecast and branch-weighted fee pullback. Its hand-derived READ value is 21/32 - 87*2^-48, WAIT-then-STOP is -1/32, and the current three terminal values are zero. The original 31 map/value prefix records, five returned branch/READ/WAIT values and three controller-plan records are retained. The fixture also checks delayed completion and sensor REPAIR without claiming a physical reset.

This direct synthetic capsule does not authenticate any checkpoint or qualify the Python extraction function. Source F64 emission, normalization, charge arithmetic, full reachable-state generation, six-tick optimal compilation, FP32/FP64 lowering and Hepta quality remain outside the result. Exact-real success does not establish those properties.

## Minimal change from the previously completed public owner

The reused lifecycle source is Float v2 at f03702842493132ecd3908731f1195acd81917b1, qualification/wsp_homogeneous_roundoff_v2_20261201/run_official.py, 25,098 bytes / 8867f13449d0f1bde97ac03408b0e0818d51a7f75c17a494532965b167803a9f. Its observed run was 46658386279 / job 142680942041. That success supplies a source pattern, not qualification of the new controls.

OWNER_DELTA.diff is the complete textual delta. Necessary changes are new source paths and schema; exactly two test names and their existing stdout format; five compiled source files plus this new Python owner; removal of the unrelated exact-library rlib build; one standalone test compile; AS 1 GiB; each control 20 CPU / 60 wall and a 16 MiB file bound; and this narrower result scope. The toolchain gate, cumulative accounting, failure policy, safe member traversal and post-archive acceptance remain the same design.

The five original Rust files are not copied into a newly edited source version. The runner authenticates their original repository paths and copies the exact bytes into its new artifact source tree before compilation. It authenticates both original and staged copies after the controls.

## Compiler identity and commands

Use only the literal already-observed installed Rust 1.100.0 driver. Its whole 647,568-byte file and complete 198-byte verbose-version output must match the fixed pins before compilation. There is no rustup command, installation, alternate compiler, Cargo process, formatter, downloaded toolchain or automatic retry.

One direct rustc --test invocation builds source/lib.rs with the exact flags in NATIVE_PROTOCOL.json. Each test is then called with its full name, --exact --nocapture --test-threads=1, in the declared order. No list/probe/test-all command is added.

The rolling ubuntu-24.04 label does not authenticate a future image. The compiler gates must succeed on the actual job. The driver and version pins do not close every sysroot library, linker, libc or kernel dependency. This is not Runtime Rust 1.95 ABI, registration, deployment or production qualification.

## Limits and complete accounting

Observed cumulative limits are 200 CPU seconds and 420 wall seconds. One version command has 5 CPU / 10 wall; the one test build has 90 CPU / 180 wall; each of the two controls has 20 CPU / 60 wall. Each child receives the minimum phase and remaining cumulative allowance, integer-ceiling CPU soft limit with a one-second hard margin, 1 GiB AS, and fixed FSIZE. The build file limit is 128 MiB, the control stdout/stderr file limit is 16 MiB, the returned test ELF is at most 8 MiB, and the total retained artifact and whole ZIP are each capped at 16 MiB.

These are per-child rlimits plus a cumulative observed acceptance gate, not an instantaneous whole-process-tree quota or P_ALL supervisor claim. CPU is own process time plus waited children; wall is monotonic elapsed time starting at main entry. Python startup/import cost before that origin, final receipt/stdout/upload/job-exit tail and any unreturned descendant CPU are UNKNOWN, rather than zero.

The final cost sample occurs after source/compiler rechecks, all artifact-member hashes, compression, full ZIP read and whole SHA. RESULT.controls_complete is insufficient on its own: FINAL_ACCEPTANCE must accept the controls, whole budget and archive cap. The official job must also succeed and all returned bytes must pass an independent archive/CRC/member readback.

## Failure and persistence

Every command has an intent and returned receipt, original stdout/stderr, and actual cost prefixes. The new parser reads only original control output; it does not recompute a control or manufacture a result. Any parse/count/assertion/budget/identity failure remains a failure and stops further controls. A returned earlier control is not rerun.

A non-leaf compiler failure or command exception yields UNKNOWN command-tree cleanup. The runner does not traverse that directory for an archive and does not claim P_ALL cleanup; it leaves the prefix and emits ENVELOPE_FAILURE. Known returned native leaf failures can be safely packaged. No failed tree, stage or artifact is deleted. Archive failure records ARCHIVE_REFUSAL, and the original RESULT is never rewritten into success.

The workflow is inert in this draft. Its future active copy must require the exact repository, unique execution branch, run_number 1 and run_attempt 1. Activation requires separate root review of this envelope and full immutable source readback. Source-only authoring has performed zero compiler, control, model, private-input, entropy or provider operations.
