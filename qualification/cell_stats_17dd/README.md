# Fixed-feature Cell ridge statistics qualification

Base: `976a066054d7ced46319d8a3d60373b250a46859` (#7972).
Prototype: `7888953`, branch `research/cell-ridge-statistics-20261202-17dd`.

This is a bounded conditional research primitive. It supplies exact integer
data-statistic merge for an unchanged affine feature map and parent. It does
not claim a new foundation model, decentralized source admission, useful-work
rewards, a learned encoder, or replacement of general nonlinear training.

## API and invariants

`CellHeadRidgeStatisticsV1::from_samples(parent, rows)` validates all borrowed
inputs before allocating matrices or cloning data. It admits 1–256 unit-weight
rows, 1–64 non-bias features, and the parent's action plus value targets.

`merge(&mut self, other)` requires the exact immutable parent, including its
generation and encoder identity. It rejects duplicate event IDs and row-budget
overflow before constructing the staged matrices. Checked-add failures also
leave the original complete statistics unchanged. Equal inputs under different
event IDs remain legal; a caller-provided ID does not prove an independent user.

Data Gram and RHS entries, including affine bias, use Q48 i128 accumulation.
For the admitted ranges each complete entry has magnitude at most
`256 × (8 × 2^24)^2 = 2^62`, so legal inputs cannot overflow i128. Row commitments
bind row ID, asserted source, input and feature content, and targets. Sorting
these commitments gives identical aggregate identity for reordered rows and
partitions. Content commitments do not establish provenance truth or consent.

`fit(parent, plan)` converts aggregate moments to FP64 once, adds the parent
ridge once, and reuses the existing qualified Cholesky solver and Q24 artifact
format. It retains the frozen uncertainty output. Its profile is
`cell-head-affine-ridge-statistics-i128-f64-q24-v1`; the older per-row FP64
profile is unchanged. The profiles need not give identical artifacts at all
FP rounding boundaries. All result receipts remain `DENY_ALL`.

Stats construction and merge occur **outside** the fit receipt's timing and
multiply-add budget. That receipt is not end-to-end training cost. No network
serialization, arbitrary weights, anchors, forgetting, cross-generation rebase,
adoption, reward minting, or live runtime integration is introduced.

## Native validation

An independent desktop source tree and independent Cargo target were used.
Commands, actual stdout, and source hashes are preserved here:

| Command | Result | Wall time |
|---|---|---:|
| `just test -p codex-hepta-neuron --offline --test-threads 2` | 292 passed; 0 skipped | 155.982 s |
| `just fix -p codex-hepta-neuron --offline` | exit 0; no source change | 15.928 s |
| `just fmt` | exit 0; no source change | 0.826 s |

Nextest's execution summary is 118.719 s; total command time includes build and
setup. The five new native tests exercise actual split/merge/fitting and cold
Q24 artifact inference, prior-once behavior, canonical identities with equal
inputs, transactional rejection, and size/budget preflight. The whole crate
suite also passed. No tests were rerun after fix/fmt, per the repository workflow.

Clippy reported an existing `runtime_bound_tests.rs:207` type-complexity warning
and the workspace's unused `imbl` patch warning. It reported no new prototype
warning. Test-before, test-after, fix-after, fmt-after, and final local source
hashes are identical:

| File in `codex-rs/hepta-neuron/src` | SHA-256 |
|---|---|
| `cell_head_ridge.rs` | `62b0945a646a5a701e76051095cf1db10bdc7b846231848ca2be86bf790ad4b5` |
| `cell_head_ridge_statistics.rs` | `603429155565c0c3618013188e35263156860d4807290fffeee5ac726a3c0b0f` |
| `cell_head_ridge_statistics_tests.rs` | `212d64fdff3d6b6412f087bbb93dd7bb410e67cf1069dcd13debeb9b84d8ab55` |
| `lib.rs` | `93008fb29cb3509147a392bf89aa44438e2bbe813df2094238e4e99629bb38d8` |

Evidence: `native-test.json`, `native-test.log`, `fix-fmt.json`, `fix.log`,
and the empty successful `fmt.log`. These receipts bind the four changed code
files to the executed build; they are local qualification records, not chain
admission or independent source attestations.

## Mathematical checks

`rls_cell_math_proof_20261202.md` derives weighted fixed-feature ridge merge,
RLS equivalence, common-prior subtraction, forgetting-clock alignment, and
cache transport conditions. It includes minimal counterexamples for delta/P
averaging, duplicate ridge, repeated current-parent fitting, and nonlinear
ReLU cache reconstruction from old second moments.

Run the short deterministic numerical check from the repository root:

```sh
OPENBLAS_NUM_THREADS=1 python qualification/cell_stats_17dd/rls_cell_math_check.py --output qualification/cell_stats_17dd/rls_cell_math_results.json
```

Sixteen seeds and 48 RLS orders give maximum batch/merge error `2.78e-16` and
batch/RLS error `6.31e-16`. The Q24 demonstration measures rounding against a
computed FP64 reference. Strict error relative to the true optimum also requires
solver and matrix-construction error bounds; the existing FP64 diagnostics are
not interval certificates. See the separate derivation in section 8 of the proof.

`ridge_operation_analysis.md` compares repeated-prefix batch fitting with
statistics caching under matching publication schedules. The 72-case script
counts exact loop terms and preserves integer versus FP64 operation categories;
it does not measure end-to-end speed or choose a hardware-optimal configuration.
