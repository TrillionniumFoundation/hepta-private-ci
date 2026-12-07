# TRAIN geometry versus time/event shift: fixed minimal DEV

Previous state-learning failures are sealed at `744c70e5`. This study expands
no feedback/input parameter freedom and does not reuse its checks as fresh data.
The original six-seed clock qualification still has one UNKNOWN request.

## Already exposed motivation, not a new test result

A no-new-encoding/no-fitting decomposition of the original frozen-theta arrays
took 0.03175 seconds. HCSN validation NMSE at seen .8/1.4/2.0 seconds was
.02876/.03253/.03806; at the already observed normal .9/1.6/2.4 seconds it was
.09802/.06345/.40538. Mean-error bias accounted for 84.1%/57.5%/90.7% of raw MSE
at those new times. This motivates distinguishing time-dependent common drift
from numerical optimization and regularization. It is not an impossibility
proof or an outcome on the following new data. The complete exposed diagnostic
has SHA 2103b73bfe5ab160e82efd927c44da9c8970a7d59fa55ad5e3c8b634414c47d3.

## Three methods with identical head freedom and information

Keep R at theta=1 for HCSN, ordinary tanh and ordinary linear, both original
hidden seeds. Use exactly the preceding first-64 training/validation trajectories
and four joint target coordinates. The 28 features, intercept, target scaling,
116 fitted coefficients, ridge lambda=1e-4 and mesh gamma=10 are unchanged.
These remain 24 fast coordinates plus the original four observed slow values
and event ages. All methods share one global TRAIN center/scale and one fixed
transform across query times. Absolute query time is not an added feature;
there is no per-query calibration, heldout normalization or oracle condition.
The ages already present in the common input contract are not claimed as
intrinsic clock-invariant information stored by a fast cell.

Let Z be standardized TRAIN features, Sigma=Z^T Z/N, and let T be a full-rank
square root whitening transform satisfying T T^T=(Sigma+lambda I)^(-1).
Compute it from TRAIN features only, using eigendecomposition, without target
access, dimension truncation, an extra tuned floor, or an explicit inverse.
The positive lambda here is the already fixed ridge value, not a new search.

Methods, all predeclared and all reported:

1. Original: reuse the verified theta=1 head, minimizing the original objective.
2. Transported: fit on ZT while transporting the original penalty as
   lambda ||T w||^2 and transporting the mesh rows too. Map back beta=T w.
   This is exactly the same statistical objective and function class as method 1.
3. Changed metric: fit on ZT with ordinary Euclidean ridge lambda ||w||^2,
   preserving the transported mesh term. In original coordinates this changes
   the penalty to lambda beta^T (Sigma+lambda I) beta. It is a changed prior,
   not evidence that coordinate conditioning alone improves generalization.

Use SVD least squares. Record augmented condition numbers, stationarity,
original/changed objective cross-evaluations and raw-feature head norms.
Transported and original predictions must agree within 1e-8 absolute on training,
validation and every new check. Original must minimize the original objective
and changed-metric must minimize its own objective, within 1e-10 tolerance.
Failure blocks that numerical equivalence claim; thresholds are not relaxed.

No hyperparameter or method selection follows validation. Each method receives
one identical validation evaluation; all heads are sealed before new populations.
Two new four-output fits per backend/seed means twelve actual new fits; six
baseline fits are reused from the prior eighteen-fit diagnostic, whose entire
cost remains recorded. TRAIN geometry is extra target-free computation applied
to all backends. Mapping coefficients back makes inference feature width and
matrix multiply count unchanged; the 28x28 transform is retained for audit,
not an extra deployed learned state or extra prediction parameter.

## New paired instances and separate time strata

Generate normal population 900127 with 128 trajectories only after sealing heads.
Create its paired extra-write stream by copying it and inserting one three-step
marked write at bin 35 plus jitter {-1,0,1}, with random channel/payload from
independent seed 900131. Those bins do not overlap any original marked event.
The pair has identical history before .8 seconds; verify its target/features
and outputs at .8 are identical. This is a controlled additional event, not a
claim about all event-density distributions.

Query the same trajectories at .8/.9/1.4/1.6/2.0/2.4 seconds and both actual
meshes .025/.0125. Report three strata separately: seen times .8/1.4/2.0,
interpolation .9/1.6, extrapolation 2.4. Both unchanged encoder-independent world
equations remain; these are new instances/times/events, not unseen target families.
Verify RK4-10 versus RK4-20 on the first sixteen new instances within 1e-8.

For every time/coordinate, separate MSE into squared mean error and centered
error variance. Record TRAIN-only leverage ||zT||^2, including its train
distribution, without using labels to construct the geometry. These descriptive
quantities can localize shifts; a large leverage or bias alone is not a causal
proof that changing a particular hidden parameter would fix the task.

## Fixed utility and interpretation rules

Keep all original, transported and changed-metric rows. For changed-metric to
claim useful improvement, mean NMSE must fall by at least 10% for each target
family and paired-event regime, no mean-over-seeds view/coordinate MSE may exceed
1.05 of original, and every individual-seed mesh NMSE must remain <=1e-4.
Report seen/interpolation/extrapolation and individual-seed regressions even if
the aggregate improves. HCSN-specific utility additionally needs at least 10%
mean advantage and pointwise 5% retention against the strongest equally budgeted
ordinary controls. No new feedback degrees of freedom are introduced here.
Stable predictive residual directions would require separate evidence before
expanding state learning. None of these results is an RSI or global stability
certificate, and none completes the missing original clock confirmation.
