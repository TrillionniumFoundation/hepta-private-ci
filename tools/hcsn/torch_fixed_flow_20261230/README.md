# Optional PyTorch fixed-grid probability flow

This module connects the existing fixed-grid affine-generator calculation to
PyTorch autograd. It is an optional adapter: it changes no frozen file in
time_ordered_flow_20261230 and adds no dependency to that implementation.
The qualification environment is the already available Torch 2.9.1+cpu.

## Mathematical and tensor contract

The input consists of a row probability p0 and two directed-rate matrices r0,
r1. A rate matrix is square, has zero diagonal, and has nonnegative entries.
The differentiable construction is Q=r-diag(r.sum(dim=1)). Thus its
off-diagonals are the supplied rates and its diagonal is their negative sum.
Do not pass an already formed generator as a rate parameter.

For constant duration T and fixed step count N, the returned tensor is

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
new tensor wrapping, clipping or normalization in the product. Intermediate
matrix products can still incur ordinary floating error. Output mass and
nonnegativity are observed diagnostics, not exact floating invariants.

## Autograd and feasible directions

An example call, without any optimizer or training loop:

    import torch
    from tools.hcsn.torch_fixed_flow_20261230.operator import propagate

    p0 = torch.tensor([0.5, 0.5], dtype=torch.float64, requires_grad=True)
    r0 = torch.tensor([[0., 1.], [2., 0.]], dtype=torch.float64, requires_grad=True)
    r1 = torch.tensor([[0., 2.], [1., 0.]], dtype=torch.float64, requires_grad=True)
    p = propagate(p0, r0, r1, duration=0.75, steps=16)
    loss = -p[-1].log() + 0.125 * p.square().sum()
    grad_p0, grad_r0, grad_r1 = torch.autograd.grad(loss, (p0, r0, r1))

The exponential map is smooth on finite matrices, so the fixed product admits
ordinary first derivatives of its ideal real expression. Autograd evaluates
these derivatives numerically. It is not a derivative of discontinuous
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

Expected work is 101 forward torch.matrix_exp calls, 101 autograd backward
calls, 101 frozen SciPy expm calls and 404 frozen expm_frechet calls. Native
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
    python -m tools.hcsn.torch_fixed_flow_20261230.qualify \
      --output research/hcsn_free_boundary_flow_20261230/TORCH_FIXED_FLOW_RESULTS.v1.json

Existing time-freezing sensitivity theory concerns an ideal fixed-N
derivative versus an ideal continuous-time derivative. This adapter's finite
qualification does not add a certified rounding term to that theorem. Passing
the tests supports this narrow autograd integration, not differentiation of
adaptive grids, nonlinear feedback, boundary degeneracy or a full HCSN system.
