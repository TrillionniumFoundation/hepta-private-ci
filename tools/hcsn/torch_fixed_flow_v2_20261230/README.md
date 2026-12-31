# Optional PyTorch fixed-grid probability flow: v2

This module connects the existing fixed-grid affine-generator calculation to
PyTorch autograd. It is an optional adapter: it changes no frozen file in
time_ordered_flow_20261230 and adds no dependency to that implementation.
The qualification environment is the already available Torch 2.9.1+cpu.


## Why this is a separate version

The original v1 source and raw result remain unchanged. Its only numerical
qualification completed 623 checks with 12 failures, all in random_d2_N16.
The raw result identity is SHA256
a0df3ee01f2817cc5908c4b0b4def5f8338d2d02d711fc91918726886ef45b27;
its source was published at c8a3f4a23a42787f9f0ec46e52d3ac67b0ccc99a.
Independent 96/128-digit two-state products and a rational prior-direction
check identify a v1 Torch-path discrepancy around 1e-10. The frozen SciPy
forward and Frechet references agree with high precision around 1e-16 in
that case. This is a targeted numerical correction, not a relaxed tolerance.

This version preserves all 20 original cases, four directions, 41 rejection
controls, fixed T/N and original 2e-11 gates. It changes only the two-state
exponential pathway and adds the predeclared scalar controls below. Dimension
three and above retain the native matrix_exp path. No old file is patched.

## Mathematical and tensor contract

The input consists of a row probability p0 and two directed-rate matrices r0,
r1. A rate matrix is square, has zero diagonal, and has nonnegative entries.
The differentiable construction is Q=r-diag(r.sum(dim=1)). Thus its
off-diagonals are the supplied rates and its diagonal is their negative sum.
Do not pass an already formed generator as a rate parameter.

For constant duration T and fixed step count N, the ideal target is

\[
\widehat p(T)=p_0\prod_{k=0}^{N-1}
\exp\!\left[\frac{T}{N}\left((1-w_k)Q_0+w_kQ_1\right)\right],
\qquad w_k=\frac{2k+1}{2N}.
\]

Products follow increasing k from left to right because distributions are row
vectors. The rates are external inputs; this API does not evaluate a generator
that depends on the evolving state, a feedback memory, or a moving boundary.

The profile is CPU strided float64, dimension 2 through 16, and N in 1 through
128. T must be a positive finite Python float. A Tensor T, including one with
requires_grad=False, is rejected. N must be a Python int, not a bool. There is
no derivative through T, N, a step-selection rule, or any validity check.
Exact rational endpoint norm checks require each scaled generator norm to be
at most 32. Stored inputs also meet a 128-bit Fraction profile.

Initial probability entries must be nonnegative and their stored binary64
values must sum to exactly one as rational numbers. No implicit normalization
or projection is performed. For example, binary64 [0.1,0.9] fails this exact
test even though a floating sum can print 1. General softmax outputs and the
rounded output of another call may also fail it. This node does not yet provide
arbitrary cross-call probability tensor composition.

Validators inspect detached values. All propagation arithmetic uses the
original prior and rate tensors, preserving their graph; there is no detach,
input tensor rewrapping, clipping or normalization in the product. New scalar
constants do not detach any input. Intermediate
matrix products can still incur ordinary floating error. Output mass and
nonnegativity are observed diagnostics, not exact floating invariants.

## Autograd and feasible directions

An example call, without any optimizer or training loop:

    import torch
    from tools.hcsn.torch_fixed_flow_v2_20261230.operator import propagate

    p0 = torch.tensor([0.5, 0.5], dtype=torch.float64, requires_grad=True)
    r0 = torch.tensor([[0., 1.], [2., 0.]], dtype=torch.float64, requires_grad=True)
    r1 = torch.tensor([[0., 2.], [1., 0.]], dtype=torch.float64, requires_grad=True)
    p = propagate(p0, r0, r1, duration=0.75, steps=16)
    loss = -p[-1].log() + 0.125 * p.square().sum()
    grad_p0, grad_r0, grad_r1 = torch.autograd.grad(loss, (p0, r0, r1))

The exponential map is smooth on finite matrices, so the fixed product admits
ordinary first derivatives of its ideal real expression. Autograd through
this adapter gives a numerical first-derivative approximation; the small-z
branch and its switching seam are described below. It is not a derivative of discontinuous
floating bit transitions and is not a rigorous FP64 gradient enclosure.

Returned tensor gradients are ambient derivatives. A physical prior direction
S0 must sum to zero. A rate direction has zero diagonal and induces the
conservative generator direction R=dr-diag(dr.sum(dim=1)). At a zero rate,
signed directions need not describe any feasible two-sided probability family.

direction_metadata validates a proposed S0/dr0/dr1 and reports an exact
symmetric radius for the stored affine line, plus separate positive/negative
one-sided feasibility flags. The radius is the minimum p/abs(S0) or
r/abs(dr) over nonzero changes. At active zero entries it can be zero; opposite
signs across active zero entries can make both one-sided directions infeasible.
It is not enough to relabel every zero-radius result as a one-sided derivative.
Zero changes have no finite physical radius restriction.

This radius covers probability/rate nonnegativity only. It does not guarantee
that every parameter along it meets the bit-width or per-step norm resource
guards, or that rounding a proposed probability line preserves exact mass.
No valid-radius claim repairs those separate input requirements.

