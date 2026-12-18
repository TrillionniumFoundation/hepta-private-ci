# Differentiable moving-boundary risk for HCSN

This research backend connects deterministic moving-boundary first passage to
ordinary tensor backpropagation. It uses the entire boundary trajectory and
returns first-hit probability, survival and discounted first-hit mass. It does
not change the production clock, learning-rule schema or default model.

## Existing results and this increment

The repository already has the polygonal killed-kernel construction, monotone
spatial probability brackets, Brownian-bridge validation and likelihood-ratio
path gradients on the
[HX wire frontier](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f1d6bf24e135a15d0ecbd50ef6dce93647f4acb1/research/hcsn_hx_wire_20261214/MOVING_ZH.md).
The [four-state frontier](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7b873caf3220b72061592590905df87ff617786/research/hcsn_boundary_flow_20261214/MOVING_BOUNDARY_RISK_ZH.md)
also proves slope envelopes, pricing-error budgets and a joint-generator
residual identity. None of those results is claimed as new here.

The increment is reusable NumPy/SciPy and batched Torch implementations,
deterministic derivatives through every boundary knot and physical input,
discounted first-hit accumulation, and explicit truncation diagnostics. Tests
use analytic first-hit integrals, semigroup identities, coordinate translation,
all-input gradients and spatial refinement. `protocol.json` fixes the follow-on
numerical and synthetic learning experiments before their execution.

## Model and operator

Let `A(t) = A0 + mu*t + sigma*W(t)`, with `sigma > 0`. A **deterministic**
continuous polygon `b(t)` has fixed time knots. First passage stops at
`tau = inf{t >= 0: A(t) <= b(t)}`. On a segment of duration `h` and boundary
slope `v`, distance has drift `a = mu-v`. For positive endpoints,

\[
k_a(h;x,y)=\frac{\exp[-(y-x-ah)^2/(2\sigma^2h)]}{\sqrt{2\pi\sigma^2h}}
\left(1-\exp[-2xy/(\sigma^2h)]\right).
\]

The bracket is Brownian-bridge survival, including crossings between two
positive endpoints. It is evaluated with `-expm1(...)`. Successive kernels
propagate an unconditional surviving subdensity, without normalization.

For `q >= 0`, the local first-hit and discounted first-hit quantities are

\[
F_a(x,h)=\Phi\!\left(\frac{-x-ah}{\sigma\sqrt h}\right)
+e^{-2ax/\sigma^2}\Phi\!\left(\frac{-x+ah}{\sigma\sqrt h}\right),
\]
\[
G_{q,a}(x,h)=e^{(-a+c)x/\sigma^2}\Phi\!\left(\frac{-x-ch}{\sigma\sqrt h}\right)
+e^{(-a-c)x/\sigma^2}\Phi\!\left(\frac{-x+ch}{\sigma\sqrt h}\right),
\quad c=\sqrt{a^2+2q\sigma^2}.
\]

Numerics use scaled complementary error functions and rationalized roots to
avoid cancellation at tiny diffusion. Accumulating hits segment by segment
also avoids `1-survival` cancellation. Discounted increments include
`exp(-q*t_segment)`. These stopping-time quantities relate to the debt-pricing
decomposition in [He and Xiong, Journal of Finance 67(2), 2012](https://www.princeton.edu/~wxiong/papers/rollover.pdf).
They are different from an equity value or a smooth debt-loss channel.

## Error accounting

Positive Gauss--Legendre quadrature covers `[0,U]`. For the **exact truncated
integrals**, accumulated hit mass `H_U` and terminal survival `S_U` satisfy
`H_U <= F <= 1-S_U`. Their unallocated mass is nonnegative and at most

\[
\min\!\left(1,\sum_{i=1}^{n-1}
\overline\Phi\!\left(\frac{U-[A_0+\mu t_i-b_i]}{\sigma\sqrt{t_i}}\right)\right).
\]

Only internal knots are truncated; final-segment survival is analytic.
Ordinary floating-point quadrature has an additional error. Grid agreement
and a nearly closed mass balance are diagnostics, not rigorous error bounds.
The implementation rejects mass loss beyond the tail budget plus `1e-8`,
mass creation or inconsistent discounted mass. These guards reject the observed
unresolved narrow-Gaussian failures. They do not establish the accuracy of every
accepted result or exclude all other numerical errors. Low-resolution failures
remain in the results.

For a C2 path with independently justified interval bounds `|b''| <= M_i`,
the polygon plus/minus `max_i M_i*h_i^2/8` encloses the curve. Keep the absolute
initial state fixed when moving either envelope, including at time zero.
These probability comparisons are not gradient-error bounds.

## Differentiation and execution

For positive initial distance, positive segment lengths and nonzero diffusion,
the finite quadrature formula built from exact kernels is smooth in its knots,
`A0`, `mu` and `sigma`. The implementation uses guarded FP64 evaluation and
piecewise analytic approximations; autograd applies the tensor chain rule on
the evaluated branch. There is no global smoothness guarantee across
approximation switches, initial contact or rejection boundaries. Spatial
refinement must qualify the continuous-integral approximation, and changing
the time-knot count is outside this derivative contract.

```python
import torch
from torch_boundary import MovingBoundary

layer = MovingBoundary([0.0, 0.4, 1.0], nodes=256, discount=0.5)
boundary = torch.tensor([0.0, 0.03, -0.01], dtype=torch.float64, requires_grad=True)
hit, survival, discounted = layer(boundary, 0.2, 0.03, 0.25)
hit.backward()
```

Run from this directory with NumPy/SciPy and, for tensor checks, Torch:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m unittest -v test_moving_boundary.py test_torch_boundary.py
```

A future boundary must be predicted from information available at the forecast
origin. Using future observed messages leaks information. Conditioning on a
boundary driven by the same Brownian noise does not leave an independent
Brownian asset process. That feedback needs its joint law. This backend does
not solve the joint optimal-stopping problem, add recurrent reset, or establish
a multimodal encoder advantage.
