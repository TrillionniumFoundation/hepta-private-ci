# Nonautonomous killed-cohort derivatives for the actual FV/B3 scheme

## Scope

For the actual centered finite-volume chain with half-cell absorption and
bounded time-dependent drift, the B3 initial-location derivative of a
killed active expectation and of **each typed first-exit CDF** converges
to the continuous derivative. Prescribed drift-direction derivatives also
converge, by a joint likelihood-score limit. Drift may jump at input knots.

This is one cohort stopped at its first exit. The complete network's
changing release measure and recursive feedback must be assembled
separately. The constant-boundary note already proves that full-renewal
assembly for its discounted subclass; it is not silently applied here to
a nonautonomous network.

## 1. The exact B3 derivative identity

Use the operator and grid in `CONSTANT_BOUNDARY_ADJOINT.md`. Assume
`Delta/h^2` stays in a compact subset of `(0,1/(3D))`, and uniformly bounded
piecewise constant drifts `beta_h` converge in L1 to `beta`. All sufficiently
fine steps are nonnegative and substochastic with common positive stay
probability. Write `U_h(s,t)` for the killed backward propagator.

Let `B2` be the centered quadratic cardinal spline. Telescoping
`B3'(z)=B2(z+1/2)-B2(z-1/2)` gives

\[
 \boxed{\partial_g\sum_k B_3((g-y_k)/h)u_k
   =\sum_{k=0}^{N-2}B_2((g-(k+1)h)/h)
                      \frac{u_{k+1}-u_k}{h}.}\tag{1}
\]

When the full stencil is inside the corridor, the weights on the right
are nonnegative and sum to one. The raw initial/reset derivative is
exactly a convex average of resolved backward spatial gradients. The
code's normalization is one in exact arithmetic and has zero derivative.

## 2. Discrete heat-gradient bounds proved from the walk

Write `A_beta=A_0+beta B_h`. The interior drift operator is the centered
first difference. At the endpoints it is `(u_1-u_0)/(2h)` and
`(u_{N-1}-u_{N-2})/(2h)`, as obtained from the actual endpoint rows.

For zero drift, `S_h=I+Delta A_0` is a whole-line lazy walk after odd
reflection at both physical walls. Its one-step weights are `r,1-2r,r`,
where `r=D Delta/h^2<1/3`. The ghost value `u_{-1}=-u_0` gives the actual
lower stay probability `1-3r`, and similarly at the upper wall.

The whole-line n-step kernel q_n is symmetric unimodal: symmetric
unimodal integer distributions are mixtures of uniforms on centered
integer intervals, and convolution preserves unimodality. Consequently
`sum_j |q_n(j+1)-q_n(j)|=2q_n(0)`. Its characteristic function
`1-2r+2r cos(z)` has absolute value at most `exp(-c r z^2)` on `[-pi,pi]`
for a common c>0. Fourier inversion gives `q_n(0)<=C/sqrt(1+nr)`.
Splitting n into two nearly equal parts bounds the second difference by
the product of the two first-difference l1 norms. Therefore

\[
 \|D_hS_h^nf\|_\infty\le C\|f\|_\infty(n\Delta+\Delta)^{-1/2},
 \quad
 \|D_h^2S_h^nf\|_\infty\le C\|f\|_\infty(n\Delta+\Delta)^{-1}.
 \tag{2}
\]

These apply to the bounded odd extension. The n=0 estimates follow from
`Delta comparable to h^2`. Include the boundary edge differences
`2u_0/h` and `-2u_{N-1}/h` in the norm `||D_*u||`. Then
`||B_hu||<=||D_*u||`.

For `0<alpha<1`, take the smaller of twice the first estimate and spatial
distance times the second estimate. This gives, on grid edges,

\[
 |D_hS_h^nf(y)-D_hS_h^nf(z)|
 \le C\|f\|_\infty|y-z|^\alpha
                 (n\Delta+\Delta)^{-(1+\alpha)/2}.\tag{3}
\]

## 3. Time-dependent drift

Expanding at the first drift insertion gives the exact discrete identity

\[
 U_h(s,t)=S_h^n+\Delta\sum_{j=0}^{n-1}S_h^j\beta_h(s+j\Delta)B_h
                       U_h(s+(j+1)\Delta,t),\quad n\Delta=t-s.
 \tag{4}
\]

Set `M_H=sup sqrt(n Delta+Delta)||D_*U_h||` over all starts and durations
at most H. Combining (2), (4) and `||B_hu||<=||D_*u||`, and using the
bounded sum `sum_{j=0}^{n-1}[(j+1)(n-j)]^{-1/2}`, yields
`M_H<=C+C' ||beta||_infinity sqrt(H+Delta) M_H`. A common small H makes
the last coefficient less than 1/2. For longer times, split off a fixed
initial short interval and use the substochastic contraction for the
remaining propagator. Thus, for every finite T,

\[
 \boxed{\|D_*U_h(s,t)\|_{\infty\to\infty}
                     \le C_T(t-s+\Delta)^{-1/2}.}\tag{5}
\]

Apply (3) in (4), then (5) on the remaining propagator. The resulting
discrete beta sum has exponents `(1+alpha)/2<1` and `1/2<1`. It gives

\[
 |D_hU_h(s,t)f(y)-D_hU_h(s,t)f(z)|
 \le C_T\|f\|_\infty|y-z|^\alpha
 \{(t-s+\Delta)^{-(1+\alpha)/2}+(t-s+\Delta)^{-\alpha/2}\}.
 \tag{6}
\]

