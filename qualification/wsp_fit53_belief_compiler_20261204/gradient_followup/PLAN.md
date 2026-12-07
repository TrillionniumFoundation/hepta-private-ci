# Prospective information-matched fit53 B49 gradient comparator

## Scope and information already observed

This is a new comparator to the already accepted bounded Belief-head LP edit.
The original trained fit53 checkpoint, two disclosed worlds, 792 native hidden
vectors, fixed terminal-permutation action targets, native sigmoid transition
table and complete prior LP/native results are known. This is not a blind or
new-holdout evaluation. It uses no new worlds or encoder training and must not
be described as a full-network CE benchmark.

The prior raw-law analytic-Q147 package was read before this plan. Its inner
candidate matched 17 prefix targets and reached both root oracles while harming
3 and 8 other States; both inner and outer native candidates were rejected.
The package does not contain an equivalent 792-constraint B49 gradient baseline.
This comparator does not rerun that older Q147 experiment.

## Same task, same parameter domain

Use exactly the safety successor's 1018 action inequalities over 49 Belief
coordinates. A and b are the represented F64 first 49 columns and action rows
of its sealed `LP_FLOAT_MATRICES.npz`. The right-hand sides reserve internal
logit margin 2*delta, delta = 2^-20. The final acceptance constraints still
use the original delta and exact rational evaluation on reloaded F64 words.
Editable indices are 4272..4319 and 4323; all other 4275 network words and
non-network values remain protected. The displacement set is

    C = {d: max(abs(d)) <= 16 and sum(abs(d)) <= 128}.

Train from **d = 0**, the original trained head. Do not warm-start from the LP
proposal, use its weights as a teacher, or change the targets after observing
gradient progress. Native retained h vectors are frozen inputs; no checkpoint
forward is used inside the optimizer.

The convex first-order training loss is

    f(d) = (1/(2*1018)) * sum(max(A_i d - b_i, 0)^2),
    grad f(d) = A.T @ max(A d - b, 0) / 1018.

The LP minimizes L1 displacement subject to the action constraints; this
gradient comparator minimizes squared constraint violations under the same
budgets. They have the same finite action task but different secondary
objectives. A smaller LP norm is not evidence that all gradient algorithms or
all full-network training methods are inferior.

## Fixed algorithm, rate construction and budget

Use one projected accelerated-gradient/FISTA run, with the standard recurrence
t_next = (1 + sqrt(1 + 4*t*t))/2, initialized x=y=0 and t=1. Compute

    x_next = project_C(y - grad f(y)/8)
    y_next = x_next + ((t-1)/t_next)*(x_next-x).

There is no restart, line search, adaptive step size, parameter sweep or alternate
algorithm. The constant L=8 is justified before training by an **exact rational**
check that sum(A_ij^2)/1018 <= 8. This Frobenius bound dominates the spectral
gradient Lipschitz constant. Preliminary read-only diagnostics observed a
Frobenius sum around 7063.71166 and the initial loss around 0.00162478037;
no gradient update occurred before this plan.

The numerical Euclidean projection clips magnitudes at 16. If their sum exceeds
128, it uses 64 bisection iterations for the common soft-threshold parameter
tau in min(16,max(abs(y_i)-tau,0)), then restores signs. This is a numerical
proposal generator. Ideal exact-projection convergence theorems are not claimed
as a machine-checked rate for the actual floating-point trajectory.

Use a single CPU BLAS thread, NumPy F64, **at most 1,000,000 iterations** and a
cooperative **300-second training limit**. At every 1000 iterations (and the
final cap), evaluate the current projected x. Stop at the first such checkpoint
whose maximum positive internal-constraint violation is <= delta/4. If the
time limit or iteration limit is reached first, retain that final projected x.
Do not select an earlier best iterate. Record iteration, objective, maximum
violation, gradient infinity norm, parameter norm and elapsed time at fixed
checkpoints. Only this final iterate is serialized into a candidate.
Set thread environment variables before importing NumPy and use threadpoolctl
to enforce and record one native thread even if the provider initialized BLAS
before executing the script. Missing required dependencies or failed arithmetic
controls terminate this sealed attempt; they do not trigger another optimizer.

