# Why the internal repair can improve temporal consistency

This note concerns the finite active-state generator and a fixed physical
delay. It does not replace a full convergence proof for arbitrary event
histories, and it makes no claim about biological or task superiority.

## Positive active/event semigroup

Append one absorbing event state to the 26 active states. The resulting
generator `A(u)` has nonnegative off-diagonal entries and zero column sums.
For `lambda >= max_i(-A_ii)`, `P = I + A/lambda` is stochastic and

\[
e^{hA}=e^{-\lambda h}\sum_{k=0}^{\infty}{(\lambda h)^k\over k!}P^k.
\]

The implementation retains terms below K and assigns the entire remaining
Poisson probability to `P^K`. All coefficients are nonnegative and sum to one
in ideal arithmetic. Its induced L1 difference from the exact semigroup is
at most `2 Pr(Poisson(lambda*h)>K)`. Thus mass preservation is obtained by
construction, without clipping a state or renormalizing its observed mass.
Floating-point error remains a separate term.

## Delayed release and a second-order local approximation

With fixed drive during one interval, let `Q` be the killed active generator,
`r` the reset distribution, and `j(t-tau)` the returning event flux. Then

\[
p(t+h)=e^{hQ}p(t)+\int_0^h e^{(h-s)Q}rj(t+s-\tau)\,ds.
\]

The oldest refractory bin stores the interval's returning mass
`a = integral_0^h j(t+s-tau) ds`. The old solver released all of it at the
interval end. The new symmetric rule uses

\[
p_{n+1}=e^{hQ}(p_n+ra/2)+ra/2.
\]

For constant returning flux, the difference between the exact source integral
and this trapezoidal-in-release expression is O(h^3), rather than the O(h^2)
local error from end-only release. When the returning flux is differentiable,
its variation around the interval mean adds an O(h^3) term involving
`Q r j'`; using only the bin mass is still locally second order. This argument
requires an interval without unresolved input/history discontinuities.

The full-step absorbing mass becomes the new age-bin mass. Half the current
oldest bin is released in the half-time predictor. Because every age bin has
the same feature row, a midpoint feedback observation needs active state and
total refractory mass, not a fabricated full queue at half time.

The predictor's state/drive error is O(h^2) under smooth bounded feedback.
Evaluating the full generator at this estimated middle drive contributes
O(h^3) local error. The eight-cell coupling uses the same frozen recurrent
matrix, so the physical graph and parameter count have not changed.

## Conditional stability bound

Let `K = ||W||_1 ||G^T||_1` and `L = L_A K`, with `L_A` defined in
`DERIVATION.md`. The exact stochastic semigroup obeys the drive bound
`||exp(h A(u))-exp(h A(v))||_1 <= h L_A |u-v|` by Duhamel's formula.
The positive half-time predictor has state gain at most `1+h L/2`.
The resulting full symmetric feedback map has the conservative gain

\[
q_h\le 1+hL+\tfrac12h^2L^2.
\]

This bound concerns the ideal semigroup method, not a bit-exact floating-point
implementation. Poisson truncation and floating-point errors must be added.
The small-argument Bernoulli-series approximation also belongs to that
numerical perturbation term; the ideal derivative bound uses exact B(z).
With per-semigroup per-cell L1 tail bound epsilon, a conservative eight-cell
one-step perturbation bound is `8*epsilon*(1+h L)` before arithmetic error.
For an internal coarse/fine defect d_n and numerical perturbation eta_n,

\[
e_{n+1}\le q_h e_n+d_n+\eta_n.
\]

If the delayed input history is compatible and piecewise smooth, mesh
boundaries resolve all discontinuities, the local defect is O(h^3), and
numerical perturbations are controlled, discrete Gronwall gives O(h^2)
global finite-horizon error. A fixed numerical tolerance ultimately adds a
term that can grow with the number of steps; refinement cannot continue
indefinitely past that numerical floor.

The current pulse/query inputs and the 0.05 delay align with all tested
dyadic meshes. Unaligned asynchronous events require event-aware splitting
or an additional discontinuity error estimate. Neither arbitrary event-time
robustness nor a universal FP32 error bound has been established here.

## Readout implications

A large raw head norm can amplify even a second-order internal error. FP64
internal arithmetic prevents accumulated FP32 noise from overwhelming small
discriminative feature directions; it is an explicit cost-bearing choice.
The directional head penalty controls the observed training clock directions
while a validation task gate preserves useful directions. It does not bound
unseen perturbations in arbitrary feature directions. The fresh confirmation
therefore measures both task error and actual internal mesh differences,
with the original integrator given a double-step work control.
