# A moving-boundary Brownian law with fixed physical reset and refractory age

## What is closed here

For a **prescribed continuously differentiable boundary** `b(t)`, this module
provides one consistent probability evolution, its renewal representation,
mass/positivity argument, and a positive finite-volume approximation. The
active generator is exactly the Brownian generator used by the new local QVI
and smooth risk construction. The refractory state is part of the law.

This closes a missing forward-dynamics component. It does not turn a
fixed-current-law algebraic controller into a proved optimal time-dependent
network. In particular, frozen local values are not automatically the values
of a future policy whose boundary continues to change.

### Historical source-time convention and the later end-frame correction

The sealed reference code and results in this directory retain midpoint-wall
reset injection. A released mass is deposited at `a-b(t+dt/2)`, whereas the
completed active law is interpreted in the end frame `b(t+dt)`. Its physical
release mean therefore differs from `a` by `b(t+dt)-b(t+dt/2)`, approximately
`dt*b_dot/2`. This is an O(dt) source-time discretization error that disappears
with refinement, but it is not an exact end-of-step point reset. The continuum
law proved below is unchanged; constant-wall oracle tests are unaffected.

The later temporal-network implementation in
`../qvi_temporal_network/neuron.py` and its independently assembled dense
`numpy_oracle.py` use `a-b_new` for end-of-step release. Their physical release
first moment is `a` up to roundoff, and their qualification includes a pure
release test and the erroneous old-frame rule as a negative control. Do not
transfer that stronger discrete property to this historical midpoint version.
This documentation correction changes no sealed source or result file.

## 1. Process and physical-coordinate equations

Fix `mu` in the reals, `sigma>0`, physical reset `a`, and delay `tau>0`. While
active, the state follows

\[
dX_t=\mu\,dt+\sigma\,dB_t,\qquad X_t>b(t).
\]

The first contact with `b(t)` creates an event. The particle enters a
refractory state of elapsed age `s=0`, advances at unit age speed, and is
released after `tau` at the **fixed physical position** `a`. If `a<=b(t)` at
release, this is an immediate new event and another full refractory wait.
It is not an active injection at an inadmissible point.

Let `p(x,t)` be the active density on `x>b(t)` and `h(s,t)` the refractory
age density on `0<s<tau`. Set `D=sigma^2/2`, release rate `ell(t)=h(tau-,t)`,
and split

\[
\ell_A(t)=\ell(t)\mathbf1_{a>b(t)},\qquad
\ell_B(t)=\ell(t)\mathbf1_{a\le b(t)}.
\]

The physical probability current and hit-event flux are

\[
J=\mu p-Dp_x,\qquad
j_H(t)=[\dot b(t)p-J]_{x=b(t)+}=Dp_x(b(t)+,t),
\]

where the last equality uses the absorbing condition `p(b(t),t)=0`. Total
event rate is `j=j_H+ell_B`. The equations are

\[
\begin{aligned}
\partial_t p&=-\partial_xJ+\ell_A(t)\delta_a,
 &x>b(t),\qquad p(b(t),t)&=0,\\
\partial_t h+\partial_s h&=0,
 &0<s<\tau,\qquad h(0,t)&=j_H(t)+\ell_B(t).
\end{aligned}
\]

No probability or running reward is silently propagated through the active
Brownian generator during refractory time.

### Regularity and admissibility

On each finite time interval assume `b` is C1 with bounded derivative, a
nonnegative initial active/age law of total mass one, and zero flux at spatial
infinity. Initial active mass must lie above `b(0)`; any mass at or below the
wall must first be routed through an event. For classical pointwise equations
one also needs the usual compatible density and trace regularity. With atoms,
or when release crosses `a=b(t)`, interpret the equations as measure/weak
equations and the boundary quantities as flux measures when necessary.

A uniform positive reset gap is a convenient sufficient condition for smooth
interior injection estimates. It is **not** needed for the pathwise law or
mass conservation if blocked release is handled as above. Strictly positive
delay prevents accumulation of events: after the first event, consecutive
events are separated by at least `tau`. Brownian paths and the prescribed
continuous boundary define each killed excursion, so concatenating excursions
and deterministic waits constructs a nonexplosive probability process.

## 2. Moving coordinates and conservation

Put `y=x-b(t)>0` and `v(t)=mu-b_dot(t)`. The moving-coordinate density obeys

\[
\boxed{\partial_t p=-\partial_y(v(t)p)+D\partial_{yy}p
 +\ell_A(t)\delta_{a-b(t)},\qquad p(0,t)=0.}
\]

