# Cell journal live / cold transition validation

## Result

The original implementation acknowledged eight malformed private proposals. Six made the journal fail cold replay; one published a checkpoint different from the checkpoint reconstructed on reopening; one returned a receipt scope that replay reconstructed from the original frozen specification. The patch rejects all eight before journal append or witness update and preserves the pending inference.

The full changed crate passed: **330 tests passed, 0 skipped**. The required subsequent `just fix -p codex-hepta-neuron`, `just fmt`, and `git diff --check` all exited 0. The five final file hashes are identical to the test-time hashes and independent review hashes. No Rust tests were rerun after fix / fmt.

This is an internal persistence-consistency correction. `CellStateProposalV1` fields are crate-private; the injected faults model an implementation or adapter producing inconsistent state, rather than asserting an external caller can directly construct these proposals. This does not implement a second HIA state in the production owner or establish RSI.

## Fixed source and change

Base: `e55140041978c97454b0ba0d66f7b6b833e97850`.

Dedicated remote worktree: `pocket4:/home/alex/work/cell-fcf2-journal-20261223`.

Rust: `rustc 1.96.0 (ac68faa20 2026-05-25)`.

The shared, pure `validate_commit` reuses the cold replay transition and receipt checks. Live commit calls it after deadline settlement but before append and compares the entire recomputed checkpoint with the proposed checkpoint. Replay uses the same validator. Original `HPTACJ03`, header, and commit encoding remain unchanged; exact historical receipt replay keeps its original early return. No model or I/O is invoked by validation.

Five files, relative to repository root:

- `codex-rs/hepta-neuron/src/cell_journal.rs`
- `codex-rs/hepta-neuron/src/cell_journal_codec.rs`
- `codex-rs/hepta-neuron/src/cell_journal_transition.rs`
- `codex-rs/hepta-neuron/src/cell_journal_tests.rs`
- `codex-rs/hepta-neuron/src/cell_journal_transition_tests.rs`

Exact final source was read back from Pocket4 into `final-source/` and compared byte-for-byte with the root checkout. `RESULT.json` records all five hashes and actual execution IDs.

## Reproduce

Use a separate checkout of the fixed base. Set a working Rust 1.96.0 / nextest toolchain; invoke repository `just` recipes from `codex-rs`.

1. Apply `regression-tests.patch` at repository root.
2. Run `just test -p codex-hepta-neuron -E 'test(cell_journal::tests::transition)'` from `codex-rs`. The eight cases fail on the unmodified implementation. Actual retained execution was split into five original state/binding cases and three additional receipt metadata cases; both logs are complete.
3. Apply `production-fix.patch` at repository root.
4. Run `just test -p codex-hepta-neuron`. Actual result: 330 passed, no skipped tests.
5. Run `just fix -p codex-hepta-neuron`, then `just fmt`. Both actual commands exited 0 and did not change the tested file bytes.

`full.patch` is the combined patch for direct application. No repository push was made by this agent; publication belongs to the parent agent.

## Evidence inventory

| Evidence | Meaning |
| --- | --- |
| `raw/BASELINE_TEST.json`, `raw/baseline-tests.stderr.log` | Five behavior regressions on original production code; exit 100; actual live/cold values |
| `raw/BASELINE_METADATA.json`, `raw/baseline-metadata.stderr.log` | Three additional metadata regressions on original code; exit 100 |
| `raw/FIXED_CRATE_TEST.json`, `raw/fixed-crate-tests.stderr.log` | Full crate, 330/330 pass, exit 0 |
| `raw/FORMAT.json`, `raw/fix.*`, `raw/fmt.*`, `raw/diff-check.*` | Required checks in order, all exit 0 |
| `raw/compile-attempt-*` | Earlier test-only macro import compilation error, exit 101; **not a behavior-test failure** |
| `BASELINE_SOURCE.json` | Local base production-file identities |
| `final-source/REMOTE_SOURCE_FILES.json` | Remote final-file versions, lengths and SHA-256 |
| `INDEPENDENT_REVIEW.md` | Separate agent source review, no blocking finding; no extra test claim |
| `FILES.json` | Artifact lengths and SHA-256 |

Nextest's default local profile reran each failed behavior test once; the count is eight distinct cases, not sixteen independent failures. The additional live Sparse recomputation is bounded but real; no latency benchmark or zero-cost claim is made.
