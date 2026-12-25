# A fixed-physical-wall temporal probability model and its reverse pass

This note defines a new finite-step research model using the stationary
[fixed-H fields](../fixed_upper_cost_20261222/README.md). It supplies the
moving-coordinate derivation, probability invariants, reset/refractory clock,
and analytic reverse equations. The old
[fixed-L network](../reflected_network_20261221/TRAINABILITY.md) uses another
geometry and another time integrator; its derivative checks do not validate
this model. Numerical results belong in a separate execution record.

All physical constants, grid sizes and time intervals are fixed during a
derivative evaluation. The boundary and its controller are differentiable.
The exact-real formulas below are distinguished from their finite-precision
evaluation and from the continuum diffusion they approximate.

## 1. Continuous moving-boundary law with a fixed upper wall

Fix `D>0`, drift `mu`, upper reflection `H`, reset `R<H`, and refractory
duration `tau>0`. Let the actual absorbing boundary `b(t)<R` be continuously
differentiable, and put `L(t)=H-b(t)`, `v(t)=b'(t)`. In physical coordinates,
the active density `p(x,t)` and physical flux `j=mu*p-D*p_x` satisfy

\[
 p_t=-\partial_x j+\ell(t)\delta_R,\qquad b(t)<x<H,
 \quad p(b(t),t)=0,\quad j(H,t)=0.                 \tag{1}
\]

The outgoing event rate is `e(t)=-j(b(t),t)>=0`. The boundary-sweep term
`v*p(b,t)` vanishes for the absorbing trace, but the moving coordinate terms
inside the domain do not. A refractory elapsed-age density `q(a,t)` obeys
`q_t+q_a=0`, `q(0,t)=e(t)`, and `ell(t)=q(tau,t)`; an initial refractory
history must be specified. Consequently active plus refractory mass is
constant. This probability law describes repeatable events followed by
delayed reset, not a one-time terminal default.

Use fixed reference coordinate `y=(x-b)/L` and mass density
`rho(y,t)=L*p(b+Ly,t)`. The mesh velocity at fixed `y` is `v*(1-y)`.
Direct differentiation of (1) gives

\[
 \rho_t=-\partial_y J+\ell(t)\delta_{y_R(t)},\quad
 J=a(y,t)\rho-d(t)\rho_y,\quad
 a=\frac{\mu-v(1-y)}L,\quad d=\frac D{L^2},
 \quad y_R=\frac{R-b}L.                            \tag{2}
\]

Here `rho(0,t)=0`, `J(1,t)=0`, and `e(t)=-J(0,t)`.
At `y=1` the mesh velocity is zero: the upper wall is physically fixed.
For nonzero drift reflection means zero total flux, not `rho_y(1,t)=0`.
The factors `1/L`, `1/L^2` and the position-dependent mesh velocity are
essential; substituting the old fixed-L relative drift `mu-v` omits them.

## 2. Boundary control and a precisely defined finite step

Let `beta(K)` be the fixed-H compatible-cost inverse, on a compact cost box
strictly inside `K>max(0,K_min)`. The target boundary is `t=beta(K)`. For
fixed relaxation `gamma>0` and step `dt>0`, define

\[
 \alpha=1-e^{-\gamma dt},\qquad
 b^+=(1-\alpha)b+\alpha t,\qquad
 v=\frac{b^+-b}{dt}.                              \tag{3}
\]

The boundary interval is invariant because (3) is a convex combination.
The target `t` and the actual state `b` have different roles. Stationary
fields evaluated at the actual boundary correspond to `K_H(b)`, which
generally differs from the controller's target cost `K`. Neither the lagged
boundary nor a changing environment is asserted to solve the stationary
optimal-control problem at every time.

For this discrete model, hold the old `b`, `L=H-b` and velocity (3) fixed in
(2) over the step. The coordinate mesh ends at `b^+`, but the generator's
coefficients are the old-geometry values. This is a frozen-coefficient ALE
discretization, first-order in time under the usual smooth-solution
consistency assumptions; it is not an exact solution for a finite moving
interval. Finite-step derivatives below differentiate this specified model.

### Exponentially fitted flux and the killed generator

