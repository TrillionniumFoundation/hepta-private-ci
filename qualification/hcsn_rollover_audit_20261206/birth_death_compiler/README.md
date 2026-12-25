# A local risk compiler for the existing HCSN generator

The actual spatially varying HCSN generator now has a bounded, gradient-free
risk-calibration interface. It proposes a conditional control, or a bias for an
explicitly frozen input/feedback context. It never mutates a model. The eight
qualification tests passed in 0.718 seconds on Python 3.12.16 / NumPy 2.3.5.

This closes a specific implementation question: a target first-hit transform
inside the existing model's reachable range can be inverted, and incompatible
two-channel targets can be rejected. It does not establish end-to-end training,
new representation learning, or retention after a recurrent network's
parameters change.

## Generator and clocks

The existing drift is spatially varying:

    mu(x,u) = REFERENCE - DIFFUSION/TOP * u - force(x).

The compiler uses the source rate function and the actual reset masses. For the
killed, column-oriented forward generator Q(u), boundary absorption vector a(u)
and reset distribution rho, it computes

    h_lambda = (lambda I - Q(u)^T)^-1 a(u),
    q_lambda(u) = rho^T h_lambda.

This is the first absorption after starting from the reset law, at a constant
conditional drive. It excludes refractory time before reset and subsequent
firing cycles. The original spatial grid remains part of the model definition;
the result is exact for that finite generator in real arithmetic, not an exact
solution of every continuous-space model.

There are two explicit clocks. The continuous-generator mode uses the formula
above. The actual stepper has P=(I-dt Q)^-1 and timestamps absorption at the end
of the step. If z=exp(-lambda dt), its transform is

    h_step = z h_CT((1-z)/dt).

This follows by solving the independent geometric-series equation

    (I-z P^T) h_step = z dt P^T a.

The qualification compares both equations and the original source stepper's
basis-state transition and event kernels. Maximum kernel error was
1.11e-16; maximum risk discrepancy between the two discrete formulations was
3.11e-15. Treating the continuous-generator risk as the exact risk of the
existing finite time step would miss the displayed clock correction.

## Reachable intervals and the one-control curve

With the original HCSN geometry and u in [-30,30]:

| Clock | Discount | Minimum risk | Maximum risk |
|---|---:|---:|---:|
| Continuous generator | 0.2 | 0.2355017068 | 0.7049646740 |
| Continuous generator | 0.8 | 0.0956820965 | 0.3193816769 |
| Implicit Euler, dt=0.025 | 0.2 | 0.2346135080 | 0.7020161403 |
| Implicit Euler, dt=0.025 | 0.8 | 0.0946127328 | 0.3157421022 |

The derivatives are analytic. The Bernoulli rate function has negative
derivative, so increasing u decreases upward rates and increases downward
rates. The hitting transform decreases with starting height. Differentiating
the resolvent therefore gives a positive forcing term; its M-matrix inverse is
nonnegative. Consequently dq_lambda/du is strictly positive. The full argument
is in PROTOCOL.md.

Scalar inversion uses a bracket on [-30,30], rejects out-of-range targets and
returns the inverse sensitivity. For two discounts, the compiler solves the
first target and checks the second at the same control. Both targets can be
individually reachable, and even satisfy the general Laplace-transform
inequality, while failing this shared-control constraint.

The test makes that distinction concrete. In the discrete mode, the first risk
comes from u=0 and the second from u=0.1. At the required u=0, the second risk
would be 0.1932623910, while its requested value is 0.1936654930. The pair is
rejected. No artificial second free parameter is introduced to fit it.

## Storage and actual step verification

Sixteen scalar round trips used controls -20, -5, 5 and 20, two discounts and
both clocks. Maximum FP64 risk residual was 9.84e-14. Each proposal was stored
in FP32 and, when a bias context was given, passed through the actual FP32
saturation before the stored model's rates were evaluated. The maximum
post-storage risk residual was 5.00e-8, below the predeclared 2e-6 budget.

This is a stored-coefficient risk check with an FP64 resolvent. It does not
claim that every operation of an arbitrarily long FP32 recurrent rollout is
bitwise equal to that resolvent. An additional check used the original FP32
step function directly at u=5, zeroing refractory entries between steps to
isolate the first event. After 1,140 steps the discounted-survival tail was
below 9.87e-9. The accumulated event risks differed from the stored-coefficient
discrete resolvent by 3.69e-7 and 1.88e-7 for discounts 0.2 and 0.8.

A separate precision case at u=0.123456789 has an accurate FP64 root but about
1.07e-8 stored risk error; a caller budget of 1e-13 correctly rejects it.
Out-of-range targets, incompatible pairs, stale geometry, incorrect supplied
physical constants, and a reference bias context that overflows FP32 are also
rejected before any proposal is returned.

The supplied physical constants are checked against the actual source rates
at two distinct controls. On interior edges, the identities
up-down=scale*Pe and log(up/down)=Pe bind the declared diffusion, top and
reference values to the model being edited.

## Conditional bias programming

For an interior proposed control,

    raw = 30 * atanh(u/30),
    proposed_bias = raw - context_without_bias.

The caller must provide the input/feedback contribution excluding that bias at
the reference context. Changing future inputs or recurrent feedback changes
the control and therefore the risk. At the endpoints, a finite mathematical
raw inverse does not exist; a bias request is rejected. Returned candidates
carry a generator identity and explicitly set
closed_loop_retention_certified=false.

This interface belongs to the existing spatially varying generator. It must
not be replaced by the constant-drift two-risk inverse in the separate theory
module: the parameter families, feasible sets and semantics differ.

## Use and evidence

Run the qualification from this directory:

    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 python test_compiler.py

compiler.py implements the proposals; test_compiler.py contains the actual
source-model checks; qualification.json records the complete measured values,
source hashes and eight-test result. No task labels or fresh evaluation
artifacts were read. No source model or parent experiment was modified.

The separate weight_edit matrix audit has already certified exact rank 25 in
all 54 frozen readout designs. Thus exact preservation of all those old keys
forces a zero linear readout update. This local dynamics compiler is a
different permitted edit mechanism, whose future feature changes must still
be evaluated on task and retention data. It does not revive the exhausted
frozen-key nullspace.
