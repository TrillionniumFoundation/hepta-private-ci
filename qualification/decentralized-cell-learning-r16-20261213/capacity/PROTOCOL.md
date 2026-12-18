# Fixed-input distinguishability diagnostic: frozen protocol

Recorded before enumerating label counts or feature/label collision groups.
Date: 2026-12-13 (America/New_York). The dataset and earlier project results
are already exposed; this is a finite descriptive diagnostic, not a fresh
generalization evaluation or new learning experiment.

Input: `hepta_r16/inputs/cases.npz`, SHA256
`118f91e31b0894d399bb940bc143cd0b8e9732f077c7219d9fbc525bfebf5bb9`.
Expected schema: `X` has 15,607 rows and 61 binary uint8 columns;
`Z[:,0]` is one of 27 labels; `Z[:,1]` contains 87 owner identities.

Question: what maximum empirical classification accuracy can any single
fixed deterministic predictor `f(X)` attain on these exact rows? The predictor
does not receive owner, time, past labels, recurrent state, or other context.
Its capacity is otherwise unlimited. An online or stateful predictor using
additional history is outside this bound.

For counts `n(x,y)`, each exact feature vector must receive one common label.
Hence the tight empirical oracle bound is `sum_x max_y n(x,y) / N`.
It is attained by an unrestricted per-vector majority lookup using all labels;
that is an in-sample mathematical oracle, not a deployment policy.

Predeclared outputs:

1. Number of distinct exact 61-bit vectors.
2. Number of vectors associated with more than one label, total rows covered
   by those conflicting classes, and unavoidable row errors
   `N - sum_x max_y n(x,y)`.
3. Tight row-weighted bound above.
4. Tight owner-equal-weight bound for the *same common predictor f(X)*:
   `(1/O) sum_x max_y sum_o n(x,o,y)/N_o`. Compare rational numbers exactly;
   do not substitute an average of independently selected owner predictors.
5. Diagnostic bounds when `(X,owner)` is made available: row-weighted
   `sum_(x,o) max_y n(x,o,y)/N`, and owner-equal-weight
   `(1/O) sum_o [sum_x max_y n(x,o,y)/N_o]`. Also report collisions and
   unavoidable row errors for this conditional representation.

Use exact byte equality on validated binary rows and integer/Fraction counts;
use no tolerance, training, parameter search, data augmentation or additional
data. Round decimal displays only after computing exact rational results.
Aggregate outputs do not need to reveal individual owner IDs or raw traces.

Verification: independent tiny exhaustive enumeration of all possible
deterministic predictors, including a case where row-majority and owner-equal
optimal labels disagree. Verify permutation invariance, uniform replication
invariance of accuracy, and that conditional `(X,owner)` bounds cannot be lower
than their `X`-only counterparts. No large replay will be rerun.

If existing R15 materials contain an identical diagnostic, mark this as
verification/extension and cite the earlier record rather than claim novelty.
