# Complete-support certificate migration

This is an artifact-only audit of one existing rational certificate. It does not run an optimizer, change a label, emit a checkpoint, or evaluate a neural network.

## Two different statements

The old fixed-desired-policy certificate has exact positive multipliers lambda_r, sum lambda_r = 1, sum lambda_r A_r = 0, and sum lambda_r b_r < 0. Its original conclusion concerns those old rows only.

The new common-Q49 outer system has already frozen rows a_l dot u <= beta_l. The safe family permits any action with nonnegative local A_KEEP; therefore the old prescribed action is not automatically required. A shared old state or feature vector does not establish that an old inequality remains necessary.

We preserve every original support term. For each r, project the 147-vector into the shared-u coordinates, v_r,j = sum_i A_r,(i,j). In the present archived certificate every support uses Q1 alone: 28 upper and 22 lower rows, with no Q-to-Q rows. Each original normal is reconstructed from archived H, not trusted from a textual claim.

If v_r = alpha_r a_l(r) with alpha_r > 0 for every original supported r, then

    sum_r lambda_r alpha_r a_l(r) = sum_r lambda_r v_r = 0.

Thus mu_l = sum_{r:l(r)=l} lambda_r alpha_r are nonnegative multipliers for actual new rows. Recompute, without inheriting the old RHS,

    B_new = sum_r lambda_r alpha_r beta_l(r).

Only B_new < 0, with all rows and identities independently verified, proves this new outer system infeasible. The first 98 objective epigraph rows are not used. The new rows have no z-coordinate, so all 49 epigraph-variable normal identities are exactly zero.

An old and a new supported row both have last coefficient in {-1,+1}, since H has bias coordinate 1. Any positive proportionality factor is consequently exactly 1. Indexing canonical exact F64 real words therefore exhausts positive-proportional matching; only +/-0 is identified as the same real zero. There is no tolerance, approximate aliasing, or unchecked hash equality. If multiple current rows share the normal, choosing their smallest exact RHS is a deterministic valid implication from the frozen system, not a new optimizer call.

## q0 translation, eta, and serialization

For the real ideal parameterization w = q0 + P u, the old row translates to v_r dot u <= b_r - A_r dot q0. Because the old weighted normal is zero, the weighted q0 translations cancel exactly. The audit checks this identity instead of assuming numerical cancellation.

Actual serialized weights are RN64(q0 + u) = q0 + P u + e, with the already frozen per-word rho bound |e_ij| <= rho_ij. A sufficient condition that one new necessary row imply an old serialized relaxed row A_r dot w <= b_raw,r + epsilon is

    alpha_r beta_l + A_r dot q0 + sum_ij |A_r,ij| rho_ij
        <= b_raw,r + epsilon.

The audit reports this separately from the ideal translated implication. Failure of this sufficient test does not prove logical nonimplication by all possible combinations of constraints.

New beta values already include the captured q0 readout, the two-program roundoff eta, possible-top-Q relaxation, and outward F64 rounding. Each selected beta is rebuilt from these archived quantities. No old fixed-policy bound is substituted for a current beta, and no roundoff margin is removed.

The direct new-certificate test remains mathematically valid even when an individual new row is weaker than its original counterpart: the conclusion then follows from the newly checked sum mu beta < 0, not from inheriting the old RHS. This distinction is explicit in the result.

## Failure and scope

If any original support has no same-direction current necessary row, the complete-support migration has not been established. Its remaining terms are not silently retained as a smaller certificate, and no numerical optimizer or arbitrary implication search is launched. A failed simple mapping is not a proof that no other certificate exists.

A successful certificate concerns the already frozen common-Q49 outer family on the old captured finite cohort, fixed B, admitted joint-norm domain and local A_KEEP>=0 sufficient safety rule. It does not exclude all Q147 edits, changed body or B, negative-local-advantage actions compensated downstream, a different native floating-point program, new worlds, or a broader full-Delta-safe family. The old LP's numerical infeasibility remains unproven unless this separate exact audit establishes its own valid certificate.
