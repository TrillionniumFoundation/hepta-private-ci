# Fixed self/cross feedback plane: TRAIN/VAL diagnosis before any learning

The aligned head outcome is frozen at 2930049a and the one-direction credit
diagnosis at 50aa88bfc2630c0ed049439c40e9a3c678ed9626.
LOCAL_LEMMA.md states the limited one-dimensional conflict precisely.
This stage performs no fresh population evaluation and promotes no state update.

## Source-defined basis and an equal actual matrix budget

PhysicalNetwork.initial returns state[batch,8,state_size]. Each of these eight
numerical populations emits three features; the flattened observation is length
24. Recurrent R has shape [target population 8, source population 8 x feature 3].
The source's linear_setup explicitly reshapes it (8,8,3). These are real
numerical state boundaries, not a new taxonomy of the seven project roles.

Self feedback is the eight diagonal source/target blocks (24 coefficients).
Cross feedback is the 168 remaining coefficients. For each frozen model, set
D_self=masked_R/||masked_R||F and D_cross=complement_R/||complement_R||F.
Fail if a block is zero rather than choosing a result-driven alternative.
Supports are disjoint, hence the two basis matrices are Frobenius orthonormal:

    R(eta)=R_base + eta_self D_self + eta_cross D_cross,
    ||R(eta)-R_base||F^2 = eta_self^2 + eta_cross^2.

Use actual effective recurrent matrices. For ordinary linear, the source's
existing fixed normalization is included in R_base and is never recomputed
after perturbation. The basis has unit effective-matrix Frobenius norm for all
backends and both seeds, so the total two-parameter perturbation norm is common.
Record base/block norms, orthogonality, effective perturbation norm and the
ordinary proposal induced gain. Frobenius norm alone is not a stability bound.

HCSN/tanh use the same frozen positive/time-consistent state map and bounded
drive. Ordinary keeps its exact single response state. Its actual proposal
infinity gain must remain <=.875 at the finite-difference probe points.
Keep all frozen geometry, input weights, bias, initial conditions, scales,
26-dimensional readout metric, ridge=1e-4 and mesh=10.

## Fixed data, derivatives and finite-difference cost

Use only first-64 original TRAIN900101/VAL900103, three original times and both
meshes, three backends and seeds860201/860203. Two parameter directions are
predeclared. Forward eligibility has no target input. Nonlinear response
eligibility differentiates both real and reference trajectories.

At eta=0, one rollout per direction on TRAIN and VAL yields the two analytic
eligibilities. Base features must replay the aligned original within 1e-12.
Build the exact augmented A/A' including ridge and mesh rows, and use QR solves
for each W' as before. On each direction's fixed +/-1e-4 parameter probes,
recompute TRAIN features and actually refit the same head, then evaluate VAL.
This independently verifies profiled TRAIN/VAL world gradients, including W'.
No epsilon search, candidate selection, validation tuning or parameter promotion.

This requires 120 checkpoint encoders: 48 per nonlinear backend and 24 ordinary.
There are 24 actual finite-difference head fits, six QR factorizations and twelve
implicit head-derivative solves. Count every call, fit, validation and cache.
The six base heads are reused, with earlier fit cost still retained.
Feature derivative tolerance is <=2e-5 relative OR <=1e-10 absolute.
Profiled world-gradient discrepancy must be <=2e-4 relative OR <=1e-7 absolute.
Record the full errors, not just booleans. The protected slow owner is checked
around fits/derivative/probe stages, every head publication and final reads.
The original scalar-gain direction has plane coordinates equal to the two
base block norms. Reconstruct its full TRAIN objective and both profiled VAL
derivatives from the new two-axis gradients and compare with the previous
verified one-dimensional record within 1e-8 absolute; this checks the physical
normalization and cell-boundary interpretation without extra rollouts.

## Common-descent cones and what qualifies as usable

For each model report separate TRAIN two-world, VAL two-world, and joint
TRAIN+VAL four-world first-order cones. Losses are the declared per-world mean
NMSE of the TRAIN-optimal regularized head. Also include the full augmented
TRAIN objective gradient in the final five-constraint cone, so a usable
direction does not trade its declared optimization objective for lower data loss.

For gradient rows g_i, strict common descent means g_i^T d<0 for every i.
Normalize nonzero rows only to find the max-min angular margin on ||d||2=1;
also report all unnormalized directional derivatives. In 2D the optimum is
among negative row directions and pairwise equality directions. Enumerate these
finite analytic candidates; no parameter rollouts are selected from the results.
A zero gradient cannot provide strict first-order descent and is reported.

A usable development direction must have angular margin >=.05 and every
projected negative derivative exceed ten times its measured central-difference
discrepancy propagated along d. This is an empirical numerical robustness rule,
not an interval proof. Empty or narrow/uncertain cones remain failed local
directions. No fresh data or finite trust-region updates are run in this stage.
Only a separately frozen subsequent learning experiment can assess a direction's
actual finite-step utility; prior view/mesh/cost and slow-owner gates stay intact.
