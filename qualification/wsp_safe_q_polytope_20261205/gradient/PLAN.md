# Matched first-order training of the safe-action Q head

This comparison is designed after the direct safe-action LP and its original
TRAIN64 native outcome are known. It is not a preregistered blind comparison
or a new-holdout test. The two training programs below are frozen before their
first step. Both outcomes are retained. No hyperparameter or restart is chosen
from their results.

## Equal information and adjustable parameters

Use the true 608e training-final checkpoint and exactly the 31,040 safe-action
inequalities constructed by the preceding compiler. The three Q heads have
48 weights and one bias each, giving 147 adjustable coordinates. All 4,177
other neural words and every non-network field are protected. Both methods
start at displacement zero from the original checkpoint. Neither imports the
LP solution, LP candidate, LP duals or native candidate scores to initialize or
train. Both use the identical fixed TRAIN root target and fixed reference law.

The common training information was constructed before the LP: original
native hidden features, exact baseline value/advantage labels, frozen unsafe
action constraints and the selected positive-advantage root. Share that
teacher/feature construction cost explicitly; do not count it as free for one
method and charge it to the other. No fresh64, VAL, newly drawn worlds, model
API, full encoder fine-tuning or optimizer warm start is involved.

Let A,b be the first 31,040 rows and first 147 columns of the retained numeric
LP. b uses internal margin 2 delta plus native score-error allowances and is
rounded downward. The gradient objective is

    f(d) = (1 / (2m)) sum_i max(0, (A d - b)_i)^2,
    gradient = A^T max(0, A d - b) / m.

The parameter domain is the same outer box |d_j| <= 16 and L1 ball <= 128.
Its Euclidean projection is sign(z_j) min(16,max(|z_j|-tau,0)); choose tau by
a fixed 80-step bisection if clipping alone exceeds the L1 radius. Actual
serialized displacement, rather than optimizer vectors, must pass exact
final bounds. Projection roundoff never authorizes a parameter-budget escape.

## Two frozen training algorithms

1. Projected FISTA, standard t recurrence, no restart. Use the induced-norm
   Lipschitz upper bound ||A||_1 ||A||_infinity, inflated by 1e-8 for its
   numerical reduction, and the equivalent unnormalized gradient step.
2. Projected full-batch Adam, learning rate .01, beta1 .9, beta2 .999,
   epsilon 1e-8, standard bias correction. Use the mean objective's gradient.

Each method has at most 50,000 actual gradient steps and a cooperative
180 process CPU second / 240 wall second training-loop budget, checked before
each step. A final in-progress step or diagnostic may cross that loop budget;
report its actual duration. The overall process limits below remain separate.
At iterations divisible
by 250, stop early if the maximum numeric internal-margin violation is at
most delta/4. This rule sees only the frozen training constraints. Save all
diagnostics and fixed snapshots at 0,250,1000,5000,10000,25000,50000, plus the
last completed iterate. If the time budget ends first, retain that iterate
and mark the budget stop. There is no replacement candidate, second run,
learning-rate search or native-quality-based selection. Report every actual
step, sparse matrix multiply, training row evaluation and wall/CPU duration.

## Exact checks and actual model comparison

For each final serialized candidate, reconstruct all 147 exact displacements,
protected fields, L1/Linf norms and all original delta-margin comparisons
with the same score-error E=2^-35. Reconstruct terminal scores from the
retained actual native baseline outputs, not a different sigmoid library.
Verify numeric A against the exact frozen hidden-feature coefficients. Retain
all exact failures; do not modify the candidate after this check.

The independently qualified fixed-reference native reader then evaluates both
finite, shape-valid, parameter-budget-valid candidates on all 64 TRAIN worlds
in the fixed order FISTA, Adam and 32 ordered schedule pairs per candidate.
An exact margin failure does not hide a candidate's actual quality: the
read-only benchmark can still report its complete-state harms. It never
adopts a candidate. A shape, identity or parameter-domain failure prevents
dispatch and is reported explicitly. A positive mean alone is insufficient
for full-state retention. The actual new policy choices and complete native
value deltas decide the quality comparison.

Record numerical teacher fit, actual quality, safety, changed-word count,
parameter norms, solver/training cost, shared teacher cost and verification
cost separately. This is a comparison of direct constrained compilation and
ordinary first-order training of the same frozen-feature head. It does not
claim to compare every possible training algorithm or full-network training.

## Resource and integrity contract

Use the already available ROG CPU for this small cached 147-parameter task.
Earlier HeptaRuntime Colab allocation and Kaggle 403/unknown submission
records remain unresolved; do not repeat those submissions. A new GPU
allocation is not required for these sparse CPU operations.

One CPU (second exposed CPU when available), 2 GiB, overall 450 CPU seconds /
600 wall seconds for the single two-method training-and-exact-check job.
Keep the native comparison as a separate frozen phase with 64 calls maximum.
All input/source bytes are sealed before training. Source staging is not
training. Log any source, build, transport or numerical failure without
turning it into a successful run. No live artifact pointer, runtime service,
trading instruction or authorization setting is changed.
