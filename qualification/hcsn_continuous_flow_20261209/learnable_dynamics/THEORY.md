# Continuous physical parameters in the complete moving-corridor renewal law

User date: 2026-12-09. This is an extension of the explicitly pinned research
model, not a priority claim for first-passage sensitivity methods in general.

## 1. Scope and inherited objects

The audited source at commit `c3a090dc05ece8a6c821cd9fc39fd489ec33d38b`,
`research/hcsn_continuous_boundary/mathematics/FULL_RENEWAL_SENSITIVITY.md`,
already derives the complete lower-regeneration/upper-escape Volterra law and
its derivative with respect to the prescribed boundary. There the physical
parameters are fixed. Here we permit the constant physical vector

\[
\vartheta=(\mu,\sigma,L,x_0,a,\tau)
\]

to vary locally. In particular, \(\tau\) is a continuous positive refractory
time. This is separate from a delay in the controller's transmitted flux, and
separate from a state-dependent refractory time.

Fix a finite horizon \(T\) and a boundary \(b\in W^{1,\infty}(0,T)\), with
its continuous representative. Set \(B_i(t)=b(t)+iL\) and \(e_0=1,e_1=-1\).
In a compact parameter neighborhood suppose \(\sigma\geq\sigma_*>0\),
\(L\geq L_*>0\), \(\tau\geq\tau_*>0\), and, uniformly in t,

\[
\eta<x_0-b(0)<L-\eta,\qquad
\eta<a-b(t)<L-\eta
\]

for a common \(\eta>0\). Initially one unit of mass is active at \(x_0\),
with no refractory mass. Only the lower wall regenerates at the fixed physical
point a after time tau; upper exits are permanently escaped. Geometry, initial
law and reset rules are not inferred from the original financial default value.

Let

