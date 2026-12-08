# Independent recount of the first fixed spectrum result

The retained first result is internally consistent. All 7,906 identity,
saved-bound, coverage and aggregation assertions in this independent recount
passed. The **scientific overall criterion remains false**: the three isolated
roots/DC gates, both outer characteristic-spectrum certificates and the middle
positive-real-root gate pass; the prescribed physical response checks pass
**14 of 15** cases. The high branch at frequency 16 retains its solver failure.

This review was performed after the unique authorized producer run. It neither
imports `certify_spectrum.py` nor invokes mpmath, SciPy, a root finder or a BVP
solver. The new script uses standard-library exact fractions and integer
arithmetic to examine the saved certificate and uses the saved complex response
pairs to recount their reported floating-point errors. No scientific parameter,
precision, bracket, node cap or frequency was changed.

## Identities and retained evidence

The producer result has SHA-256
`5ebe16591591669592d147b6e71082be457dbc83de1be903a53c7474983f709c`.
Its three producer identities remain:

| Role | SHA-256 |
|---|---|
| Fixed protocol | `28237aceaf11dd719733a89972db1f900e4ea9c6ea066dee80224da5705b9a55` |
| Certification scheme | `5d67c876eaf574b7365530698b50dda83a9c25145dddb036f8f25e561ad9156b` |
| Scientific producer | `f5fe7870a2e58ae9c6137dd5c6d3d8878e3a982c27f34f18c33f2e5b5a7ab1ec` |

The three frozen parent hashes also match. Original source and result hashes
were checked before and after the recount; these files were not modified.
This report complements `INDEPENDENT_INTERVAL_REVIEW.md`, which audited the
formulas, interval implementation, outward export and physical BVP signs before
execution.

## Three exact root boxes and DC classifications

Every retained midpoint equals the exact rational midpoint of its current
bracket. Each saved residual enclosure has its recorded strict sign; the
prescribed endpoint orientation determines the next bracket without ambiguity.
The trace stops at the first width at most the fixed target. The three final
boxes are disjoint, remain inside the guard and each has width
`1/1511157274518286468382720`, approximately `6.617444900424222e-25`.

| Branch index | Midpoint displayed in binary64 | Bisections | DC gain, approximately |
|---|---:|---:|---:|
| 0 | -0.9465150209707637 | 79 | 0.8144961171547382 |
| 1 | -0.017364991062580878 | 78 | 1.1071119479392695 |
| 2 | 0.5008241102463471 | 78 | 0.7977947865639290 |

The numerical display is used only to identify branches and the floating-point
BVP input. The certificate continues to bind the full rational boxes. The
recount also derives the strict DC inequalities directly from the saved
enclosures for `J` and `Q0`, rather than trusting the stored DC booleans.
The analytic at-most-three-root argument is supplied by the separately reviewed
scheme; reading the bisection logs alone does not establish that theorem.

## Outer branch certificate coverage

All saved interval pairs are ordered, canonical rational strings on the
declared directed-export grid with denominator dividing `10^30`. Both middle
partitions begin exactly at `1/100`, end exactly at `64`, and join by exact
Fraction equality. Every width and address agrees with its declared dyadic
subdivision depth. There are no gaps, overlaps or outstanding intervals.

| Branch | Accepted leaves | Processed binary-tree nodes | Maximum depth | Recorded whole-loop upper bound |
|---|---:|---:|---:|---:|
| 0 | 171 | 341 | 9 | 0.9756590695971906 |
| 2 | 108 | 215 | 12 | 0.9455687217734788 |

The node counts equal `2 * accepted_leaves - 1`; they and the maximum depths
remain within all frozen caps. Each saved whole-segment denominator is strictly
positive. Their minimum saved lower bounds are approximately `0.0013096090`
and `0.0009334144`, respectively.

For an additional arithmetic check, the recount widens the already saved
stationary and midpoint enclosures, reconstructs