This is a mesh-independent spatial Holder bound for backward gradients
away from zero elapsed time. No drifted heat-gradient estimate has been
assumed to obtain it.

## 4. Identify the start-derivative limit

The established killed-cohort forward convergence, or its direct
bounded-increment martingale proof for `beta_h -> beta` in L1, gives
uniform convergence `U_h(s,t)f_h -> U(s,t)f` on compact interior start
sets for bounded continuous f. For positive elapsed times (5)--(6) make
interpolated edge gradients bounded and equicontinuous. Any subsequential
gradient limit is the derivative of the uniform value limit: integrate
between two interior points and pass to the limit. The continuous killed
expectation is spatially C1 by its heat-kernel expansion, so that derivative
is the unique possible limit. Alternatively, compare to a fixed small
spatial secant using (6), first refine the mesh and then the secant.

Combining this argument with (1) proves

\[
 \boxed{\partial_g\sum_kw_k(g)(U_h(s,t)f_h)_k
                \longrightarrow\partial_g(U(s,t)f)(g),\quad t>s.}
 \tag{7}
\]

The bound `C_T||f||/sqrt(t-s+Delta)` is integrable in final time. Thus
convergence also holds after time integration, by separating a short
interval near t=s whose integral is O(sqrt(epsilon)).

## 5. Typed exits and the endpoint defect

Let `ell_-(y)=1-y/L`, `ell_+(y)=y/L`, and E_h indicate the two endpoint
cells. Stopped discrete Dynkin's formula gives exactly

\[
 F_h^-(s,t)=\ell_- -U_h(s,t)\ell_-
 -L^{-1}\sum_{u=s}^{t-\Delta}\Delta\beta_h(u)U_h(s,u)(1-E_h/2),
 \tag{8}
\]

with the opposite sign in the last term for F_h^+. The factor 1/2 is
necessary: the stopped generator of a linear field has endpoint drift
beta/2, rather than beta.

Each cohort is killed at most once and its endpoint killing rate is
`q_h=2D/h^2`. Therefore the endpoint correction obeys

\[
 \left\|\sum_u\Delta\beta_h(u)U_h(s,u)E_h\right\|_\infty
                 \le\|\beta_h\|_\infty h^2/(2D).\tag{9}
\]

For its initial-location derivative, multiply this backward-value bound
by the B3 derivative l1 bound `8/(3h)`: the result is O(h) and vanishes.
Here the parameter changes only initial deposition; we do not differentiate
the drift or assume that the derivative of occupation itself is small.

The other terms of (8) converge with their start derivatives by (7), (5)
and dominated time integration. They limit to the continuous stopped-Dynkin
formula for each exit type. Hence

\[
 \partial_g\{w(g)^TF_h^\pm(s,t)\}\longrightarrow
                       \partial_gF^\pm(s,t;g).\tag{10}
\]

This proves both typed exits rather than inferring them from survival.
A first-exit payoff C1 (or uniformly bounded variation) in exit time can
be included by discrete summation by parts and continuous Stieltjes
integration by parts. A changing future-renewal payoff must first be
shown to have that uniform time regularity before this extension is used
in the full feedback network.

## 6. Prescribed drift-direction derivatives

Fix a bounded direction w(t), with cell averages w_h converging in L2.
Hold initial/reset locations fixed for this partial derivative. Interior
right/left transition probabilities have derivatives `+Delta w_h/(2h)`
and `-Delta w_h/(2h)`, with zero stay derivative. At endpoints, neighbor
and stay derivatives cancel; killing probability has derivative zero.

The sum S_h of transition log-derivatives before exit is a martingale.
Uniform positivity and CFL slack give jumps O(h||w||), a total second
moment bounded by C integral w_h^2, and interior variance increment

\[
 \frac{\Delta w_h^2}{4h^2}(a_+^{-1}+a_-^{-1})
       =\frac{\Delta w_h^2}{2D}+O(h^2\Delta w_h^2).
\]

Its covariance increment with centered active displacement is exactly
Delta w_h. Endpoint discrepancies vanish in expectation by the O(h^2)
endpoint occupation bound. Artificially continue the two martingales after
exit for the limit argument alone. Their joint martingale limit, stopped
at the converging exit time, is
`(sigma W, sigma^{-1} integral w dW)`. Consequently

\[
 D_\beta\mathbb E_h[F_h][w_h]=\mathbb E_h[F_hS_h]
 \longrightarrow\sigma^{-1}\mathbb E[F\int_0^{t\wedge\zeta}w\,dW]
 \tag{11}
\]

for bounded active/typed-exit observables with the null fixed-time
discontinuity set. The uniform second moment supplies uniform
integrability. For boundary-velocity direction w, relative drift changes
by -w and the sign is reversed. Current-field changes are added directly;
initial-location changes use (7)/(10), not a likelihood between distinct
deterministic starting points.

## 7. Input directions need a common physical-time embedding

Point evaluation is not defined on L-infinity equivalence classes. One can
change a function at every grid point without changing its continuous
class, yet change every sampled discrete input. Thus operator-norm input
gradient convergence for arbitrary representative point sampling would be
false even for a smooth ODE.

Use amplitudes of fixed physical ZOH knots refined by repeating samples,
or cell-average projections of fixed directions. These are the directions
in (11). The remaining full hidden/input adjoint theorem must retain that
common physical-time convention.