\[
p_u(d)=(\sigma\sqrt{2\pi u})^{-1}e^{-d^2/(2\sigma^2u)},\quad
g_i(t;r,x)=e_i\{(x-B_i(t))/u+b'(t)\}p_u(x+\mu u-B_i(t)),\quad u=t-r,
\]

\[
K_{ij}(t,s)=e_i\{(B_i(t)-B_j(s))/v-b'(t)\}
p_v(B_i(t)-B_j(s)-\mu v),\quad v=t-s.
\]

The exact inherited equation is

\[
j(t)=g(t;0,x_0)+\int_0^t H(t,s)j(s)\,ds,\qquad
H_{ij}=K_{ij}+\mathbf1_{j=0}\mathbf1_{s+\tau<t}g_i(t;s+\tau,a).
\tag{1}
\]

This equation counts every lower event; j0 is not a probability. It includes
all changes to the random distribution of later births.

## 2. A continuously differentiable refractory delay

At fixed t put \(A_i=a-B_i(t)\), \(v_t=b'(t)\), \(u=t-s-\tau\).
For u>0, the reset source is

\[
R_i(t,s)=e_i(A_i/u+v_t)p_u(A_i+\mu u).
\]

Since each \(|A_i|\geq\eta\), this source and every finite number of its
u derivatives approach zero faster than any power as u decreases to zero.
Extend it by zero to u<=0. The indicator in (1) therefore introduces **no
Dirac term** when tau changes. The ordinary derivative is

\[
\boxed{\partial_\tau R_i=e_i p_u(A_i+\mu u)
\left[\frac{A_i}{u^2}-(A_i/u+v_t)
\left(-\frac1{2u}+\frac{A_i^2}{2\sigma^2u^2}
-\frac{\mu^2}{2\sigma^2}\right)\right]}.
\tag{2}
\]

This includes the change in elapsed diffusion time after **each** rebirth.
Freezing births or differentiating an integer `round(tau/dt)` gives a different
derivative. There is no reason for the integer FIFO representation to inherit
the derivative of (1) without a consistent differentiable discretization.

## 3. Drift, diffusion and geometry derivatives

Write a source as \(g=e_i A p_u(d)\), with
\(A=(x-B_i(t))/u+b'(t)\), \(d=x+\mu u-B_i(t)\). Then

\[
g_\mu=-e_iAp_u(d)d/\sigma^2,\qquad
g_\sigma=e_iAp_u(d)\{-1/\sigma+d^2/(\sigma^3u)\},
\]
\[
g_x=e_ip_u(d)\{1/u-Ad/(\sigma^2u)\},\qquad g_L=-i g_x.
\tag{3}
\]

The x derivative applies to x0 in the initial source, and to a in the reset
source. For K, put \(A=(B_i(t)-B_j(s))/v-b'(t)\),
\(d=B_i(t)-B_j(s)-\mu v\). Its derivatives are

\[
K_\mu=e_iAp_v(d)d/\sigma^2,\qquad
K_\sigma=e_iAp_v(d)\{-1/\sigma+d^2/(\sigma^3v)\},
\]
\[
K_L=e_i(i-j)p_v(d)\{1/v-Ad/(\sigma^2v)\}.
\tag{4}
\]

The sign difference in g_mu and K_mu follows from their opposite drift signs
inside the displacement, and is easy to miss. Formula (4) has zero direct
length derivative at a same-wall kernel. Its apparent 1/v singularity occurs
only at opposite walls, where the positive corridor length supplies Gaussian
short-time decay.

## 4. Finite-horizon differentiability proof

For the same-wall kernel, Lipschitz b gives displacement O(v), bounded A, and
\(|K|\leq Cv^{-1/2}\). Differentiating in mu and sigma once or twice preserves
an integrable \(Cv^{-1/2}\) upper bound: each extra displacement factor is
O(v), and sigma is bounded away from zero. Changing L cancels identically in
the same-wall displacement. Opposite-wall derivatives of every parameter have
a bound \(C v^{-q}\exp(-c/v)\) near v=0, which is integrable.

The initial and reset sources have positive physical gaps. Their first and
second derivatives in all six parameters, including delay shifts across
u=0, have the same exponentially damped bounds. Constants can be uniform on
the compact neighborhood. The delayed source is bounded on the full triangle;
it is thus also bounded by a constant times \((t-s)^{-1/2}\) on finite T.

Taylor's formula and these bounds show that \(\vartheta\mapsto g\) in
L-infinity and \(\vartheta\mapsto\mathcal H\) in operator norm are C1,
with locally quadratic remainders. The same estimates also allow joint
boundary variation in the inherited W1-infinity chart. The gap assumptions
are essential; merely having positive volatility is insufficient at a reset
that touches the absorbing boundary.

For \(|H(t,s)|\leq C(t-s)^{-1/2}\), iterated beta integrals give

\[
\|\mathcal H^n\|_{\infty\to\infty}
\leq (C\sqrt\pi)^nT^{n/2}/\Gamma(1+n/2).
\]

The resulting resolvent series converges for every finite T. Thus the unique
bounded solution of (1) is continuously differentiable in the six physical
parameters, with

\[
\boxed{\partial_\vartheta j=(I-\mathcal H)^{-1}
\{\partial_\vartheta g+(\partial_\vartheta\mathcal H)j\}.}
\tag{5}
\]

This proves differentiability of the complete typed flux map, with the
prescribed boundary and initial gap stated above. It is not a uniform
long-sequence stability bound, a derivative at tau=0, or a full numerical
continuum-limit theorem for learned FIFO delays. The boundary-feedback
training extension additionally needs the controller, the full-law readouts
and their parameter derivatives to be included; equation (5) alone is not
the whole coupled-network gradient.

## 5. The release-interface term required by readouts

For smooth active field F and refractory field G, a delayed active contribution
has the form

\[
\int_0^{(t-\tau)_+}j_0(s)Q_F(t;s+\tau,a)\,ds,
\]

where Q is the truncated Gaussian active potential. Its derivative at t>tau
has the endpoint term \(-j_0(t-\tau)F(a-b(t),b(t))\). Differentiating the
refractory integral

\[
\int_{(t-\tau)_+}^t j_0(s)G(\tau-t+s,b(t))\,ds
\]

adds \(+j_0(t-\tau)G(0,b(t))\), in addition to the ordinary integrand and
birth-density derivatives. These endpoint terms cancel when the model's
readouts match at release:

\[
G(0,b)=F(a-b,b).
\tag{6}
\]

If (6) fails, the interface contribution must remain. Explicit dependence of
F or G on tau, including a discount or normalization, must also be
differentiated. The new code qualifies fluxes and cumulative exit counts; it
does not silently reuse the old terminal-observation routine for unaligned
delays or declare its missing readout paths implemented.

## 6. Numerical implementation and independent checks

`physical_tangent.py` uses the exact derivatives (2)--(4), then differentiates
every step of the inherited trapezoidal Volterra program. It propagates
H times the earlier tangent as required by (5). A negative control removes
only the propagation through earlier regenerated births.

`qualify_physical.py` follows `PROTOCOL.md`. It includes a non-grid-aligned
delay, velocity jumps at fixed knots, an independently coded reverse
Volterra action, physical-translation cancellation, central differences of
the unchanged full forward, and independent Dirichlet eigenfunction renewal
for affine walls. Numerical results will be recorded separately without
changing this prospective protocol. The quadrature costs quadratic time and
can have signed local quadrature error; no speed or probability-positivity
theorem for the discretization is claimed.

## Sources

The pinned repository derivation and unchanged forward implementation are
the direct dependencies. For the underlying first-exit Volterra identity,
the inherited source cites Durbin and Williams (1992), Journal of Applied
Probability 29(2), 291-304, and Zipkin (2011), Journal of Applied Probability
48, 713-722. This note supplies the six-parameter extension and its local
domain argument; it does not attribute these new checks to those papers.
