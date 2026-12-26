# Two reproduced failures in the frozen-feature numerical references

The earlier sealed source is unchanged. `reproduce_failures.py` records its
SHA-256 and the replacement source, and produces `NUMERICS_REPORT.json`.

## 1. Projected roundoff can become a large accepted edit

With zero weights, the same protected and target key `(1,1,1)`, and a requested
output `1e-12`, the old solver accepts an update of norm about 36,029. The
projection should vanish mathematically. Its floating-point remnant is treated
as a resolved direction because the old pseudoinverse threshold is relative to
that remnant itself. The resulting target and protected residuals happen to
lie inside the declared `1e-10`-scale tolerances, so final residual checks do not
prevent this large update. Zero update already satisfies the numerical budget.

The replacement uses `rank_atol + rank_rtol * ||K||_2`, with the original target
key matrix as the reference scale. It returns an explicit
`approximate_no_op` when the unedited output is within the declared tolerance.
This is not a claim that a contradictory nonzero target has been satisfied
exactly. Tightening the target tolerance correctly rejects this example.

The solver reports its projected singular spectrum, numerical cutoff, retained
rank and smallest resolved singular value. A caller may set a Frobenius-norm
budget. For a target key with unprotected component `1e-8`, a unit output change
requires norm `1e8`; the solver reports that conditioning and rejects the edit
when the caller budget is `1e6`. Rank truncation can reject a mathematically
feasible but unresolved direction; its error message does not label that a
mathematical impossibility.

### Acceptance uses the rounded installed weights

Independent review also identified a missing post-addition check in the first
draft of this replacement. For `W=(2**53,0)`, protected key `(1,1)`, target key
`(0,1)` and target `-1`, the computed delta is approximately `(1,-1)` and its
protected residual is `2.22e-16`. Adding it to W rounds the first component
away: the stored candidate changes the protected output by `-1`. The updated
routine computes both the target and preservation residual from the rounded
candidate. It returns that candidate as the authoritative weight matrix and
retains the algebraic delta residual separately as a diagnostic. The example
is refused at an absolute preservation tolerance of `1e-12`.

The norm budget checks both the algebraic delta and the stored increment. With
`W=(2**53,-2**53)`, target key `(1,1)`, no protected keys and target `2.1`, the
computed delta is approximately `(1.05,1.05)` with norm `1.4849`; its stored
increment is `(2,1)` with norm `2.2361`. A budget of `1.6` now refuses this
candidate even when the explicitly loose target tolerance of 1 allows it.
Changing storage dtype or key evaluation after acceptance requires a new check.

## 2. Subtractive inverse RLS can silently stop learning

For ridge 1, a one-dimensional feature `1e8` and target 1, the old inverse RLS
subtracts two values rounded to 1 and stores an inverse Gram value of zero.
The next feature `1e8` with target 3 then makes no update. The old weight remains
`1e-8`, while the batch ridge optimum is approximately `2e-8`.

The replacement stores a triangular information factor R and transformed targets
Z, with `R.T R = lambda I + X X.T` and `R.T Z = X Y.T`. Each new sample is
assimilated by Givens rotations applied to the augmented row `(x,y)`. Solving
`R W.T = Z` uses explicit triangular substitution; no matrix inverse or
subtractive inverse update is formed. The example agrees with an independent
augmented least-squares SVD reference to rounding error.

Assimilating one row costs `O(d^2 + d m)`; extracting all output weights costs
`O(d^2 m)` per update call. Memory is `O(d^2 + d m)`. These are algorithmic costs,
not a measured training speedup. For many output channels the final readout
solve remains material.

The routine stages an entire batch in copies and checks finite factors, positive
diagonal and finite readout before committing. Both nonfinite input and a finite
batch that overflows its representable factor preserve all prior state. Tests
also verify the information identities, shuffled-order agreement with batch
SVD, dependent-key compatibility, and explicit edit budgets.

## Scope

This implementation uses FP64 and frozen feature identity. It does not handle
changing encoder coordinates, data deletion, forgetting, arbitrary precision,
distributed aggregation, or an entire Hepta checkpoint. Very ill-conditioned
or unrepresentable problems can still be refused. It does not supersede the
previous exact rank-25 result for the 54 stored readout designs.

Run:

```sh
python -m unittest -v test_stable_updates.py
python reproduce_failures.py
```
