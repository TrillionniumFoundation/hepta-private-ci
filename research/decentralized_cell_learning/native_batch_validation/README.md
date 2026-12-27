# Shared-query qualification evidence

Both `head_ridge_batch` and the compatible `head_ridge_fit` wrapper built in
release mode. The package run completed **333 tests across eight binaries:
333 passed, zero skipped**. Four new cases cover complete single/batch output
equivalence and actual driver counts, incompatible contracts and duplicate Cell
IDs, query/capacity limits, and strict bounded JSON input.

The [manifest](manifest.json) records source and binary hashes, tool versions,
commands, job identities and original/published log hashes. The complete
[test log](logs/tests.stderr.log.txt) records every outcome. See the
[interface](../../../codex-rs/hepta-neuron/BATCH_RIDGE.md) for the request schema.

## Measured full cost

The independent [comparison](../results/batch_comparison.json) uses the retained
first-stage single binary and checks every head against the original primary
experiment. All measured trials pass exact parameter, digest and score checks.
The batch reports 3504 actual encoder invocations and 14016 head evaluations.

| Layout | Four sequential | Four parallel | Shared batch |
| --- | ---: | ---: | ---: |
| Centralized | 379.519 ms | 321.410 ms | 208.328 ms |
| Non-IID | 286.656 ms | 184.660 ms | 164.057 ms |

These are medians of three interleaved measured repetitions, including payload
construction, process wall time and response parsing. Common fixture preparation
is recorded separately. The centralized request shrinks from 7,628,772 to
2,154,639 bytes. Local measurements do not establish performance on other
hardware. The driver passes through fixed features; it does not run a learned
encoder. The solver and per-head action capacity are unchanged.

## Final-source accounting

`just fmt`, the locked release build, `just test`, scoped `just fix`, final
`just fmt` and scoped `just clippy` all exited zero. Buildifier ran through
genuine DotSlash 0.5.7 and the repository-pinned buildifier 8.5.1 manifest.
The shared source is declared in Bazel integration compile data; Bazel tests
were not executed in this package qualification.

Clippy automatically changed four unrelated baseline files. Each was restored
after checking its exact automatic substitution. A new test helper's `expect`
was replaced with `Result` error propagation. The
[losslessly compressed cleanup diff](post_test_lint_cleanup.diff.txt.gz) and both source hashes are
retained. Successful assertion values and production example code are unchanged.
Final tests compiled through Clippy but were not re-executed after fix/format,
following the repository instruction. The manifest distinguishes tested and
final test-source identities. Baseline/dependency warnings remain; no strict
all-warnings or complete-workspace gate is claimed.

The first-stage results and validation manifest are unchanged. The
[original single-head source](baseline_head_ridge_fit.rs.txt) is retained
byte-for-byte, matching the first-stage source hash. Complete raw statuses,
source snapshots and logs are retained separately in the operator workspace.
Published logs replace only its absolute path, retaining both log hashes.

## Repository-pinned compiler compatibility

The tests and measured binaries above used Rust/Cargo 1.99.0. A final separate
[compatibility build](pinned_toolchain_check.json) used the already-installed
repository pin, Rust/Cargo 1.96.0, in a new isolated target. The locked release
build of the library and both examples exited zero in 12.185 seconds. All eight
native source hashes still match the manifest, and source/dependency metadata
and the remote working-tree state were unchanged. The
[build log](logs/pinned_toolchain_build.stderr.log.txt) retains the existing
unused-patch warning. No tools were installed, no defaults changed, and no tests,
Clippy or inference experiments were rerun. This establishes compilation with
the pinned toolchain without relabeling the original validation or timing runs.