The reset margin is time dependent because the **physical** reset is fixed.
The age equation is unchanged. Although `b_dot` drops out of the Dirichlet
boundary-flux expression, it must remain in the interior drift. Omitting it
evolves a different process.

Integrating in either coordinate system gives

\[
\frac d{dt}\int p=-j_H+\ell_A,\qquad
\frac d{dt}\int_0^\tau h=j_H+\ell_B-\ell=-\frac d{dt}\int p.
\]

Thus total active plus refractory mass is exactly conserved. In physical
coordinates the Reynolds term is `-b_dot p(b(t),t)`; dropping it before
imposing the absorbing boundary would obscure the moving-domain argument.

Positivity follows from the killed Brownian transition kernel and nonnegative
injection, or from the parabolic maximum principle together with positive
age transport. In particular, for a regular nonnegative solution the outward
hit flux `D p_y(0+,t)` is nonnegative.

## 3. Renewal representation and uniqueness for a prescribed wall

Let `K_b(t,x;s,z)` be the nonnegative Brownian transition density killed at
the moving boundary between times `s` and `t`, and `f_b(t|s,z)` its first-hit
density. In a measure formulation the same notation denotes the associated
sub-Markov kernel and first-hit law. Then

\[
\begin{aligned}
p(x,t)&=\int K_b(t,x;0,z)p_0(dz)
 +\int_0^t\ell_A(s)K_b(t,x;s,a)\,ds,\\
j_H(t)&=j_{H,0}(t)+\int_0^t\ell_A(s)f_b(t|s,a)\,ds.
\end{aligned}
\]

Age transport supplies the actual delayed renewal rate:

\[
\ell(t)=
\begin{cases}
h_0(\tau-t),&0\le t<\tau,\\
j(t-\tau),&t\ge\tau.
\end{cases}
\qquad j=j_H+\ell_B.
\]

This is generally a time-inhomogeneous renewal equation, not a convolution
with a stationary first-hit kernel. The method of steps makes the prescribed
wall problem explicit: releases during the next delay interval are determined
by initial ages or events in earlier intervals, after which a linear killed
diffusion problem determines new hit flux. This also gives uniqueness in the
class of laws of the declared process. It is not an existence proof for an
arbitrary simultaneous nonlinear law/boundary feedback equation.

## 4. Pairing the actual law with the two frozen value channels

Let `F_A(x,t)` and `F_R(s,t)` be sufficiently regular phase observables. Their
exact weak balance is

\[
\begin{aligned}
\frac d{dt}\langle F,\rho_t\rangle
={}&\int(\partial_t+\mathcal L)F_A\,p\,dx
 +\int(\partial_t+\partial_s)F_R\,h\,ds\\
 &+j_H[F_R(0,t)-F_A(b(t),t)]\\
 &+\ell_A[F_A(a,t)-F_R(\tau,t)]
 +\ell_B[F_R(0,t)-F_R(\tau,t)].
\end{aligned}
\]

This includes both event transitions and release transitions. It follows by
integration by parts in the forward equations, rather than selecting a second
generator for the value channels.

For fixed discount `r>0` and slope `q>0`, use the new QVI family at the current
boundary, on the domain where the compiled event cost is positive. With
`kappa=(mu+sqrt(mu^2+2r sigma^2))/sigma^2`, define

\[
I_b=\frac q r\left(b+\frac{\sigma^2\kappa}{2r}\right),\quad
C_b(x)=\frac q{r\kappa}
 [\kappa(x-b)+e^{-\kappa(x-b)}-1]\quad(x>b),
\]

and zero `C_b` in the stopping region. Put `U_b=I_b+C_b` and
`c_b=e^{-r tau}U_b(a)-I_b`. The cost can change with `b`; this is the same
compiled local-contract family as the coupled-boundary module.

For the smooth risk channel use

\[
H_b=e^{-\kappa(x-b)_+},\quad
R_b=A_b(2H_b-H_b^2),\quad
A_b=[1-e^{-r\tau}(2H_b(a)-H_b(a)^2)]^{-1},
\]

with source `g_b=A_b(r+sigma^2 kappa^2)H_b^2`. The correct age fields are

\[
C_b^R(s)=e^{-r(\tau-s)}U_b(a)-I_b,\qquad
R_b^R(s)=e^{-r(\tau-s)}R_b(a).
\]

