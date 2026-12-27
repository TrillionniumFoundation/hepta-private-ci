# Native package qualification

The release `head_ridge_fit` example built successfully, and the changed
`codex-hepta-neuron` package passed **329 tests across seven binaries, with zero
skips**, including all seven new ridge tests. The
[manifest](manifest.json) binds the base revision, source hashes, compiler
versions, retained job identities, executable digest and complete log hashes.
The [test log](logs/tests.stderr.log.txt) contains every test outcome.

## Reproduction and observed results

The source was checked out at
`0629f1bed38265c4c9adeb2f5a62d3af7efe4b1e`, with the six changed files listed in
the manifest applied. The runner was Linux x86-64 with Rust/Cargo 1.99.0,
nextest 0.9.151 and just 1.60.0. No dependency manifest or lockfile changed.

| Command | Result |
| --- | --- |
| `just fmt` | Exit 0; changed Rust files formatted before building. |
| `cargo +1.99.0 build --locked --offline --release -p codex-hepta-neuron --example head_ridge_fit` | Exit 101 because the local cache lacked `diff 0.1.13`; retained as an environment failure. |
| `cargo +1.99.0 build --locked --release -p codex-hepta-neuron --example head_ridge_fit` | Exit 0 after normal locked dependency downloads. |
| `just test --release -p codex-hepta-neuron --locked` | Exit 0; 329 passed, 0 skipped. |
| `just fix --release -p codex-hepta-neuron --locked` | Exit 0; four automatic changes in pre-existing files were inspected and restored to the pinned baseline. |
| `just fmt` | Final exit 0; the four changed Rust source files remained byte-identical to those built and tested. |
| `git diff --check` | Exit 0. |

The release build used `CARGO_BUILD_JOBS=4`, `CARGO_INCREMENTAL=0` and
`CARGO_PROFILE_RELEASE_DEBUG=0`. The temporary and target directories were
explicitly placed on the qualification workspace filesystem. The executable's
SHA256 is
`9848d0faaa660adf49aefbe072d62326e0f15087ba5f14bb875f268436be3890`.
The same executable was transferred with per-chunk and complete-file hash
verification for the [public-data experiment](../results/results.json).
Compilation time is not a training-time measurement.

## What the tests establish

The added cases exercise these numerical and integration boundaries:

- Disjoint-shard moment aggregation gives the centralized candidate when the
  global prior is applied once. A local-head averaging counterexample is retained.
- A compiled candidate runs through actual `CellHeadV1::evaluate`, while value,
  uncertainty and abstention behavior remain tied to the source template.
- A nonzero prior and affine bias follow the declared sum-loss convention.
- Incompatible objectives, numerical prior identities and template bindings are
  rejected.
- Numerically unresolved systems and continuous optima outside the native
  coefficient range fail explicitly, without coefficient clipping.
- Prior action ordering, invalid regularization strengths and the extreme finite
  regularization case follow the specified contract.
- A correlated design with several actions recovers its realizable prior and
  preserves the action-major parameter layout.

The complete package run also executes its existing unit and integration tests.
This evidence is scoped to that package; the complete Rust workspace was not
tested.

## Formatting and lint scope

`just fix` suggested `as_chunks` substitutions in four baseline files:
`src/memory_model.rs`, `src/hcsn_pen_phase.rs`, `src/task_head_native.rs` and
`tests/hcsn_pen_phase.rs`, all under `codex-rs/hepta-neuron`. Each restoration
first checked that the observed bytes equaled the pinned baseline plus exactly
the reviewed automatic substitution. Those unrelated edits are not part of the
delivered change. None of the four changed Rust files was modified by Clippy.
This records a successful scoped `just fix`; it does not claim that every
warning in the final baseline is eliminated or that a strict `-D warnings`
workspace gate passed.

The repository's formatter selects changed Rust files and specified
SDK/scripts paths. It does not select Python files under `research/`. The full
local changed-file list was checked against that selector; research Python is
therefore outside the reported `just fmt` coverage. Tests were not repeated
after the fix/format steps, following the repository instructions. Final source
hashes match the bytes used for the successful build and tests.

## Limits and evidence retention

Exact integer moment aggregation and a checked binary64 solve are separate
claims. The residual qualifies the rounded normal equations; it is not a
forward-error or statistical generalization certificate. The compiler trains
the action rows of a fixed representation. The numerical qualification does
not establish privacy, adversarial source provenance, reliable rewards, network
convergence, automatic circuit formation or foundation-model performance.

The original complete tool status records, unredacted logs and the four reviewed
automatic diffs are retained in the operator's qualification workspace. Published
logs replace only that workspace's absolute path with
`/QUALIFICATION_WORKSPACE`; the manifest includes both original and published
log hashes. Existing unused-patch and scoped-nextest metadata warnings are
preserved in the logs, as is the first offline dependency-cache failure.
