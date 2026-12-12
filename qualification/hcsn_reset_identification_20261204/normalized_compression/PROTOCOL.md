# Frozen positive-table compression experiment

This is a deterministic approximation of the already qualified 257-atom
finite stationary operator. It uses no labels, no task training, no GPU,
and no hidden-layer BP. It does not replace the original table or change
the physical-model qualification. Preserve the sole candidate and failures.

## Fixed input and mathematical object

Input: ../normalized_flux/arrays.npz, SHA256
36192439c6d11a3162274350f906371d472e80d579c66b59bca46a01422b7fb0.
Use only fine_log_weights, fine_slopes, fine_features. The reference is
the exact real function defined by these binary64 parameters:
F(u)=sum_j f_j exp(l_j-u*q_j)/sum_j exp(l_j-u*q_j).
Its derivative is minus the feature/q covariance. All f_j,q_j are fixed
in [0,1]. Atom zero is refractory and is preserved byte for byte.

This finite function has been compared to independent physical solutions
at 12 fixed inputs. That is not a uniform physical error certificate.

## One fixed linear program

There are 256 candidate active atoms. Anchor inputs are
(-40,-31,-22,-13,-4,0,9,18,27). At each anchor preserve the six positive
moments with features (1,f_A,f_B) times q^k, k=0,1. Rows are normalized by
their original moment: A_aj is atom j's original contribution divided by
that row's total. Thus A*ones=ones, up to numerical arithmetic.

Solve exactly one LP:
min sum(eta_j), A*eta=ones(54), eta>=0.
Use scipy linprog method highs-ds, presolve on, primal and dual feasibility
tolerance 1e-9, time limit 30 seconds. Do not search alternative anchors,
objectives, tolerances or solvers after results. Retain A, original
parameters, full eta, solver status/message and residuals.

Any negative eta is a failed positivity gate; no clipping is allowed.
Exactly zero coordinates are omitted. Keep every strictly positive
coordinate. New log weights are float64(l_j+log(eta_j)); retain the
original slopes and features at these selected atoms, and the unchanged
refractory atom. The deployed model is defined by these final binary64
tables, not by idealized exact LP weights.

The construction gates are solver success, finite/nonnegative eta and
finite tables, original feature/slope bounds, and at most55 total atoms.
The support-size gate tests actual returned support; a quadrature
existence theorem alone does not certify the numerical solver output.

## Accuracy qualification

The declared interval is [-40,27]. Producer stores float64 values and
derivatives on 6701 linearly spaced nodes as diagnostics.

A separately frozen implementation, which does not import this producer
or execute its LP, will certify both final finite functions on exact
decimal nodes -40+k/100, k=0,...,6700. Original binary64 parameters must
be converted exactly, and exponentials/arithmetic bounded outward.
For each output coordinate, |F''|<=1/4 and |F'''|<=7/16. Thus, with h=.01,
the true maximum function difference is bounded by the maximum certified
node difference+h^2/16, and the derivative difference by its node maximum
+7*h^2/64. Both primary uniform bounds must be <=2e-5.

These certificates depend on genuine nonnegative weights, fixed bounded
features/slopes, all endpoints and node true-value bounds. Ordinary
float64 discrepancies alone do not constitute certificates. They compare
the two finite tables, not the continuous PDE, a moving boundary or an
unbounded input domain.

## Descriptive CPU cost

Using the same NumPy forward-plus-derivative implementation for both
tables, use batches1 and4096. Batch1 has u=0; batch4096 is evenly spaced
over [-40,27]. Perform three warmup calls per table/batch and20 timed
pairs, alternating execution order. Save every timing, checksum, median
and paired original/compressed ratios; there is no speed gate or
post-result choice of batch. Warmup, LP and validation costs are separate.
Do not claim GPU or end-to-end training speed from these measurements.

Use float64, existing NumPy/SciPy, CPU quota1 and one numerical thread.
Producer budget180s; independent interval verifier has its own frozen
600s budget. These are short bounded scientific jobs, not duration targets.

## Prior work and scope

Positive moment-preserving subsampling via LP is established mathematics:
Piazzon, Sommariva and Vianello, Caratheodory-Tchakaloff Subsampling (2017),
https://www.math.unipd.it/~marcov/pdf/catch.pdf .
No novelty is claimed for the quadrature theorem or LP solver.

The hypothesis is that this particular fixed Hepta operator can have a
smaller certified evaluation table. This does not learn semantic features,
supply hidden targets, solve CE, or turn the full network into a
gradient-free learner.

The compressed table is a stationary activation. It does not reduce the
104 active nodes or refractory history in the separately qualified dynamic
recurrence. The interval certificate applies only while the actual input
stays in the declared domain; no clipping or input squashing is added here.

