# Continuous sensitivity through moving boundaries and every delayed reset

## Result and relation to the existing work

The existing first-window sensitivity proof fixes the initial boundary and
excludes every reset release. The later start-kernel proof differentiates the
reset location while holding its birth measure fixed. This note supplies a
different formulation that differentiates **the complete birth measure as
well as the boundary and reset geometry**. It preserves the finite upper
escape boundary of the actual temporal model.

For a prescribed Lipschitz boundary, both typed exit densities solve one
two-component Volterra equation. Its coefficients are explicit Gaussian
functions. The boundary-to-flow map is Fréchet C1 from `W^{1,infinity}` to
`L^{infinity}` on every finite horizon with positive initial/reset gaps.
The full-law Call/Risk observations are C1 as well. A short-window estimate
then connects this result to the actual boundary feedback, establishing
finite-horizon C1 dependence on all 76 hidden parameters and bounded input
paths of the 166-parameter temporal architecture.

The result includes continuous boundaries whose velocity jumps at fixed
input knots. It does not require an input interpolation that smooths away
ZOH transitions. The implementation provides prescribed-boundary flow,
observation, tangent and adjoint solvers; the complete feedback sensitivity
claim below is a mathematical result, not a claim that 76 continuum
parameter directions were numerically checked in this file.

The Volterra identities are exact continuum identities. Their implemented
quadrature is approximate and currently costs quadratic time in the number
of time points. This result does not prove convergence of the existing
finite-volume hidden gradients, optimality of the whole task-trained
network, or a task-quality/training-time advantage.

## 1. Model, function spaces and assumptions

Fix a finite `T`, drift `mu`, volatility `sigma>0`, corridor length `L>0`,
reset delay `tau>0`, initial physical position `x0`, and reset physical
position `a`. Let `b` belong to `W^{1,infinity}(0,T)`, using its unique
Lipschitz representative. Set

\[
 B_0(t)=b(t),\qquad B_1(t)=b(t)+L,\qquad e_0=1,\ e_1=-1.
\]

In the active phase, `dX=mu dt+sigma dW`. A lower exit produces an event,
then a refractory period of exactly `tau`, followed by restart at `a`.
An upper exit goes to a permanent escape state. Initially all mass is
active at `x0`. Require a common positive gap `eta`:

\[
 \eta<x_0-b(0)<L-\eta,\qquad
 \eta<a-b(t)<L-\eta\quad(0\le t\le T).
 \tag{1}
\]

Statements are local on the open set of boundaries satisfying strict
inequalities in (1), with uniformly bounded `W^{1,infinity}` norm.
This is an actual open domain for Fréchet differentiation. Changing `b(0)`
is included while `x0` and `a` remain fixed in physical coordinates.
There is no initial refractory mass. The temporal model's continuous target
starts at `a`. Its finite implementation uses B3 deposition with physical
mean `a` and variance `h^2/3`, which converges to this Dirac law; the finite
initialization itself is not identified with an exact point mass.

There can be at most `1+floor(T/tau)` lower events per trajectory. An
infinite number of regeneration steps on this finite horizon is excluded
by the model itself, without a small-coupling assumption.

Write the free transition density as

\[
 p_u(d)=\frac{1}{\sigma\sqrt{2\pi u}}
              \exp\!\left[-\frac{d^2}{2\sigma^2u}\right],\quad u>0.
 \tag{2}
\]

Boundary velocities below are defined almost everywhere. The value of
`b'` at a fixed jump time has no effect on the continuum integrals.

## 2. Two typed first-exit equations

For an excursion born at time `r` at the physical point `x`, define