Use `N` active cells, `h=1/N`, centers `y_j=(j+1/2)h`, and cell masses `m_j`.
For an interior face `y_f=(j+1)h`, let `z=a(y_f)h/d` and define the Bernoulli
function and two transition rates

\[
 B(z)=\frac{z}{e^z-1},\quad B(0)=1,\qquad
 r_j=\frac d{h^2}B(-z),\quad l_{j+1}=\frac d{h^2}B(z). \tag{4}
\]

These follow by solving `J=a*rho-d*rho_y` with constant face coefficients
between adjacent centers and matching their two density values. They are
positive for every finite real `z`; there is no positive-part drift kink.
The lower face is half a cell from the first center, so its absorption rate
uses that distance rather than the interior spacing:

\[
 c=\frac{2d}{h^2}B\!\left(\frac{a(0)h}{2d}\right)>0. \tag{5}
\]

The matrix `Q` uses column-vector mass convention. Each link adds `r_j`
to `Q[j+1,j]`, `l_(j+1)` to `Q[j,j+1]`, and subtracts the corresponding
outgoing rate from each diagonal. Subtract `c` from `Q[0,0]`. There is no
edge beyond the uppermost cell; this implements `J(1)=0` directly.
Thus `Q` is Metzler and `1^T Q=-c*e_0^T`.

Advance only the old active mass by backward Euler:

\[
 A=I-dt Q,\qquad w=A^{-1}m,\qquad E=dt\,c\,w_0.    \tag{6}
\]

`E` is the mass counted as newly absorbed during this discrete step.
The rate `E/dt` is a population event-flow observable.

### A deterministic refractory queue and reset at the new geometry

Choose an integer `M>=1` with `tau=M*dt`. At a stored time, refractory slot
`q_k` has remaining clock `(k+1)dt`, for `k=0,...,M-1`. Let `m_rel=q_0` be the
mass released at the end of the current step. A new event is timestamped
at this end time and enters the last slot, with remaining clock `tau`.

Let `d_j(b^+)` be the cardinal cubic B-spline deposit at physical `R`:

\[
 s=\frac{R-b^+}{h(H-b^+)}-\frac12,\qquad d_j=B_3(s-j), \tag{7}
\]

where `B_3(z)=(4-6z^2+3|z|^3)/6` for `|z|<1`,
`B_3(z)=(2-|z|)^3/6` for `1<=|z|<2`, and zero outside.
Require the complete support to remain inside the grid; the sufficient
closed support condition is `s in [1,N-2]`, with a strict margin used when
perturbing parameters. The executable admits the open interval
`1<s<N-2`; it rejects support truncation. Then the exact partition identities give

\[
 d_j\ge0,\quad \sum_jd_j=1,\quad
 \sum_j[b^++(H-b^+)y_j]d_j=R.                      \tag{8}
\]

No truncation, clipping or renormalization is part of this deposit.
The support width is proportional to the physical grid spacing, so it is
a regularized point reset, not an exact Dirac mass at finite `N`.

The full step is

\[
 m^+=w+m_{\rm rel} d(b^+),\quad
 q_k^+=q_{k+1}\ (k<M-1),\quad q_{M-1}^+=E.         \tag{9}
\]

Released mass does not diffuse again in the same step. A newly absorbed
mass cannot be released in that step. The clock in (9) is an exact M-step
delay for the discrete end-of-step event timestamps; a continuous first
passage can occur earlier within the step, so its timing is approximated.
Refining `dt` at fixed physical `tau` requires changing `M` accordingly.

## 3. Probability and differentiability theorems

**Proposition 1 — invariant probability domain.** Suppose the old active
and refractory masses are nonnegative with total one, the actual and target
boundaries lie in the declared interval, and the reset-support condition
holds throughout it. Then (3)-(9) preserve this boundary interval,
nonnegativity, and total probability, for every `dt>0` in exact arithmetic.

**Proof.** `A` has nonpositive off-diagonal entries and each column's
diagonal exceeds the sum of its off-diagonal magnitudes by at least one.
It is a nonsingular M-matrix, so `A^-1>=0`. Summing (6) gives
`sum(w)+E=sum(m)`. Equations (8)-(9) transfer the same nonnegative released
mass from the queue to active bins and the same absorbed mass in the other
direction. The convex update (3) proves the boundary assertion. There is
no explicit-diffusion CFL requirement for this implicit step. This does
not imply accuracy at large `dt`. ∎

