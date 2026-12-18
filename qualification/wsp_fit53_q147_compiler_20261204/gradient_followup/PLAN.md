# Prospective information-matched Q147 gradient comparator

## Prior information and fixed task

The normalized stored-law graph, all 792 States, original fit53 checkpoint,
accepted B49 endpoint and the now-qualified Q147 LP result have been disclosed.
The LP exactly passes the original action margin and its one native evaluation
matches its fixed targets. This follow-up is not a blind holdout. It tests
whether a fixed first-order fit of the same affine task can match that quality.
The previously disclosed raw-law appended-Q147 experiment is a different
branch and is not rerun or reclassified.

Use the primary Q147 plan cd16cfc34e1cd1de74aaa0f25210911aca797d581bdeba7decd263b9c62eb419
and its 651 action constraints, already independently reconstructed without
importing primary modules. The targets are the fixed effective-action policy
from its normalized finite-DAG dynamic program. The effective actions include
the single best fixed terminal score and every legal continuation. No target,
margin, budget or competitor may be chosen after seeing gradient results.

Keep the accepted B49 head, original 85-to-48 encoder, all non-network fields
and T/C tables fixed. Only the three continuation affine rows and biases may
change: 147 coordinates ordered [48 weights, bias] for each of WAIT/READ/REPAIR.
Their source parameter values are the original Q heads, unchanged by B49.
Initialize displacement d=0. The accepted Q147 LP candidate is not read by
the training-input builder or optimizer and is never a teacher or warm start.
The actual edit domain is indices 4128..4271 plus 4320, 4321 and 4322 in the
4324-word network, with 4177 words protected relative to the B49 source.

## Fixed convex first-order fit

The matrix A contains the represented F64 coefficients of the 651 primary
action rows; the input builder verifies that conversion is exact. The internal
b vector rounds the primary exact 2*delta right-hand sides downward to F64,
matching the LP's conversion. The final right-hand sides remain the original
exact delta constraints. Delta is 2^-20. The parameter set is

    C = {d: ||d||_infinity <= 16 and ||d||_1 <= 128}.

Minimize the squared-hinge violation objective

    f(d) = ||max(A d - b,0)||_2^2 / (2*651),
    grad f(d) = A.T @ max(A d - b,0) / 651.

Choose L deterministically as the smallest power of two at least
sum(A_ij^2)/651, using exact rational represented-word arithmetic. This
Frobenius bound dominates the gradient Lipschitz constant. It is an input-
derived safety bound, not a searched learning rate.

Run one standard projected FISTA recurrence with fixed step 1/L, x=y=0 and
t=1; t_next=(1+sqrt(1+4*t*t))/2. Use the same numerical projection as the
accepted B49 comparator: clip magnitudes at 16 and, if their sum exceeds 128,
64 bisection steps on the common L1 soft-threshold, then restore signs.
Projection is a proposal generator; no exact-projection machine rate is
claimed. There is no restart, line search, random seed search or LP warm start.

Use NumPy F64, one BLAS thread enforced and observed by threadpoolctl. Permit
at most 1,000,000 iterations and a 300-second cooperative training cap. Every
1000 iterations, inspect only the current projected iterate. Stop at the first
checkpoint whose maximum positive internal residual is at most delta/4;
otherwise retain the last iterate at the cap. Do not select an earlier best
iterate. Record the same objective, residual, gradient/norm and cost trajectory
as in the B49 comparator.

Before the one fit, central finite differences at the origin check all 147
gradient coordinates with epsilon 2^-24 and maximum discrepancy bound
L*epsilon+1e-9. Three fixed projection controls cover an already feasible
linspace, 147 equal magnitudes 20 and a signed two-coordinate box corner.
Missing dependencies, malformed inputs or failed controls stop this sealed
attempt before fitting. Require exact A shape (651,147), 651 internal and
final bounds and 147 initial words; no truncated zip may shrink certification.

## Endpoint and model quality checks

Serialize and reload all 147 final F64 words. Compute effective new-minus-old
differences as exact rationals. Check all original-delta action constraints,
L1/infinity budgets and the protected words/non-network values. Compute the
same rounded internal squared-hinge objective exactly. Nonnegativity alone
gives global objective gap <= f(endpoint). Do not initially assert its optimum
is zero from a floating LP result: the prior serialized LP has tiny internal
2*delta violations. A zero exact gradient loss, if observed, would itself be
a bounded feasible witness of the zero optimum. The already fixed LP reference
can be evaluated after training, outside the optimizer, on the same A/b words.

If the final serialized candidate is finite and budget-valid, perform exactly
one fixed-candidate native comparison, even if it fails the stricter final
action margin. No second candidate is selected from that native result. The
exact qualified reader will compare this candidate against both the original
checkpoint and the accepted B49 checkpoint, on the two full public schedules.
Require all state/branch identities and protected encoder/Belief behavior;
record every target mismatch and complete normalized-DAG policy value. Run the
original CI full owner once against the original source with research cost
zero, minimum gain zero, unchanged quality guard and full artifact restore.
The owner's radius 128 applies to the combined change from the original
checkpoint; the Q-only L1/infinity budgets are relative to fixed B49. Check
the full combined squared L2 radius independently rather than assuming that
the Q budget implies it. A failed combined-radius gate is retained, not relaxed.
Never activate a model or modify a live pointer. A guard rejection remains
a rejection even if root value increases. Retain all failures.

The LP minimizes L1 under action constraints; this comparator minimizes convex
hinge violation under the same budgets. They share the finite action task but
not the L1 secondary objective. This is not full-network CE training or a
statement that every gradient optimizer behaves this way.

## Execution route and disclosure

Use the current cloud executor CPU directly under the already authorized
execution-route amendment. The earlier Colab allocation_unknown and Kaggle
MAY_HAVE_BEEN_SENT/HTTP499 with reconciliation403 ledgers remain retained and
unresolved. Do not reallocate, resubmit, change account/request keys or cancel
unproven sessions for this follow-up. No fitting occurs on ROG and no GPU is
requested. ROG is used only for the already qualified isolated native binaries.
This run is prospectively the only observable Q147 gradient comparator; it
does not settle the historical unknown B49 provider effect.

Keep separate timing for input binding, arithmetic preparation, optimizer,
serialization/exact checks and native validation. Prior common graph/feature
construction, mathematical derivation, compiled binaries and failed provider
attempts are not hidden inside an optimizer-speed claim. Source/plan/input
hashes must be sealed before any Q147 gradient update. Historical test exposure,
two disclosed worlds, stored-T/C endpoint semantics, uncalibrated research
cost and lack of production adoption remain explicit limitations.

The recurrence follows Beck and Teboulle (2009), SIAM J Imaging Sciences 2(1),
183-202, https://doi.org/10.1137/080716542 ; its ideal convergence result is
not a substitute for the exact endpoint or native finite-domain checks.