## Stable two-state numerical pathway

For A=h*q01, B=h*q10 and z=A+B, the exact exponential is represented by

    phi(z) = (1-exp(-z))/z,  phi(0)=1
    P = [[exp(-z)+B*phi(z), A*phi(z)],
         [B*phi(z), exp(-z)+A*phi(z)]]

The diagonal uses a sum of nonnegative terms, avoiding subtraction of a
nearly unit transition probability. At z<=2^-8, phi is approximated by the
fixed degree-eight Horner polynomial sum((-1)^k*z^k/(k+1)!, k=0..8).
Otherwise it uses -expm1(-z)/z. The inactive regular branch uses denominator
one for small z, so no hidden 0/0 enters backward. The polynomial includes
phi'(0)=-1/2; zero rates retain their correct ambient first-order derivative.

For 0<=z<=2^-8, the ideal real polynomial value and slope truncation errors
are at most z^9/10! and 9*z^8/10!, from the integral representation
phi(z)=integral_0^1 exp(-t*z)dt. These are truncation bounds for exact real
coefficients and arithmetic. They do not include rounded coefficients,
PyTorch elementary operations, products or backward error. No error bound
for negative z is claimed by these formulas.

The small-z branch has real row sum exp(-z)+z*P8(z), which is generally
slightly above one; its ideal real mass defect is at most z^10/10!.
Consequently this numerical branch is not itself an exactly stochastic real
matrix. Output mass remains a diagnostic. The Taylor and regular branches
also have a nonzero, extremely small ideal seam at the hard threshold.
The switched implementation is not claimed to be globally C1 or identical
to the ideal exponential. Its first-order values are checked numerically;
there is no rigorous FP64 state or gradient enclosure.

Eleven additional scalar controls use zero, 2^-100, 2^-52, 2^-30, 2^-16,
the adjacent binary64 values below and above 2^-8, the threshold itself,
1/8, 1 and 32. Each checks retained graph, finite value/slope and comparison
with an independent 80-digit Decimal calculation. For z<=1 that reference
integrates 96 exponential-series terms, avoiding tiny-z quotient cancellation;
for z>1 it uses Decimal.exp. These are high-precision references, not outward
intervals. Zero additionally requires the exact observed values 1 and -1/2.
Original 2e-11 gates are unchanged; the new scalar error allowances are also
2e-11. The selected-side derivative at the seam is tested without claiming
smoothness through the switch. Qualification has 676 expected checks:
623 original checks, 47 scalar-control checks and six extra call-count checks.

## Frozen qualification

The machine protocol fixes 20 synthetic cases. Twelve use dimensions 2,3,5,10
and N=1,3,16. Eight cover a constant generator, two commuting-forward
counterexamples, near-zero rates, repeated generator eigenvalues, a mixed
direction at zero rates, an initial-probability boundary, and a zero direction.

For each case, the qualifier:

- compares forward propagation with the frozen SciPy midpoint implementation;
- computes one reverse-mode gradient for each output coordinate and for a
  combined cross-entropy, quadratic and linear loss;
- pairs those gradients separately with left-rate, right-rate, initial-prior
  and combined directions;
- compares all four state and loss derivatives with the existing frozen
  SciPy expm_frechet recursion, using exact Fraction endpoints and directions;
- checks physical direction radii, observed state/tangent mass and retained
  graph identity.

The two commuting controls additionally compare with an independently
integrated continuous-time augmented ODE using DOP853. They demonstrate that a
zero forward time-freezing bound does not imply a zero derivative error.
DOP853 is not used as the primary fixed-product derivative reference.

Forty-one named invalid inputs are predeclared, including dtype/device/layout,
negative or diagonal rates, inexact prior mass, nonconstant T, invalid N,
nonconservative directions and resource limits. Absolute numerical tolerances
are 2e-11; they are diagnostic allowances, not outward rounding bounds.

Expected flow work is 71 native torch.matrix_exp calls, 30 two-state
transition calls, 101 flow autograd calls, 101 frozen SciPy expm calls and
404 frozen expm_frechet calls. Eleven scalar controls add 11 autograd calls
and 11 Decimal references, so total autograd entries are 112. The scalar
phi helper has 41 total forward entries (30 flow plus 11 controls). Native
matrix work inside backward is not separately instrumented. Local wrappers
count attempts at each actual Python function entry and successful completions
separately, including calls that raise or unexpected calls in rejection controls;
the original functions are restored in finally. ODE RHS calls,
wall/CPU time and memory are recorded. No optimizer, private data, model
training or architecture comparison is performed.

A failed probability floor or nonfinite BP/loss gate stops the current case
and preserves the failed check. If another failure path leaves a nonfinite
diagnostic value, the result records an explicit nonfinite tag; it does not
discard the entire failure artifact during strict JSON serialization.

Execution is authorized only after the frozen source/protocol review:

    OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 \
    python -m tools.hcsn.torch_fixed_flow_v2_20261230.qualify \
      --output research/hcsn_free_boundary_flow_20261230/TORCH_FIXED_FLOW_RESULTS.v2.json

Existing time-freezing sensitivity theory concerns an ideal fixed-N
derivative versus an ideal continuous-time derivative. This adapter's finite
qualification does not add a certified rounding term to that theorem. Passing
the tests supports this narrow autograd integration, not differentiation of
adaptive grids, nonlinear feedback, boundary degeneracy or a full HCSN system.