For fixed `b,t`, the mass update is column-stochastic, hence has induced
`l1` norm one. Also `||(I-dt Q)^-1||_1<=1`. These are probability-state
properties, not a contraction theorem for the whole nonlinear controller.

**Proposition 2 — finite-horizon derivatives.** At fixed `N,M,dt` and fixed
physical constants, the real-arithmetic law (3)-(9) is C2 on an admissible
open domain. If the target controller is only C1, the composed finite-step
network is C1. Its Jacobian is bounded on each compact admissible
parameter/input set for a fixed finite horizon.

**Proof.** `B` has an analytic removable singularity at zero; `L>0` and
`A` is invertible. The compatible-cost inverse is smooth away from its
domain endpoint. Cardinal cubic B-splines and their first two derivatives
match across support knots; enumerating the nonzero support by an integer
index does not introduce a new mathematical discontinuity. Matrix inverse,
finite sums and composition give the stated regularity. Compactness gives
the finite-horizon bound. It need not remain uniform as the horizon or
grid resolution increases. ∎

Finite-precision branches, condition checks and rejected scalar solves
remain numerical implementation issues. These propositions do not prove
global differentiability of every branch of a literal floating program.

## 4. Complete law VJP, including geometric derivatives

Treat old `b` and `v` as independent while differentiating the generator.
At fixed face coordinate `y_f`,

\[
 a_b=a/L,\quad d_b=2d/L,\quad
 a_v=-(1-y_f)/L,\quad d_v=0.                      \tag{10}
\]

For `z=a*h/d`, this gives `z_b=-z/L` and
`z_v=-h(1-y_f)/(Ld)`. Differentiate (4)-(5) with these values, including
the `d/h^2` prefactors. In particular, at the lower half-cell face put
`z_0=a(0)h/(2d)`; then