At an event the Call field jumps by `+c_b` and the risk field by `-1`;
the event cost/payoff compensates these remaining-value jumps. Ordinary
release matches the active field at `a`; blocked release creates another
event with the same bookkeeping. These identities hold on both reset-gap
branches.

Let `M_C=E[C_b]` and `M_R=E[R_b]`, including age fields. The weak equation
then reduces to the exact same-generator identities

\[
\boxed{\dot M_R=rM_R-\int g_b p\,dx-j
 +\dot b\,\langle\partial_bR_b,\rho_t\rangle,}
\]

\[
\boxed{\dot M_C=rM_C-q\int xp\,dx+rI_b+c_bj
 +\dot b\,\langle\partial_bC_b,\rho_t\rangle.}
\]

The partial derivatives here hold the physical active state and elapsed age
fixed. In moving coordinates the field-time derivative is instead
`b_dot(partial_b+partial_x)` on the active phase; the `-b_dot` in the generator
cancels the extra spatial term. The numerical checks include this cancellation.

These equations are not a closed two-scalar dynamics: the source moment,
active first moment, event flux and parameter-derivative moments generally
require the full active/age law. Communicating only a boundary does not make
the local law unnecessary.

### Frozen value versus future-feedback value

For a prescribed time-varying boundary and source, the actual future risk
value `V_R(t,x)` satisfies

\[
\partial_tV_R+\mathcal LV_R-rV_R+g_{b(t)}=0,
\qquad
V_R(t,b(t))=1+e^{-r\tau}V_R(t+\tau,a).
\]

The refractory value uses the future release time, not the present frozen
contract. Substituting the instantaneous field `R_{b(t)}(x)` gives the
interior residual `b_dot partial_b R_b` and the boundary defect

\[
e^{-r\tau}[R_{b(t)}(a)-R_{b(t+\tau)}(a)].
\]

The analogous dynamic objective value uses running reward
`qx-lambda g_{b(t)}` and event cost `c_{b(t)}+lambda`, with the same future-time
boundary continuation. The static shared-QVI proof does not remove these
time dependence and delayed-continuation terms. Local value fields remain
well-defined analytic features of the current contract, with the moment
balances above; assigning them the full future-feedback value would be false.

### Smooth signals and sample paths

A C1 boundary signal and C1 state-value channels do not make sample reset
trajectories C1. Nondegenerate Brownian active paths are already not classically
differentiable, and resets change phase and physical state. Even smooth
functions of a Brownian sample path generally retain stochastic variation.
Smooth law-level observations require regularity of the law and flux as well.

## 5. Minimal numerical API and domain

```python
from law import Contract, Law, age_cells_for_cfl

p = Contract(drift=-.4, volatility=.6, reset_level=.8, delay=.5)
M = age_cells_for_cfl(p, spacing=.025, maximum_wall_speed=.21)
sim = Law(p, wall=b, wall_velocity=b_dot,
          length=12., spacing=.025, age_cells=M)
sim.initialize_active_atom(.8)
sim.step()       # one explicit common active/age step
sim.advance(3.)  # end time must be on the same time/age grid
```

`active` and `refractory` store **cell masses**, not densities. Spatial centres
are `sim.y`; physical centres at time `t` are `b(t)+sim.y`. Elapsed-age centres
are `sim.age`; remaining times for the coupled layer are `tau-sim.age`.
`sim.derivative(t)` exposes active/age rates, hit rate, total event rate,
release rate, blocked release rate and escape rate.

The time step is `dt=tau/M`. Interior rates are

\[
k_+=D/h^2+v_+/h,\qquad k_-=D/h^2+(-v)_+/h.
\]

At the left absorbing half-cell the outward rate is
`2D/h^2+(-v)_+/h`, and symmetrically at the artificial right edge. A sufficient
positivity CFL for all cells is

\[
\boxed{\Delta t\left[\frac{3\sigma^2}{2h^2}
 +\frac{|\mu|+\sup|\dot b|}{h}\right]\le1.}
\]

The helper defaults to safety factor 0.8. Each step also checks its actual
coefficient CFL. Age transport has Courant number one and shifts the full
queue by one age cell. The wall and its velocity are evaluated at the step
midpoint. Current-step releases use `a-b(midpoint)`, with positive barycentric
injection onto spatial centres; for a margin within the first half-cell, the
first centre represents it with an O(h) position error. Releases at or below
the wall go to age zero. No negative-mass clipping or probability
renormalization is applied.

