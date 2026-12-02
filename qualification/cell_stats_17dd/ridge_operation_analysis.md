# Fixed-feature arithmetic comparison

The script `ridge_operation_counts.py` enumerates 72 bounded cases and separately
counts the inner loops to check the formulas. Its run took 0.032 seconds. This
is source-level operation counting; no model was downloaded or trained. Results
are in `ridge_operation_counts.csv`, `ridge_operation_crossovers.csv`, and the
source-bound `ridge_operation_counts.json` receipt.

## Equal objectives and publication cadence

Let `p=d+1` include affine bias, `k=action_width+1` include learned value, and
`n≤256` be the final row count. All data, targets, and the immutable parent are
fixed. Let m equal-size shards arrive in sequence. The final solution has one
ridge prior, regardless of when intermediate candidates are computed.

The current source's counted multiply/accumulate terms are:

\[
A=p(p+k),\qquad
F=kp+\frac{p^3-p}{6}+(p+k)p(2p-1).
\]

A is one row's full Gram/RHS accumulation. F covers the parent RHS term,
Cholesky inner products, p inverse columns and k target triangular solves,
and their residual products. This follows the receipt's convention, not CPU
instructions. Scaling, division, square roots, scalar sums, allocation, hashing,
sorting, Q24 freezing, encoding, target generation and transport are excluded.

| Schedule | FP64 counted MAC terms | i128 counted MAC terms | Checked i128 merge additions |
|---|---:|---:|---:|
| Rebuild the entire prefix and fit on each arrival | `n(m+1)A/2 + mF` | 0 | 0 |
| Cache/merge stats and fit on each arrival | `mF` | `nA` | `(m−1)A` |
| Cache/merge stats and fit once after all arrivals | `F` | `nA` | `(m−1)A` |
| One final centralized batch | `nA+F` | 0 | 0 |

The first two rows have the same publication cadence. The last two rows also
have the same cadence. Comparing the first with the third removes intermediate
outputs and therefore changes the latency service. A single final centralized
batch already touches each sample once: partitioning does not reduce its
arithmetic work, and introduces merge additions. Distribution may change wall
time or data locality, which these counts do not measure.

This comparison does not fit each new shard around the previously fitted parent.
That operation changes the prior and discards old curvature, so it generally
has a different final objective (see the scalar counterexample in the proof).

## Concrete bounded case and crossovers

For `n=256,d=64,k=17,m=8`, `p=65,A=5,330,F=734,435`:

- Repeated prefix batch: 12,015,640 FP64 counted terms.
- Cached moments with every-prefix fit: 1,364,480 i128 MAC terms, 37,310 checked
  i128 additions, and 5,875,480 FP64 counted terms.
- Cached moments with final-only fit: the same integer work plus 734,435 FP64 terms.
- A single final batch: 2,098,915 FP64 counted terms.

Only an artificial equal-unit cost model makes the first pair's ratio 1.651.
That number is **not a measured speedup**. If an i128 MAC costs r FP64 MAC units
and a checked merge-add costs a units, same-cadence arithmetic benefits require

\[
r<\frac{m+1}{2}-\frac{(m-1)a}{n}.
\]

At a=1 the example threshold is r<4.47265625, before all nonarithmetic costs.
The final-only comparison instead needs `r<1−(m−1)a/n`; consequently no benefit
follows if integer accumulation costs at least its FP64 counterpart.

The count crossover `n=ceil(F/A)` says when data accumulation reaches one full
solve/diagnostic pass. It does not equate hardware costs:

| Non-bias features d | k=2 | k=5 | k=17 |
|---|---:|---:|---:|
| 4 | 10 rows | 10 rows | 10 rows |
| 16 | 36 rows | 36 rows | 35 rows |
| 32 | 71 rows | 70 rows | 69 rows |
| 64 | 140 rows | 140 rows | 138 rows |

At low n and high d, repeated full diagnostics dominate this count; eliminating
repeated matrix construction cannot remove them. At larger n, caching moments
removes substantial repeated work. For tiny d, actual row validation and hashing
may dominate despite the favorable arithmetic ratio. A hardware-optimal n/d/k
cannot be selected from this operation model alone.

## Next bounded optimization supported by the algebra

Exact Gram symmetry allows an upper-triangle representation. The data term
would change from `p²+kp` to `p(p+1)/2+kp`, with an exact mirror before solving.
At d=64,k=17 that is 5,330 to 3,250 products per row (39.0% fewer data products).
The current prototype retains the simple full matrix, and this optimization
has not been implemented or timed. The p inverse-column diagnostic is a larger
cubic term; dropping it would change the solver's qualification, so it is not a
free optimization. Square-root updates plus periodic diagnostics need separate
stability and state-recovery validation.

The new fit receipt excludes already-completed integer construction and merge.
No result here turns that receipt into an end-to-end speed claim.
