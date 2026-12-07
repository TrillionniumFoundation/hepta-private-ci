# Frozen minimal recurrent-parameter learning DEV

This follows the complete dynamic negative result and the exposed-training
observability diagnostic. It does not modify either, or resolve the old missing
sixth clock confirmation. No new state-learning check data has been generated.

## Fixed state direction, data and budgets

Three backends: HCSN, ordinary tanh, ordinary linear. Two original hidden seeds:
860201 and 860203. Every run learns one scalar theta in [0.5,1.5], initially 1,
in the same recurrent direction R(theta)=theta R0. Linear's R0 includes the
previously fixed normalization; that normalization is not recalculated with
theta. This is one tied feedback-gain parameter, not 192 independent R weights.

Use the first 64 of the original 256 exposed training trajectories 900101, and
first 64 of the original 128 validation trajectories 900103. Both use the three
original query times 0.8/1.4/2.0 seconds and actual meshes 0.025/0.0125 seconds.
The four outputs jointly predict the two existing world families. One joint
affine head has 116 coefficients; theta adds one. All input/output normalization
is frozen from theta=1. No ridge or mesh-penalty search is added: ridge=1e-4,
mesh penalty=10. The initial diagnostics' eighteen head fits/encoders are part
of the total development ledger, not free tuning; all backends received three.

## Actual learning and independent credit

Forward eligibility has no target argument and retains only the current state,
current scalar tangent, and three read checkpoints per mesh. It differentiates
constant theta over one trajectory. Updates occur between complete rollouts;
this does not claim changing parameters within a still-running episode.

At each theta, the head is the unique minimizer of the same augmented quadratic
objective A(theta) W-Y, including the ridge rows and mesh rows. A' includes the
mesh derivative and zero derivative of the fixed ridge rows. For r=AW-Y:

    (A^T A) W' = -A'^T r - A^T A' W,
    r' = A' W + A W',
    g = 2 <r,A'W>/4,
    H_GN = 2 ||r'||_F^2/4.

Use QR factors and two triangular solves for W', not an explicit inverse.
Record A's condition number, head stationarity, differentiated solve residual,
and the agreement of the complete derivative with the envelope derivative.
This accounts for reoptimized-head motion that a frozen-head curvature misses.
H_GN is a positive approximation, not a claim about the exact Hessian.

Propose delta=-0.5*g/(H_GN+1e-12), clipped to [-0.1,0.1], then project theta
to [0.5,1.5]. At most eight accepted updates, at most three backtracking trials
per update with factors 1, 0.5 and 0.25. A trial must satisfy actual-objective
Armijo descent with coefficient 1e-4 and every training time/coordinate's
coarse/fine normalized output-difference MSE <=1e-4. If all three fail, stop;
do not run dummy steps or expand the budget. Stop on |g|<=1e-12 or an unchanged
projected theta. Log every rejected trial, clipping and bound activity.

Theta=1 and every accepted iterate get one validation evaluation. Eligible
checkpoints must retain each validation view/coordinate MSE within 5%+1e-10 of
the frozen-theta reference and have validation mesh error <=1e-4. Among eligible
checkpoints, select lowest worst validation NMSE, then earlier iteration. If
none is eligible, retain theta=1 and explicitly mark the stability gap. Save
all accepted theta values, joint heads, gradients, losses and validation rows.

## Domain and slow-memory constraints

HCSN keeps the original globally admitted substeps for drive in [-30,30], so
theta updates do not clip rates or leave the probability domain. Recompute its
feedback bound at actual theta and the upper interval endpoint; the large
finite-horizon upper bound is not called contraction. Ordinary tanh has bounded
proposals; ordinary linear's proposal state infinity gain remains <=0.875.
Measured mesh constraints are empirical trajectory checks, not a uniform error
bound for every possible future input. Fine-grid probability state has more
refractory bins; actual dimensions and costs stay explicit.

The already learned ordinary Hold memory head has separate immutable ownership.
Check its digest before/after every actual head or accepted theta publication.
The read API accepts slow values and query only, excluding fast state. Recheck
its original numerical gain/rounding bound and bitwise outputs after learning.
This proves that owner's noninterference, not a global optimizer safety theorem.

## Sealed new rollouts and falsifiable success criteria

All selected theta values/heads and source hashes are sealed before starting a
new process that generates any check population. Check normal event instances
900109 and denser-event instances 900113, 128 trajectories each. Query times
are 0.9/1.6/2.4 seconds, on the two actual meshes. Denser inputs have seven
three-step writes at bins (10,22,34,46,58,70,82), independently jittered by -2..2;
initial writes and payload bounds stay identical. Both target world equations
remain encoder-independent and unchanged. This tests new instances, event
density and query times, not transfer to an unseen mathematical target family.
Check the first sixteen new trajectories' RK4-10 targets against RK4-20 within
1e-8. A failed reference check aborts assessment without changing learned heads.

Compare selected learned theta against its own frozen-theta head, and compare
all three learned backends. A utility claim requires at least 10% mean-NMSE
improvement for both world families in both event regimes, no mean-over-seeds
view/coordinate MSE above 1.05 of the corresponding frozen baseline, and each
heldout mesh error <=1e-4. HCSN-specific utility additionally requires the same
10% mean advantage over each learned ordinary control without any view/coordinate
more than 5% worse than their minimum. Report individual-seed regressions too.
There is no confidence or six-seed qualification claim. Parameter changes,
training descent, constraint satisfaction and useful heldout improvement are
four distinct outcomes; a changed theta alone is not task success or RSI.
