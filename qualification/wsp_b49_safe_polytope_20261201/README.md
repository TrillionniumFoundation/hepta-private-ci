# A fixed-architecture B49 edit with a finite-domain value certificate

The real fit53 Renewal checkpoint admits a nonzero **B49-only parameter edit**
that improves one original calibration graph and preserves the other. The
85/48/4 architecture, sigmoid, action selector, Q147, body and physical tables
are unchanged. This is distinct from the expanded native SIGN control program.

On the two original graphs, KEEP has exactly one occupied terminal decision
whose opposite label has positive exact KEEP advantage: OOD state 435 at tick 6.
Its occupancy is approximately 0.0256 and the advantage is 0.040599425152449076.
The constructed checkpoint flips just that action, SUBMIT1 to SUBMIT0; the other
979 actions remain identical. Its B49 displacement norm is 0.269499655898008,
within the same exact shared radius 0.6715563592406009 used by the earlier heads.

An independent checkpoint reload and four exact finite-DAG policy evaluations
verify all 980 state values are noninferior. The IID root gain is exactly zero;
the OOD root gain is 0.0010393452839026964. The complete candidate gzip SHA-256 is
`5868f3ed9ea1a3c3a14999f6f03b2c848cdaae2e2b2ececb259005e448db3827`.

## Why the earlier rank obstruction does not prohibit this edit

The previous rank-49 certificate imposed exact preservation of terminal
confidence values. This experiment preserves decisions and permits scores to
change inside their decision regions. For fixed continuation scores, let
`m=max(0, legal Q scores)` and `z=H49 B49`. The terminal scores are
`[-tanh(z/2), tanh(z/2)]` in exact sigmoid arithmetic. For `m<1`, the continuation
region is a logit interval bounded by `±2 atanh(m)`; each terminal region is a
half-line. Thus a prescribed finite action map gives linear constraints on B49.
Q and terminal-score comparisons would be nonlinear if both were freely edited.

One feasibility LP and one minimum-displacement QP produced the candidate, with
the QP reporting convergence after two iterations. There is no neural backward
pass. The inverse-logit thresholds and optimization are numerical construction,
not the safety proof. The minimum exact dyadic half-space slack is slightly
negative (about 1.4e-14 in magnitude), so we explicitly do **not** claim an exact
LP/QP feasibility certificate. The proof instead uses the reloaded checkpoint's
actual sigmoid/argmax actions and exact graph values.

For the original policy pi, independently compute every Q^pi(s,a) and V^pi(s).
Every selected new action satisfies `Q^pi(s,pi_new(s)) >= V^pi(s)`. Reverse
topological induction in the original nonnegative weighted DAG then establishes
noninferiority at every retained state. The single changed occupied terminal
also gives an exact positive root gain by occupancy times terminal advantage.

The certificate is limited to these complete old calibration graphs. It is not
a population, arbitrary-state or real-trading guarantee. A separately frozen
128-world disclosed-data migration diagnosis and a separately registered
external evaluation may measure transfer, without retuning the candidate.

The first execution failed before optimization because the source API returned
`scores, belief, logits` and the controller initially unpacked the second item
as logits. Its failure receipt is preserved. Correcting that unpacking changed
no target, constraints or selection criterion.

## Frozen migration result on the previously disclosed 128 worlds

The candidate was frozen before this diagnosis and is unchanged afterward. Both descriptive domain means are negative. This contradicts any attempt to generalize the two-graph safety certificate without further assumptions.

| Arm | IID mean gain | IID losses / 64 | OOD mean gain | OOD losses / 64 |
|---|---:|---:|---:|---:|
| KEEP | +0.0000000000 | 0 | +0.0000000000 | 0 |
| EDIT | -0.0107142301 | 9 | +0.0026021893 | 0 |
| GD128_FULL | -0.0226208926 | 28 | -0.0044036482 | 6 |
| GD128_EIGHTH | -0.0144106369 | 8 | +0.0035396893 | 0 |
| REPAIR_EDIT | -0.0077873791 | 9 | +0.0008166702 | 2 |
| REPAIR_GD128_EIGHTH | +0.0046485897 | 2 | +0.0102507582 | 0 |
| Frozen B49 action repair | -0.0036917727 | 15 | -0.0040610912 | 6 |
| Expanded native SIGN control | +0.0007690029 | 0 | +0.0506858304 | 0 |

The B49 arm has three declines larger than 0.05 in each domain; its worst IID/OOD changes are -0.14123704031218123 and -0.09. Outside calibration it changes 610 IID and 256 OOD nonterminal or stopping selections. Exact negative KEEP advantages occur at 654 and 690 states. The advantage certificate was finite-domain, and changing belief confidence can disturb stopping when moving to another graph. No parameter was retuned. Comparator aggregates are authenticated prior outputs, not newly matched whole-pipeline compute experiments.