\[
 c_b=\frac{2d}{h^2L}[2B(z_0)-z_0B'(z_0)],\qquad
 c_v=-\frac{B'(z_0)}{hL}.                         \tag{11}
\]

The right/left interior derivatives can equivalently be written

\[
 (r_j)_b=\frac{d}{h^2L}[2B(-z)+zB'(-z)],\quad
 (l_{j+1})_b=\frac{d}{h^2L}[2B(z)-zB'(z)],
\]
\[
 (r_j)_v=\frac{1-y_f}{hL}B'(-z),\qquad
 (l_{j+1})_v=-\frac{1-y_f}{hL}B'(z).              \tag{12}
\]

Given output cotangents `bar_m_plus`, `bar_q_plus`, `bar_b_plus`, and an
optional separate event cotangent `bar_E_external`, combine

\[
 z_E=\bar q^+_{M-1}+\bar E_{\rm external},\qquad
 u=A^{-T}(\bar m^++dt\,c\,z_E e_0).              \tag{13}
\]

The rate cotangents are

\[
 \bar r_j=dt\,w_j(u_{j+1}-u_j),\quad
 \bar l_{j+1}=dt\,w_{j+1}(u_j-u_{j+1}),\quad
 \bar c=dt\,w_0(z_E-u_0).                        \tag{14}
\]

Consequently `g_b=sum(bar_rate * rate_b)` and
`g_v=sum(bar_rate * rate_v)` include both the implicit transition and the
event output. The remaining mass and queue pullbacks are

\[
 \bar m=u,\quad \bar q_0=d^T\bar m^+,\quad
 \bar q_k=\bar q^+_{k-1}\ (k\ge1),\qquad
 z_b=\bar b^++q_0(d_b(b^+))^T\bar m^+.            \tag{15}
\]

For the deposit derivative in (15),

\[
 s_b=-\frac{H-R}{h(H-b)^2},\qquad
 (d_j)_b=B_3'(s-j)s_b.                           \tag{16}
\]

The derivative of its first physical moment also includes moving centers:
`sum((1-y_j)d_j+x_j(d_j)_b)=0`. Checking only the second term would test
the wrong identity.

Finally chain through the controller-independent boundary target `t`:

\[
 \boxed{\bar b=g_b+(1-\alpha)z_b-\alpha g_v/dt},\qquad
 \boxed{\bar t=\alpha(z_b+g_v/dt)}.               \tag{17}
\]

If `t=beta(K)`, add `bar_K=beta'(K)*bar_t` or pass `bar_t` directly to the
coupled layer's boundary VJP. Any direct observation cotangents of the old
state are added separately. A learned relaxation would additionally require
`bar_gamma=exp(-gamma dt)*(t-b)*(dt*z_b+g_v)`; a fixed-gamma implementation
does not expose that extra parameter derivative.

**Derivation.** Differentiating `A w=m` gives
`dw=A^-1(dm+dt(dQ)w)`. Applying (13) reduces the implicit differential to
`u^T dm+dt u^T(dQ)w`. Each directed link contributes the destination-minus-
source cotangent in (14); the lower kill contributes `-dt*u_0*w_0 dc` while
the separate event contributes `dt*z_E*w_0 dc`. Equations (15)-(17) are the
remaining explicit chain rules. No finite differences or iterations are
part of this analytic pullback.

## 5. Dual-channel observations on the actual geometry

Let `I=V_b(b)`, `N_C=C_b(H)`, and let `c(x,b)=C_b(x)/N_C` and `P(x,b)`
be the normalized Call and delayed Risk from the fixed-H scalar profile.
The symbol `r>0` in this section is that profile's discount rate.
For active centers `x_j=b+(H-b)y_j`, their total shape derivatives are

\[
 \frac d{db}\phi(x_j(b),b)
 =\phi_b\big|_x+(1-y_j)\phi_x
 =K_H'(b)\phi_K+(1-y_j)\phi_x,\quad \phi=c,P.     \tag{18}
\]

Using only the fixed-physical-x cost derivative loses the mesh term.
`N_C` changes with the actual boundary. With the scalar shape constant
`a_H>0` and the discounted hitting transform `h_b`,

\[
 I_b=a_H,\quad (V_b(R))_b=a_H h_b(R),\quad
 (N_C)_b=a_H[h_b(H)-1].                          \tag{19}
\]

For remaining queue clock `u_k=(k+1)dt`, choose the frozen-environment
refractory observations

\[
 c^q_k=\frac{e^{-ru_k}V_b(R)-I}{N_C},\qquad
 P^q_k=1-e^{-ru_k}+e^{-ru_k}P(R,b).               \tag{20}
\]

These are current-field observations, not an exact conditional value for
a future changing boundary. The additive Risk source is essential:
`(r+partial_u)P^q=r` and `P^q(tau)=1-delta+delta P(R)=P(b)`.
Omitting `1-exp(-r u)` changes the observation's value and its mass
cotangents, even though that term has no boundary derivative.

Call obeys `c^q(tau)=K_H(b)/N_C`, whereas the pre-intervention active
Call is zero at `b`. This is the post-intervention continuation state after
the cost has been paid, measured relative to `I`; it has that specified
jump. Smooth pasting of the active field does not make a single trajectory's
Call continuous across this reset accounting. The population observation
is nevertheless a differentiable linear functional of the probability law.

The shape derivatives of (20) are

\[
 (c^q_k)_b=
 \frac{e^{-ru_k}a_Hh_b(R)-a_H}{N_C}
 -c^q_k\frac{(N_C)_b}{N_C},\qquad
 (P^q_k)_b=e^{-ru_k}P_b(R,b)\big|_x.             \tag{21}
\]

The population features sum the active and refractory coefficients against
their respective masses. Mass partials are the coefficient vectors; the
boundary partial is their mass-weighted total shape derivative. Initial
reset `m_0=d(b_0), q_0=0` likewise requires the deposit term in the
initial-boundary pullback. Sequence reverse applies these local pullbacks
in the exact forward order and sends controller credit to the state that
the controller actually read.

## 6. An independent stationary event-rate oracle

Hold `b=t` constant so `v=0`, and let `d_R` denote its reset vector.
For the finite-grid killed generator define

\[
 z=(-Q)^{-1}d_R,\qquad m_Q=\boldsymbol1^Tz.       \tag{22}
\]

`m_Q` is the mean active first-passage time of the continuous-time finite-
state chain. The positive rates connect all active cells to absorption,
so it is finite. For the full *discrete* step (6)-(9), the stationary event
rate is instead

\[
 \boxed{j_{N,dt}=\frac1{\tau+dt+m_Q}}.            \tag{23}
\]

**Proof.** Put `B=(I-dt Q)^-1`, and write the per-step stationary event mass
as `E_*`. Every queue slot then contains `E_*`, and
`m_*=B m_*+E_* d_R`. Since
`(I-B)^-1=I+(-Q)^-1/dt`, the active mass sum equals
`E_*[1+m_Q/dt]`. Adding `M E_*` refractory mass and setting the total to
one proves (23). The chain has a positive active self-transition and all
states communicate, so its stationary distribution is unique. ∎

The extra `dt` is a real bias of backward Euler together with the specified
step/end-of-step update, not a new physical refractory period. Reporting
`1/(tau+m_Q)` as this discrete model's exact steady event rate is incorrect.
The stationary state itself is
`m_* = E_*[d_R+z/dt]`, `q_{k,*}=E_*`.

For the continuum reflected diffusion, the mean first-passage time from
`R` solves `D m''+mu m'=-1`, `m(b)=0`, `m'(H)=0`. Direct integration gives

\[
 m(R;b,H)=-\frac{R-b}{\mu}
 +\frac D{\mu^2}\left[e^{\mu(H-b)/D}-e^{\mu(H-R)/D}\right]
 \quad(\mu\ne0),                                \tag{24}
\]

and `m=[(H-b)(R-b)-(R-b)^2/2]/D` when `mu=0`. Its renewal event rate is
`1/(tau+m)`. At fixed physical `R,H`,
`m_b=[1-exp(mu(H-b)/D)]/mu`, with limit `-(H-b)/D`.
This is separate from a changing-boundary trajectory objective.

An additional spatial oracle exists when `mu=0` and the full cubic deposit
support fits: with physical grid width `dx=(H-b)/N`,

\[
 m_Q=m(R;b,H)-\frac{dx^2}{24D}.                  \tag{25}
\]

Indeed, the discrete backward mean at each center equals the quadratic
continuum mean there plus `dx^2/(8D)`. The cardinal cubic partition has
zero mean displacement and variance `dx^2/3`; averaging that quadratic
subtracts `dx^2/(6D)`, leaving (25). This identity checks absorption's
half-cell distance, fixed-H reflection, and reset moments together.

For independent steady-gradient checks, solve `(-Q)^T lambda=1` and use
`(m_Q)_b=lambda^T[(d_R)_b+Q_b z]` at `v=0`, then
`(j_{N,dt})_b=-j_{N,dt}^2 (m_Q)_b`. A time-dependent controller gradient
must still use the trajectory reverse, not this steady formula.

## 7. Required evidence and interpretation

The implementation should separately report law/observation VJP agreement,
whole-sequence cost and input gradients, invariants, reset knot behavior,
and actual source/input identities. Useful independent numerical checks are
the stationary state and rate (23), the zero-drift identity (25), and
time/space refinement toward (24) while holding `tau`, physical horizon,
initial physical law, and input function fixed. Changing `N` also changes
the regularized reset width. These are convergence diagnostics, not a
general continuum or gradient-convergence proof.

Trace pullbacks must bind the same physical model, mesh and clock as their
primal. The reference retains an operator signature in each step and
observation and rejects mismatched consumers. Its state admission rejects
negative or nonfinite mass; it does not clip a negative numerical result
back to the probability simplex.

A one-cell flux can remain positive in a stationary population because
mass repeatedly enters refractory state and returns at reset. That does
not assert an autonomous periodic orbit of a deterministic scalar neuron.
Probability conservation and implicit-step positivity do not establish
nonlinear network contraction, trained task quality, hardware efficiency,
or replacement of BP. The constructive result is a fully specified
fixed-H event-flow probability step with a corresponding analytic reverse.