The right edge is a numerical absorbing truncation with an explicit escape
ledger. The conserved numerical quantity is active+age+escaped mass. This
ledger is not an added physical neuronal mechanism; accepted experiments
require its probability to be negligible and report it separately. Reset
injections must lie below the numerical right edge.

### Hook for a continuous controller

The law module does not own the controller. Supply coherent `b(t)` and
`b_dot(t)` from a prescribed path or a continuous interpolation of an ODE
step. For example, if `c=c_min+softplus(u)` and
`tau_u u_dot=u_target-u`, then

\[
\dot b=b_c(c)\,\mathrm{sigmoid}(u)\,\dot u,
\qquad |b_c|\le\frac r{q(1-e^{-r\tau})}.
\]

For `u,u_target` in `[-U,U]`, a sufficient wall-speed bound is
`2Ur/[tau_u q(1-exp(-r tau))]`. This supplies an a priori CFL bound. It does
not prove existence or stability of an arbitrary feedback target. Replacing
the wall discontinuously after a fixed-law solve is outside the C1 moving-wall
contract and would need an explicit swept-mass/event rule.

For future autodiff, this particular first-order discretization is only
piecewise differentiable: upwind `max(v,0)` has a kink at `v=0`, reset cell
interpolation changes formula at cell centres, and the blocked-release branch
changes at `a=b`. The analytic C/R fields being C1 does not turn the full
discrete law map into a globally C1 map. A Torch translation must state and
verify its a.e. derivative domain or choose a consistent smooth positive
discretization. A fixed numerical grid/refinement is part of that contract.

## 6. Independent executed checks

The analytic oracle does not use the finite-volume solver. Before any release,
a constant-speed wall gives ordinary killed Brownian motion with drift
`mu-b_dot`, so image-method cell probabilities and the first-hit CDF are exact.
For a constant wall with positive initial/reset gaps `g0,g`, the nth event time
satisfies

\[
T_n-(n-1)\tau\ \stackrel d=\ T_{\mathrm{hit}}(g_0+(n-1)g).
\]

This follows from multiplicativity of independent first-hit Laplace
transforms and their exponential dependence on starting distance. Thus
`E N(t)` is a finite sum of exact first-hit CDFs, and refractory probability is
`E N(t)-E N(t-tau)`. These test repeated resets, not only the first excursion.

The retained initial experiment failed its right-truncation gate and one
coarse/fine weak-moment gate. `RESULTS_INITIAL.json` retains those failures.
The declared follow-up enlarged the domain from 8 to 12 and added one finer
grid without relaxing any gate. `RESULTS.json` records all four refinements
`h=0.1,0.05,0.025,0.0125` and the complete source hashes.

| Refined executed result | Value |
|---|---:|
| Maximum active+age+escape mass error | 8.88e-16 |
| Minimum cell mass | 0 |
| Maximum escape probability | 1.51e-18 |
| Constant-wall exact expected events at t=6 | 2.44961457699 |
| Finest-grid expected-events error | 0.00425007 |
| Finest-grid refractory-mass error at t=6 | 5.90e-5 |
| Finest-grid linear-wall density L1 error | 0.00915772 |
| Same error when b_dot is incorrectly omitted | 0.16624693 |
| Positive-gap moving-wall Call/R moment defects | 0.0037370 / 0.0018120 |
| Crossed-wall Call/R moment defects | 0.00017454 / 0.00024407 |
| Crossed-wall expected blocked-release events by t=3 | 1.92262347 |

These are honest first-order discretization errors, not claims of exact
numerical integration. The density, renewal and channel-moment checks meet
the declared refinement gates. Zero delay and a violated positivity CFL are
refused. An independent agent audited the flux cancellation, blocked-release
branch, half-cell CFL, physical reset and analytic renewal oracle without
reusing the solver as an oracle.

Reproduce from this directory with `OPENBLAS_NUM_THREADS=1 python qualify.py`.
The script refuses to overwrite existing results; move the prior file
explicitly if conducting a new run.

## 7. Exact remaining global assumptions

To go from this forward law to a trained network, the next layer must declare
the continuous boundary/control scheduler, initial full laws, objective and
terminal/discount convention, admissible feedback and parameter domains, and
the derivative convention for the chosen numerical law. For an optimality
claim it also needs a dynamic programming or verification argument for that
actual coupled time-dependent objective, including refractory future-time
continuations. Pointwise contraction of the fixed-law algebraic controller
does not provide these statements.

This module supplies the prescribed-wall probability law and its exact
channel pairing. It leaves those network and global-control claims open.