\[
 g_i(t;r,x)=e_i\left\{\frac{x-B_i(t)}{t-r}+b'(t)\right\}
          p_{t-r}\!\left(x+\mu(t-r)-B_i(t)\right),\quad t>r,
 \tag{3}
\]

and the boundary-to-boundary kernels

\[
 K_{ij}(t,s)=e_i\left\{\frac{B_i(t)-B_j(s)}{t-s}-b'(t)\right\}
          p_{t-s}\!\left(B_i(t)-B_j(s)-\mu(t-s)\right).
 \tag{4}
\]

Let `f_i(t;r,x)` denote the density of the first exit at wall `i`, including
its exit type. Then

\[
 f_i(t;r,x)=g_i(t;r,x)
          +\sum_{j=0}^1\int_r^t K_{ij}(t,s)f_j(s;r,x)\,ds.
 \tag{5}
\]

**Derivation and signs.** For a smooth boundary, apply the strong Markov
property at the first exit to the free probability of ending below
`B_0(t)` and above `B_1(t)`. Differentiating each Gaussian-tail identity
in `t` produces one half of the appropriate exit density at its same-wall
endpoint. At either wall the killed density vanishes, so the corresponding
free boundary density equals the sum of the two post-exit density
integrals. Subtracting this identity multiplied by `b'(t)-mu` in the lower
equation, and by `mu-b'(t)` in the upper equation, gives (3)--(5).
The opposite signs `e_0=1,e_1=-1` are necessary. The upper equation counts
escape, not a second regenerative event.

The same-wall version is the Durbin second-kind equation, as reviewed by
Zipkin (2011), equations (1)--(2). The coupled two-wall formula here also
follows directly from the two free Gaussian-tail identities. No finance
pricing formula is substituted for this diffusion's first-exit law.

For Lipschitz `b`, smooth uniformly Lipschitz approximations converge
uniformly to `b`, with their derivatives converging almost everywhere.
The bounds in Section 4 dominate their sources and kernels. Iterating the
Volterra equation and dominated convergence gives convergence of the
densities almost everywhere and in finite `L^p` spaces. On the probability
side, Brownian motion with bounded deterministic drift immediately crosses
either wall after first touching it. Uniform boundary convergence therefore
gives convergence of the first-exit time and type almost surely, except on
null terminal-time events. The limiting densities in (5) are consequently
the actual typed exit densities. This establishes (5) almost everywhere
without assuming continuous velocity.

## 3. Eliminate all cohort kernels from the renewal equation

Let `j_0` be the expected lower-event density, counting repeated events,
and let `j_1` be the upper-escape density. Strong Markov regeneration gives

\[
 j_i(t)=f_i(t;0,x_0)+
          \int_0^{t-\tau}j_0(s)f_i(t;s+\tau,a)\,ds.
 \tag{6}
\]

The integral is zero when `t<=tau`. Insert (5) into every term and exchange
the integrals. The expression multiplying `K_{ij}(t,u)` is precisely
`j_j(u)`. Therefore the full process satisfies one equation:

\[
 \boxed{j(t)=g(t;0,x_0)+\int_0^t H(t,s)j(s)\,ds,}
 \tag{7}
\]

\[
 \boxed{H_{ij}(t,s)=K_{ij}(t,s)+
       1_{\{j=0,\ s+\tau<t\}}g_i(t;s+\tau,a).}
 \tag{8}
\]

This removes the need to construct an entire two-time library of
first-exit kernels before composing renewals. The source in (8) restarts
at the **fixed physical** `a`. It does not freeze the relative reset gap,
and the boundary is not frozen between time points in the continuum model.

The resulting continuum conservation identities are

\[
 R(t)=\int_{\max(0,t-\tau)}^t j_0(s)ds,\quad
 E(t)=\int_0^t j_1(s)ds,\quad A(t)=1-R(t)-E(t).
 \tag{9}
\]

`R` is refractory probability; `E` is escaped probability. The integral of
`j_0` can exceed one because it is an expected event count. Neither `j_0`
nor its integral is relabeled as a default probability or a Put price.

## 4. Uniform bounds and the Fréchet derivative

On a neighborhood with `|b'|<=B`, the same-wall displacement in (4) is
at most `(B+|mu|)(t-s)`. The coefficient before the Gaussian is at most
`2B`. Thus its kernel is bounded by `C(t-s)^{-1/2}`. For opposite walls,
the displacement is `+/-L+O(t-s)`; near the diagonal the Gaussian adds
`exp[-L^2/(C(t-s))]`, which dominates all polynomial denominators.

For the reset source at `t=s+tau`, condition (1) likewise supplies
`exp[-eta^2/(C(t-s-tau))]`. Its value and boundary derivatives extend by
zero across that interface. No derivative of an indicator or a missing
Dirac term appears there. The initial source has the same property at 0.

For a perturbation `h` in `W^{1,infinity}`, put `u=t-s`,
`A_ij=(B_i(t)-B_j(s))/u-b'(t)` and
`d_ij=B_i(t)-B_j(s)-mu*u`. The exact variations are

\[
 DK_{ij}[h](t,s)=e_i p_u(d_{ij})\left[
 \frac{h(t)-h(s)}u-h'(t)
 -\frac{A_{ij}d_{ij}}{\sigma^2u}\{h(t)-h(s)\}\right],
 \tag{10}
\]

\[
 Dg_i[h](t;r,x)=e_i p_u(d)\left[
 -\frac{h(t)}u+h'(t)+\frac{A d h(t)}{\sigma^2u}\right],
 \quad
 A=\frac{x-B_i(t)}u+b'(t),\quad d=x+\mu u-B_i(t).
 \tag{11}
\]

The second expression keeps `x` fixed physically. It applies both to the
initial source and to every reset source, and is why an initial-boundary
variation is included rather than silently discarded.

Since `|h(t)-h(s)|<=||h'||_infinity*u`, (10) is bounded by
`C||h||_{W1infinity}/sqrt(u)`. A second variation of the Gaussian contains

\[
 p_u(d)\left\{\frac{d^2\,\Delta h_1\Delta h_2}{\sigma^4u^2}
                    -\frac{\Delta h_1\Delta h_2}{\sigma^2u}\right\},
\]

which has the same integrable bound after including its coefficient.
The positive-gap exponential bounds provide it for (11) and the reset
interface as well. Consequently, in the weighted kernel norm

\[
 \|H\|_* =\mathop{\rm ess\ sup}_{s<t}\sqrt{t-s}\,\|H(t,s)\|,
\]

`b -> H` and `b -> g` have uniformly bounded second variations on a smaller
neighborhood. Taylor's formula proves Fréchet C1, including a remainder
bounded by `C||h||_{W1infinity}^2`; this is stronger than checking a few
directional finite differences.

If `|H(t,s)|<=C/sqrt(t-s)`, repeated beta integrals give

\[
 \|\mathcal H^n\|_{\infty\to\infty}
 \le \frac{(C\sqrt\pi)^nT^{n/2}}{\Gamma(1+n/2)}.
 \tag{12}
\]

The series of bounds converges for every finite `T`. Hence `I-H` is
invertible by its Volterra resolvent, without requiring `||H||<1`.
Differentiating (7) now proves

\[
 \boxed{Dj[b]h=(I-\mathcal H_b)^{-1}
       \{Dg[b]h+(D\mathcal H_b[h])j_b\}.}
 \tag{13}
\]

It follows that `b -> j` is Fréchet C1 from the stated open
`W^{1,infinity}` domain into `L^{infinity}(0,T;R^2)`. The derivative
includes every renewal of the random birth measure. A fixed finite
horizon is essential to the bound; (12) does not promise uniformly small
long-sequence gradients.

## 5. Full-law observations, including the refractory phase

Let `F(y,b)` be any of the current smooth active fields on `0<=y<=L`,
and let `G(v,b)` be its refractory field at remaining waiting time
`0<=v<=tau`. Assume bounded continuous derivatives through order two on
the admitted compact arguments. Both normalized QVI Call and Risk fields
in the temporal implementation satisfy this assumption.

Define the truncated free-Gaussian potential

\[
 Q_F(t;r,x)=\int_0^L F(y,b(t))\,
        p_{t-r}(y+b(t)-x-\mu(t-r))\,dy.
 \tag{14}
\]

The exact full-law observation is

\[
\begin{split}
 m_F(t)={}&Q_F(t;0,x_0)
  -\sum_{j=0}^1\int_0^t j_j(s)Q_F(t;s,B_j(s))ds\\
 &+\int_0^{t-\tau}j_0(s)Q_F(t;s+\tau,a)ds
  +\int_{\max(0,t-\tau)}^t j_0(s)G(\tau-t+s,b(t))ds.
\end{split}\tag{15}
\]

This follows from subtracting the free continuations after every typed
exit and adding the free continuations from every lower reset. It tracks
the full probability law without assuming that two moments close that
law under time evolution.

For a free Gaussian with relative mean
`m=x+mu*(t-r)-b(t)`, direct differentiation of (14) gives

\[
 DQ_F=h(t)Q_{F_b}+(\delta x-h(t))\partial_mQ_F.
 \tag{16}
\]

Here `delta x=h(s)` at a boundary sink, but `delta x=0` at the initial
and fixed-physical-reset sources. The separate `Dj` terms obtained by
differentiating every integral of (15) are also required.

The potential is bounded by `||F||`. For boundary sinks its mean derivative
is at most `C(1+(t-s)^{-1/2})`, while the accompanying displacement is
`h(s)-h(t)=O(t-s)`. Initial/reset source derivatives are uniformly bounded
at zero elapsed time by their positive gaps and smooth fields. Their
limits are the ordinary derivative of `F` at the interior start. The
same arguments with second derivatives give integrable Taylor remainders.
Thus (15) and (13) prove a Fréchet C1 map into bounded moment paths; the
physical moments and their variations have continuous representatives.

At a zero-time boundary sink, (14) uses the one-sided Gaussian half-mass
limit. This is a limit of the potential under the integral, not a physical
half-reset. The implementation uses that endpoint value in its trapezoid
quadrature. A zero-time reset source is interior and has full unit mass.

For the QVI fields, all potentials are combinations of truncated Gaussian
zeroth/first moments and `E[exp(-kY)1_{0<Y<L}]`. These are elementary
normal-CDF expressions. The implementation does not use a spatial mesh to
compute them; this permits independent comparison with a PDE mesh.

## 6. Connect the boundary derivative to the feedback network

This section is necessary: prescribed-boundary differentiability alone
does not establish differentiability of an endogenous boundary.

For `n` cells, let `b=b0+Jv`, where `(Jv)(t)=integral_0^t v(s)ds`, and
write the controller as

\[
 \Psi_i(v;\theta,x)(t)=\alpha\left[
 B_-+(B_+-B_-)\operatorname{sigmoid}\left(
 d_i(\theta,x(t))-g_{Ci}m_{Ci}[b](t)+g_{Ri}m_{Ri}[b](t)
       +\sum_jL_{ij}\widetilde b_j(t)\right)-b_i(t)\right].
 \tag{17}
\]

All parameters are finite, `g_C,g_R` are smooth softplus functions of
their raw parameters, `b0` is a smooth sigmoid of the initial-boundary
parameters, and `x` varies in `L^{infinity}`. The admissible interval
`[B_-,B_+]` lies a fixed positive distance from the physical reset's two
walls. The controller keeps this interval invariant and gives the uniform
velocity bound `|v_i|<=alpha*(B_+-B_-)`.

### Short-window derivative bound with fixed past

Fix the history through `t0`. Perturb velocity by `w` only on
`[t0,t0+H]`, with `h(t)=integral_{t0}^t w` there and `h=0` before it.
Then `||h||<=H||w||`. The source/kernel bounds above, the bounded global
reference exit density, and (13) restricted to this suffix give

\[
 \|Dj[h]\|_{L^\infty(t_0,t_0+H)}\le C_T\|w\|_\infty.
 \tag{18}
\]

There is no missing history variation in (18): that history is fixed
when proving a suffix contraction. In the complete derivative problem,
its already computed variation becomes known forcing.

The `Dj` contribution in (15) is now integrated over an interval of at
most `H`, and is bounded by `C_T H||w||`. For the direct potential terms,
`|h(t)|<=H||w||`. At a sink, use the stronger estimate

\[
 |h(t)-h(s)|\le\min\{H,t-s\}\|w\|_\infty,
\]

and integrate the bound on `partial_m Q`. In particular,

\[
 \int_0^t\frac{\min(H,t-s)}{\sqrt{t-s}}ds
 \le 2H\sqrt T.
\]

Reset/initial sources are uniformly regular by the gap, and the age
field has bounded derivatives. Consequently

\[
 \boxed{\|Dm[b](Jw)\|_{L^\infty(t_0,t_0+H)}
           \le C_T H\|w\|_\infty.}\tag{19}
\]

The constants can be chosen uniformly on a parameter/input neighborhood
and on all suffixes of `[0,T]`. They depend on the fixed horizon, gaps,
diffusion, compact field bounds, bounded parameter neighborhood and the
Volterra bound (12), and can be large.

### Existence of the complete feedback derivative

Equation (17), (19), and `||Jw||<=H||w||` imply

\[
 \|D_v\Psi\|_{\infty\to\infty}\le C'_T H.
\]

Use the already established global well-posedness of this feedback model
to fix its solution. Choose a common `H` so that `C'_T H<1`. In a small
open velocity neighborhood of that solution on the first window, the
controller is a C1 contraction in `L^{infinity}`; its initial-boundary
parameters are ordinary additional arguments. This neighborhood is chosen
so that its integrated paths preserve the positive corridor gaps. Arbitrary
unbounded velocity candidates are not presumed admissible. On every later
window, fix the previous solution as history and apply the same local
argument. There are only finitely many windows. C1 composition and the
contraction inverse yield a C1 solution map on the entire horizon. The
invariant boundary interval and bounded actual controller velocity give
common neighborhoods and constants during this finite continuation.

Explicitly, on each window the velocity variation solves

\[
 \delta v=(I-D_v\Psi)^{-1}
   \{D_\theta\Psi\,\delta\theta+D_x\Psi\,\delta x
                                  +\text{known history variation}\},
 \tag{20}
\]

with moment variations supplied by (10)--(16). This accounts for initial
boundary, moving reset position, changed birth measure, every later
regeneration, and escape. No derivative of a hard sample-path threshold
is substituted for these terms.

Applied to the existing `4+4` architecture, this includes its 20 input
weights, 8 biases, 16 raw gains, 24 admitted boundary links, and 8
initial-boundary parameters: all **76 hidden parameters**. The remaining
80 readout weights and 10 offsets have their ordinary direct derivatives.
Losses depending smoothly on terminal/time-average boundary features are
therefore C1 in all 166 parameters. Fixed-knot ZOH input amplitudes are
covered as `L^{infinity}` input variations. Moving a jump time is not an
`L^{infinity}`-small input change and is a different sensitivity problem.

This establishes finite-horizon continuum differentiability of the stated
feedback family. It does not identify a uniformly stable long-horizon
optimization algorithm, or prove that a particular time/spatial
discretization differentiates this continuum limit consistently.

## 7. An exact flow adjoint and what the code implements

For a prescribed boundary and a smooth integral loss with flow cotangent
`w`, the reverse Volterra equation is

\[
 \lambda(s)=w(s)+\int_s^T H(t,s)^\top\lambda(t)dt,
 \quad
 DL[h]=DL_{\rm direct}[h]
    +\langle\lambda,Dg[h]+D\mathcal H[h]j\rangle.
 \tag{21}
\]

The reversed-time resolvent has the same finite-horizon bound (12).
For full-law terminal observations, the direct and flow-cotangent pieces
are obtained from (15)--(16). The code implements these exact derivatives
of its quadrature, separately from its forward tangent. For the coupled
feedback, (20) must additionally be transposed/propagated through the
controller; (21) alone is not its whole network gradient.

## 8. Numerical evidence and the remaining numerical theorem

`qualify_moving_boundary.py` records independent checks in
`MOVING_BOUNDARY_RESULTS.json`:

- Affine finite corridors: comparison against a separate Dirichlet
  eigenfunction first-exit kernel and its nonstationary reset renewal.
- Curved corridors: independent conservative finite-volume PDE with an
  explicit age queue, fixed physical reset and upper escape state.
- Uniform offset, slope, curvature and combined variations: complete
  re-solved central differences and independent reverse/forward derivatives.
- Piecewise linear boundaries with velocity jumps: flow refinement and
  an independent PDE comparison.
- Physical translation invariance of the diffusion law.
- Omitted reset-kernel and birth-measure derivatives: retained as failing
  negative controls, demonstrating why fixed-birth first-window formulas
  are insufficient.

The complete table reports quadrature and PDE discretization error. In
particular, finite differences of the independently discretized PDE need
not equal the continuum tangent to machine precision. The current code
has no claim of an accelerator speedup, and no classification labels or
test set are used here.

The new theorem closes the previously isolated *continuum* initial-boundary
and repeated-reset feedback-sensitivity gaps under the model and gap
conditions above. The remaining numerical question is whether the actual
finite-volume hidden adjoints converge to (20) as the spatial/time grids
are refined. A forward convergence theorem, this continuum C1 theorem,
and a few successful gradient checks do not by themselves prove that
derivatives commute with the discretization limit.

## Sources and provenance

1. He, Z. and Xiong, W. (2012), *Rollover Risk and Credit Risk*, Journal of
   Finance 67(2), 391--430. [Author's published PDF](https://www.princeton.edu/~wxiong/papers/rollover.pdf).
   Used to verify the original financial contract; its absorbing default
   valuation is not claimed to solve this regenerative neuronal model.
2. Durbin, J. and Williams, D. (1992), *The first-passage density of the
   Brownian motion process to a curved boundary*, Journal of Applied
   Probability 29(2), 291--304. [Publisher](https://doi.org/10.2307/3214567).
3. Zipkin, P. (2011), *On Durbin's series for the density of first passage
   times*, Journal of Applied Probability 48, 713--722.
   [Published full text](https://www.cambridge.org/core/services/aop-cambridge-core/content/view/0831F608792EDFB8C4CC68ED58C96929/S0021900200008263a.pdf/on-durbins-series-for-the-density-of-first-passage-times.pdf).
   Equations (1)--(2) verify the same-wall Volterra sign and convention.

The single-boundary Volterra method is prior work. The contribution of this
note is the explicit integration of two typed exits, fixed-physical delayed
regeneration, complete-law observations and the endogenous feedback
sensitivity argument for the audited HCSN model. No priority claim beyond
this specific derivation is made without a separate literature review.
