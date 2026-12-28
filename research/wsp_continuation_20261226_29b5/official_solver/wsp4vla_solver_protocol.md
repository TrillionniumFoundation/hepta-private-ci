# WSP4VLA solver qualification, 2026-12-26

## Scope and frozen source

This is a new numerical mechanism study of the original `fit` implementation at
DSBA-Lab/WSP4VLA commit `d3696207de5e49d9a8e63f15f443beb96e433306`.
The exact fetched files and their Git blob and SHA-256 identities are recorded in
`wsp4vla_source_manifest.json`. Earlier Hepta work already reproduced the public
trial-outcome tables. Those tables will not be executed again or counted as new
evidence here.

This qualification runs synthetic features of known meaning. It is not a new
robot trial, a trading checkpoint repair, an independent empirical benchmark of
LLM editing ability, or an end-to-end model-quality evaluation. The LLM-generated
author program is fixed; there is no new external editor invocation.

## Questions and preregistered cases

1. Compare the original Cholesky solver with an independent augmented least-squares
   formulation for all three targets (`matched`, `mean_reference`, `mean_residual`)
   and protection coefficients 0 and 2. Use float64, two task groups, two changed
   copies per frame, and shared references counted once. Require maximum absolute
   difference below 1e-10, stationary residual below 1e-9, and byte-unchanged parent.
2. Test the identity condition. `matched` and `mean_residual` must return zero for
   equal clean and changed inputs. Record the nonzero update of `mean_reference`
   under heterogeneous frames; it solves a different target.
3. In a recoverable disjoint-subspace example, compare matched pairs, sign-reversed
   false pairs, mean reference, mean residual, and no protection. Record projection
   MSE, old/new decisions, retained/lost/recovered counts, and update size. Fixed
   clean and changed hold-out inputs are not used by the solver.
4. In a conflicting one-dimensional representation, run the default protected
   solver. The clean inputs are 1, changed inputs are -4, 16 frames, and the two
   output rows are [1] and [0]. Analytically the first updated row is -1/19.
   Measure target repair and original-decision loss. A full-rank clean support
   has no nonzero exact-preserving direction; requiring both positive margins on
   x=1 and x=-4 is impossible for a bias-free homogeneous linear head.
5. Compare a pooled joint update with the arithmetic mean of independently fitted
   updates. Require equality only for the pooled sufficient-statistic formulation.
   Also check task-order invariance and orthogonal input-basis equivariance.

All outcomes, including any failure of an assertion, are retained. Tolerances and
cases are fixed before execution. The source is not altered to make a test pass.
The output records actual environment, source identity, all fit calls, wall/CPU
time and classification transition counts. The numerical interpreter must have
real PyTorch; a NumPy replacement is not described as executing the original code.

## Relevance to Hepta

These cases validate an available edit mechanism and establish a counterexample
to treating a soft preservation penalty as a decision-level guarantee. Applying
the mechanism to Hepta additionally needs real paired activations, meaningful
causal corruption semantics, a pinned checkpoint and inference path, and an
independent NDU/retention evaluation. The study does not supply those missing
trading observations.

Primary sources:

- https://arxiv.org/html/2612.41035v1 (Equations 1–4; Appendix A)
- https://github.com/DSBA-Lab/WSP4VLA/blob/d3696207de5e49d9a8e63f15f443beb96e433306/wsp4vla/edit.py

