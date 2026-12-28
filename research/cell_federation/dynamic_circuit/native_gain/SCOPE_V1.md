# Exact native common weighted gain boundary V1

This stage adds a pure numerical Rust interface in `codex-rs/hepta-neuron`.
It closes the missing exact common-norm row comparison, provided the caller
supplies valid componentwise gains for its actual map. It does not change an
existing Cell owner or authorize execution of an artifact.

## Fixed units and inequality

Let `Q = 2^24`. The row-major matrix words `g[i,j]: u64` represent
nonnegative gains `A[i,j] = g[i,j]/Q`. Strictly positive words
`v[j]: u64` represent weights `w[j] = v[j]/Q`. The target word
`k: u32` satisfies `0 <= k < Q`, representing `kappa = k/Q`.
Dimension is the length of the weight vector and must be in `1..=256`.
The matrix must contain exactly the square of that dimension.

The comparison is the exact integer condition

`sum_j g[i,j] * v[j] <= k * v[i]`

for every row. Both sides have Q48 units. Products and sums use checked
`u128` arithmetic; no division or rounded intermediate is needed. Weights
need not sum to one, and individual gains need not be at most one.
Rejecting overflow is a conservative numerical refusal, never a proof that
the underlying mathematical map is unstable.

For any two domain points, the caller's componentwise Lipschitz premise gives

`|F_i(x)-F_i(y)| <= sum_j A[i,j] |x_j-y_j|`.

Dividing the resulting `A w` bound by positive `w_i` proves
`||F(x)-F(y)||_w <= kappa ||x-y||_w`.
A complete invariant product domain, continuity/completeness conditions and
the actual gain derivation remain caller obligations. The result concerns the
continuous proxy. A quantized update requires its own perturbation budget.

## Immutable profile and exact source binding

`WeightedGainProfileV1::new` validates dimension, positive weights and the
strict target before copying the weights. `check` takes an immutable borrow
of both this profile and the complete matrix. On success its report retains
those borrows and exact per-row sums, limits and nonnegative slack.
There is no mutable owner state or partial result publication in this API.

The same profile must be retained across versions if the common-norm theorem
is used. Different individually successful profiles do not establish a
common norm for switched maps. The external owner must bind the full profile,
matrix, domain, actual map version and any outward rounding used to derive
the gains. The report itself is not a source grant, CAS witness, worker lease,
utility decision, reward claim or proof of semantic training.

## Discovery that motivated the module

The read-only discovery inventory is pinned to root integration
`2cbd4cadb1e2bf5b3d500721f680adfc383a60c5`: 123 committed Rust source files,
then the complete crate module/reexport surface and nine relevant modules.
The bounded discovery found no native API implementing this full contract.

The existing `SparseConfig` and `PopulationSparseConfigV2` validate Q24
inhibition row sums at most Q. Their full update also contains temporal state,
threshold adaptation and hard selection. An inhibition-only bound is not a
strict common weighted gain bound for that complete update.
`MemoryCellArtifactV1::head_edit_bound` bounds uniform same-input head
output drift after fixed first-layer validation; that is a different quantity
from state Lipschitz gain. `CellStateSplitPlanV1` projects existing state
coordinates and does not establish the gain of new functions or publish them.

The first discovery preserved an absent guessed filename and broad regex
false positives. The final result uses committed source snapshots, corrected
searches and complete candidate source review; it does not infer whole-system
correctness from a keyword absence.

## Deliberate limits

This module does not compute a matrix from HMCELL3 weights or routing code,
find positive weights, optimize a spectral radius, infer a domain, check
function drift, enforce stale-input clocks, schedule updates, or alter a risk
ledger. Outward-rounded gains are necessary for using real-valued analysis;
rounding gains down can make the stated premise false.

The birth construction additionally requires retaining the old functions,
the chosen new coordinate scale and its domain. An outgoing-zero matrix alone
does not prove equality of old functions. Physical retirement additionally
requires an old-version application barrier and actual outstanding-use
quiescence. None of these conditions follows merely from a successful row
comparison.

The protocol and new native boundary tests are frozen separately before
execution. A compile or test result for this numerical stage must not be
relabeled as a new live feedback trajectory, learned topology, model training
or foundation-model result.