## Exact endpoint checks and objective-gap statement

Reload the final head's F64 bytes and compute effective d as exact new-minus-old
word values. Check L1, L-infinity, every original-delta acceptance constraint,
all protected words and non-network values without tolerances. Compute the
internal squared-hinge loss exactly using rational A, b and effective d.

The accepted LP head is exactly feasible for the **final delta** constraints,
so that final acceptance-class hinge loss has a zero optimum. It is not exactly
feasible for every **internal 2*delta** inequality after serialization: a
read-only calculation found five tiny residuals around 5e-16. Therefore this
internal objective's optimum is enclosed between zero and the exact loss of
the already fixed LP head, rather than asserted to be exactly zero. Since f is
nonnegative, f(candidate) itself is a rigorous upper bound on its objective
suboptimality. Record the exact LP-reference loss using the identical A/b words.

A finite-difference check of the implemented gradient at the fixed origin and
deterministic projection sanity controls occur before the single training run;
they are arithmetic controls, not model-quality claims or tuning trials. If a
control fails, retain the failure and do not start training under this seal.
Use central differences in all 49 coordinates with epsilon 2^-24 and the
predeclared maximum absolute discrepancy bound 8*epsilon + 1e-9. Projection
controls are an already feasible 49-coordinate linspace, 49 equal coordinates
of magnitude 20, and a two-coordinate signed box corner. Require exactly 1018
final right-hand sides; no zip truncation may reduce endpoint coverage.

## One final native comparison

If the final head is finite and satisfies the exact budgets, make **one**
fixed-candidate native comparison using the already built exact-core reader
and original full Runtime CI binary. The reader receives only full checkpoints
and the two public schedules. Compare all 792 native State keys, protected
score words and target actions, and the complete normalized finite-DAG value.
Use a single immutable owner roundtrip at declared research cost zero and
minimum mean gain zero, with full inverse-byte verification. Never activate
the candidate. No-op and negated controls from the immutable previous experiment
are retained rather than rerun for this new comparison.

Even if this final iterate misses the stricter action-margin target, the one
native comparison is still recorded to compare actual model quality, provided
the finite/radius/domain conditions pass. A native quality PASS does not erase
a failed action-compilation acceptance check. If budget/domain conditions fail,
do not send the candidate to the owner. No additional candidate is chosen from
native outcomes.

## Compute preference and provenance

Prefer the existing authorized HeptaRuntime Colab/Kaggle CPU routes. A fresh
official Colab readiness observation reports `can_create=false` because a prior
allocation is unknown with `ALLOCATION_NOT_OBSERVED_NO_RESUBMIT`. Do not change
keys or resubmit to evade this guard. Check an already observed Kaggle route
if available; otherwise use the current cloud executor CPU for this small
49-coordinate problem, as permitted by the parent task. Do not allocate a GPU
for it or load PyTorch on the busy ROG machine. Record the actual provider and
environment; local cloud CPU must not be labelled Colab or Kaggle.

The installed official Kaggle adapter's actual source contract was read before
freezing: lowercase `--accelerator cpu` sets GPU and TPU false and sends no
machine_shape. Use account `tomas`, request ID
`fit53-b49-gradient-20261204-v1`, one private script submission, Internet
disabled, and a 600-second provider runtime ceiling. The optimizer retains its
separate 300-second cooperative training limit. ROG is only the authorized
submission/retrieval route; computation must be identified from the returned
provider execution. Readiness alone does not prove allocation or execution.

Reference for the ideal accelerated-proximal recurrence: Beck and Teboulle,
"A Fast Iterative Shrinkage-Thresholding Algorithm for Linear Inverse Problems",
SIAM Journal on Imaging Sciences 2(1), 183-202 (2009),
https://doi.org/10.1137/080716542 . This citation is not a validation of the
floating-point implementation or of unseen model performance.
