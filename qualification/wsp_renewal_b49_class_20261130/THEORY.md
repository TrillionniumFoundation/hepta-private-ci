# B49 realization of terminal-direction improvement

This independent research family edits only the final belief row. It does not change the protected-B rule of the existing native/Q147 family. The original `data_contract.model_with_head(..., 'B')` explicitly permits this row mask and protects all three continuation rows. Its exact represented-word radius is

\[4\|b-b_0\|_2^2\le\|Q_0\|_F^2.\]

The original radius is computed from Q147, even for a B49 edit; it is not replaced by a radius derived from B49. All other model fields, original input encoders and original cached H are unchanged. A new independently serialized model is used. No original model file is written.

## Fixed-action classification

Original action indices are STOP=0, WAIT=1, READ=2, REPAIR=3, SUBMIT_0=4, SUBMIT_1=5. All nonterminal graph states permit actions 0,4,5. Let `m` be the largest legal, fixed continuation score, or negative infinity if none is legal. Let the antisymmetric terminal scores be `(-s,s)` with `|s|<=1`. Lowest index wins every tie.

If the original action continues, necessarily `m>0`. Keeping `|s_new|<=m` preserves the exact continuation action, including ties, because indices 1..3 precede 4,5. For `m>=1`, this is automatic. For `0<m<1`, an ideal real logistic readout would impose the slab

\[|h^Tb|\le T(m),\qquad T(m)=\log(1+m)-\log(1-m).\]

If the original action is terminal and `m>0`, new termination requires a strict `|s_new|>m`. With the desired direction `d` fixed from the stored true terminal payoffs, the ideal halfspace is `d h^Tb>T(m)`. When the true terminal payoffs are all zero, either sign is equally good; for this positive-`m` case the original submitted side is fixed before solving. This selects one convex cell and is not a proof about every possible tie cell.

If the original action is terminal and `m<=0`, termination is automatic. A nonzero true terminal payoff fixes its optimal sign; a zero true payoff needs no constraint. In particular, an old STOP action may become a correctly directed submission, provided the terminal reward does not decrease. Class means terminal versus continuation, not preservation of action 0.

## One recorded convex proposal

Each parent contributes all its original 32 GEN graphs in unchanged order. The proposal minimizes `||delta_B||^2/2` under a fixed affine system. For positive continuation thresholds the slab is shrunk by `min(1e-8,T/2)`. Terminal thresholds are increased by `1e-8`. These constants are fixed before any actual solve and are never searched or relaxed. The affine offset uses exact Fraction dot products of the original H and B words. Each resulting lower RHS is rounded toward positive infinity.

The threshold logarithms, fixed margins and numerical QP do **not** certify the actual floating-point sigmoid. They define a numerical proposal problem. The unchanged, already qualified `active_projection.solve_dual` is called once with 49 columns (its source supports 1..147). Its original limits, tolerances, exact-dependence refusal and working-set rules remain unchanged. Empty systems return KEEP without an optimizer. An abstention, failed exact radius or rejected actual gate gives no claim of infeasibility or exact minimum norm. There is no second solver, rescaling, interpolation, tolerance change or margin sweep.

## Actual acceptance and rollback

Before evaluation, the represented B49 candidate must pass the original exact shared-radius check, original protected-field and Q147 word checks, complete serialization and reloaded-head identity. Original floating scores are computed with the unchanged `strict_scores` implementation, including its 49-product reduction, clipped vector exponential and subtraction order. The original cached H, full graph ordering and baseline-array hashes are independently authenticated.

Every original continuation state must keep exactly its original action. Every original terminal state must remain terminal and obtain an optimal stored terminal payoff, hence a payoff at least as large as before. STOP and all continuation score words must remain unchanged. Actual policy DP and occupancy are then evaluated with the unchanged source. Occupancy and expense words must be equal and all F64 state values nondecreasing. Every graph and failure is retained; no tail may be hidden by accepting only improved means. Acceptance requires all 32 graphs and every model gate. Failure returns KEEP and retains the rejected candidate and work; it does not alter the original weights or authorize a rerun.

## Conditional ordered-F64 monotonicity

For the original `value_graph.evaluate` reverse-DAG loop, assume identical continuation actions and ordered edge lists, nonnegative finite probabilities, finite fee/terminal/value intermediates, and the same round-to-nearest arithmetic environment. If terminal values do not decrease, each subtraction `v_after-fee`, multiplication by a nonnegative probability, and sequential addition is monotone. Induction in reverse topological order therefore gives nondecreasing F64 values at every state. No unit-sum assumption is needed for this ordering statement. Signed zero is compared numerically for values, while occupancy and expense are checked bytewise.

The occupancy loop uses exactly the same continued nodes, edges and operation order, so it produces identical words. The expense loop then produces identical words as well. Different terminal actions have no outgoing transitions. These are source-specific premises; NaNs, overflowing intermediates, changed accumulation order or changed continuation actions invalidate the argument. The actual full-state value checks remain mandatory. This lemma does not retroactively change the frozen posterior-factorial claims.

The graph posterior is the own-law target. This study does not establish real-market truth, fresh-world generalization, production adoption, or feasibility in a family that forbids B49 edits.