`L_B = min(M2_upper/2, B0_upper/left + 2/left^2)`

and subtracts this bound times the segment half-width from the saved lower
midpoint modulus. The reconstructed denominator stays positive for every leaf.
The squared rational inequality

`(w * J_upper * Q0_upper)^2 < target^2 * denominator^2 * (1 + (50*left)^2)`

holds on all 279 leaves. Integer square-root rounding supplies a conservative
rational upper bound as a second check; no new spectral transform is evaluated.
The slightly wider replay maxima still lie strictly below the frozen `0.99`
target and agree with the displayed producer values at the shown precision.

The low-frequency denominator and target are also reconstructed from the saved
stationary bounds. For the high-frequency tail, the saved hitting-transform
bound is positive and below one, the radius premise holds, and the stored tail
upper bound is below target. An additional coarser bound using
`coth(x) <= 1 + 1/x` and `|a_H| <= alpha*Z`, together with the saved hitting
bound, gives approximately `0.004397863` and `0.019198041`; these remain safely
below target. Exact maxima and the saved gaps to one are recounted without
floating-point comparisons.

The full right-half-plane interpretation additionally uses the reviewed
analyticity/removable-zero, conjugate-symmetry and maximum-modulus arguments.
The arithmetic recount verifies their recorded finite coverage premises.

## Middle branch and physical response failure

The saved middle-branch characteristic enclosure at zero is exactly the
directed subtraction of the saved DC gain from one. Its upper endpoint is
negative; the saved enclosure at the fixed positive real point `1/100` has a
positive lower endpoint. The reported positive real characteristic root gate
therefore agrees with the retained strict-sign evidence.

All three branches retain all five fixed frequencies in their prescribed
order. For each of the 15 rows, the saved response-error formula was recounted
exactly using its two binary64 complex pairs; the convergence-status/error
gate and per-branch aggregates agree with the original result. The retained
exceptional row is:

| Field | Retained value |
|---|---|
| Branch / frequency | 2 / `16` |
| Solver status | `1` |
| Solver message | The maximum number of mesh nodes is exceeded. |
| Returned nodes | 2561 |
| Fixed maximum nodes | 5000 |
| Analytic response | `0.6829361143605596 + 1.6859215283152025 i` |
| Returned physical response | `0.5378283293241612 + 1.3277030456561776 i` |
| Scaled response error | `0.13710320527484005` |
| Recorded boundary residual | `0.11335185906579437` |
| Passed | false |

The returned count being below 5000 is consistent with a solver refusing an
adaptation that would exceed its cap. The original error, residual, status and
failure message remain present. No node-limit increase or frequency replacement
has been performed. The independent recount confirms `all_gates_pass=false`;
a passing evidence recount does not turn this scientific failure into a pass.

## Scope and costs

Saved transcendental interval values were **not re-evaluated**. Their mathematical
validity remains conditional on the independently reviewed producer and
mpmath's outward-rounding contract. The saved decimal rational endpoints can
be checked for order, grid and logical use, but the raw binary interval tuples
were not retained for a separate export-rounding replay.

The producer retained BVP response pairs, status and boundary-residual norms,
but not complete collocation states. The response errors can therefore be
recounted independently; the boundary residual itself is a retained producer
diagnostic and cannot be reconstructed from this result alone. This limitation
does not conceal the failed row.

The first producer records `2.875353407` CPU seconds and
`1.6298681099979149` wall seconds, under its documented post-import scientific
phase clock. The read-only recount took approximately `0.04622` CPU seconds and
`0.04711` wall seconds, separately recorded in its JSON. These are certificate
and audit costs, with no training-speed interpretation.

Recount source SHA-256:
`bf79e4fdbfc1bac5cb8905bf075225f7239e2eca712ec8b2a4557a61210ea89a`.
Recount result SHA-256:
`1e7d0e08635af0c708519cf67ca887d4fbef20d6997f6f37935d2846c8e88d66`.
