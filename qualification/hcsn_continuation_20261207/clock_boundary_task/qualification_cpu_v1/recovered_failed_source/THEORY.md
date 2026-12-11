# Exact law on a controlled clock orbit, with an explicit boundary coordinate

This note develops a restricted exact closure beyond the generic moment-closure
obstruction. It does not solve an arbitrary moving-boundary optimal-stopping
problem. The coordinate equivalence below is part of the result, not a caveat to
remove after a favorable task result.

## 1. Reference process and observables

For cell i, fix a one-dimensional reference reset process in operational time a.
While active its positive margin obeys

\[
dZ_i=\mu_i\,da+\sigma_i\,dW_i(a),\qquad Z_i>0.
\]

At first passage to zero it emits an event, spends deterministic operational
duration d_i>0 in a refractory phase, and returns to g_i>0. Its initial state is
an active point x_i>0. The reference Markov state includes the active margin or
the refractory age, not merely an event rate. Denote its semigroup by P_i(a) and
its full active/age law by nu_i^0(a)=P_i(a)delta_(active,x_i).

The existing finite-renewal identities give, at nonnegative a,

\[
M_i(a)=\sum_{k\ge0}F_i(a-kd_i;x_i+kg_i),\quad
j_i^0(a)=\sum_{k\ge0}f_i(a-kd_i;x_i+kg_i),
\]

\[
R_i(a)=M_i(a)-M_i(a-d_i),\qquad P_i^{active}(a)=1-R_i(a).
\]

F and f are the Brownian first-passage CDF and density, extended by zero at
nonpositive time. On a compact horizon the sums are finite. Positive x_i,g_i,d_i
and sigma_i make these observables smooth, including a=kd_i: every newly
appearing term is flat at its zero-time endpoint. Count M is an additive event
functional. If count is used as a state observable in a Markov formulation,
augment the reference state with the counter; it is not an extra population
moment silently inferred from active/age mass.

For the proposed model the controller uses R_i, a bounded active/age-law
observable. It does not use count or an instantaneous physical rate to close an
algebraic feedback loop.

## 2. Exact two-coordinate representation of a restricted law family

Let the input u(t) be a given bounded measurable path, independent of the
reference Brownian noises. For each cell retain deterministic coordinates
A_i(t),s_i(t), initially zero, and solve

\[
\dot A_i=c_i(u,z(A,s)),\qquad
\dot s_i=\gamma[\tanh q_i(u,z(A,s))-s_i],
\]

\[
c_i=c_{min}+(c_{max}-c_{min})\operatorname{sigmoid}p_i,
\qquad z=(2R_1(A_1)-1,\ldots,2R_N(A_N)-1,s_1,\ldots,s_N).
\]

p and q are affine maps of the input and z. Assume 0<c_min<c_max<infinity,
gamma>0, finite weights, and s_i(0) in [-1,1]. On each finite horizon the
reference observables and their derivatives are bounded on [0,c_max T]. The
right-hand side is measurable in time, locally Lipschitz in (A,s), and bounded
on the invariant region

\[
c_{min}t\le A_i(t)\le c_{max}t,\qquad |s_i(t)|\le1.
\]

Caratheodory existence and uniqueness therefore extend to the full finite
horizon. There is no finite-time clock explosion. Piecewise constant supplied
inputs satisfy the same conditions.

**Exact orbit closure.** Conditional on the input, define

\[
\nu_i(t)=P_i(A_i(t))\delta_{(active,x_i)}.
\]

For any test function in the reference generator domain,

\[
\frac d{dt}\langle f,\nu_i(t)\rangle
=c_i(t)\langle L_i f,\nu_i(t)\rangle.
\]

This follows by the semigroup derivative and the chain rule. Thus nu_i is the
complete solution of the controlled population equation
\(\partial_t\nu_i=c_iL_i^*\nu_i\), including operational-age transport and
reinjection. The pair (A_i,s_i) is sufficient because the law is constrained to
a known one-parameter semigroup orbit and one controller coordinate. This is
not closure of arbitrary incoming distributions by two moments. An arbitrary
changed drift, diffusion ratio, new population mixture or refractory-age law
does not generally stay on the orbit.

Physical expected count is M_i(A_i(t)); physical event rate is
\(c_i(t)j_i^0(A_i(t))\). A refractory episode beginning at t_k ends when
\(A_i(t)-A_i(t_k)=d_i\); its physical duration lies between d_i/c_max and
d_i/c_min. It is not a fixed physical delay when c varies.

### Which joint law is represented?

With independent reference noises and independent point starts, and controls
depending on deterministic law observables rather than realized spikes,
conditional on the supplied input the finite collection's joint law is the
product of the marginal laws. The coupling occurs through deterministic
distribution feedback. A finite population interpretation is possible under
this distribution-feedback rule; an infinite-population limit is not required
just to define that rule.

If actual sample spikes, realized margins, shared endogenous noise, or an
individual stopping action drive the controllers, clocks become random and
can reveal their driving-noise histories. In general
\(\mathcal L(Z_{A(t)})\ne P(A(t))\nu_0\) after conditioning on that random
clock as if it were exogenous. The deterministic two-coordinate marginal
closure and conditional product law then fail. Correlated initial laws also
need their joint reference law. The proposed implementation is a deterministic
law-based neural network, not an exact interacting finite spiking-particle
simulator.

## 3. Moving physical boundary by coordinate pullback

Choose B_0i>0 and beta>0. Define

\[
b_i(t)=\log B_{0i}+\beta s_i(t),\quad B_i(t)=e^{b_i(t)},\quad
Y_i(t)=b_i(t)+Z_i(A_i(t))
\]

in the active phase. The physical log-state satisfies

\[
dY_i=[\beta\dot s_i+c_i\mu_i]dt+\sigma_i\sqrt{c_i}\,dW_i(t).
\]

The physical reset is Y_i=b_i(t_release)+g_i. Hitting Y_i=b_i is exactly hitting
the reference margin zero. In positive reserve coordinates V_i=e^{Y_i},

\[
\frac{dV_i}{V_i}=
[\beta\dot s_i+c_i(\mu_i+\sigma_i^2/2)]dt
+\sigma_i\sqrt{c_i}\,dW_i(t).
\]

This constructs a moving-wall process that retains the original template law.
It does so by prescribing a compensating physical drift. The finite-state
coordinates do not arise from solving a new unrestricted moving-barrier
first-passage problem.

### Gauge equivalence, stated as a proposition

Keep the clock/controller ODE and relative observables fixed, and replace beta
by any other constant, including zero. The coordinates (A,s), relative-margin
law, counts, refractory probabilities, controller signals and task predictions
are identical. Only the absolute physical coordinate and its compensating
drift change. At beta=0 this is a fixed-wall process with the same auxiliary
controller s.

**Proof.** Neither ODE depends on beta; their initial conditions agree, so
uniqueness gives identical (A,s). The reference law is P(A)nu_0, independent of
beta. Every task observable is a declared function of (A,s). The absolute
coordinate change is a pushforward, which leaves these relative observables
unchanged. In particular transmitting normalized log boundary
\(\log(B/B_0)/\beta=s\) is mathematically transmitting the controller state.

A nonzero moving B, or a win against another RNN, therefore cannot establish
that movement of the physical wall itself added representation power. The
scientific content of this family is its exact law representation, renewal
nonlinearity, controllable clocks and task behavior. An absolute-state
measurement or cost that is not pulled back could distinguish the physical
models, but would define a different learning problem.

### Why uncompensated independent boundary control breaks the template

Suppose instead that the physical process is fixed as
\(dY_i=c_i\mu_i^{phys}dt+\sigma_i\sqrt{c_i}dW_i\), and b_i=log B_0i+beta s_i
has an independent controller. The relative drift is
\(c_i\mu_i^{phys}-\beta\dot s_i\). For it to equal a fixed template drift
\(c_i\mu_i^*\), necessarily

\[
\beta\dot s_i=c_i(\mu_i^{phys}-\mu_i^*),\qquad
s_i(t)=s_i(0)+(\mu_i^{phys}-\mu_i^*)A_i(t)/\beta.
\]

Thus a truly independent boundary coordinate is lost. Arbitrary independent
clock and wall controllers cannot both preserve this constant-coefficient
template with unchanged physical dynamics. To make independent wall motion
change first passage, use the existing full-law moving-boundary solver or
derive a larger solvable generator family; do not silently reuse P(A).

## 4. What remains optimal in a pulled-back stopping problem

The reference affine-reward reset QVI is

\[
\max\{\mu U'+D U''-rU+\kappa y-c_0,
       -K+e^{-rd}U(g)-U(y)\}=0,
\quad D=\sigma^2/2,
\]

with reference boundary zero. A convenient admissible parameterization is

\[
\theta=(\mu+\sqrt{\mu^2+4Dr})/(2D),\quad
c_0=\kappa D\theta/r,
\]

\[
U(y)=\frac\kappa r\left[y-\frac{1-e^{-\theta y}}\theta\right],\quad
K=e^{-rd}U(g)>0\quad(y>0).
\]

U(0)=U'(0)=0; the intervention condition and the reference QVI verification
follow from the existing reset derivation. This calibrates a reference boundary
at zero; it does not assert that a trainable controller re-solves that QVI.

For fixed external paths c(t),b(t), set physical discount rho(t)=c(t)r,
physical running reward c(t)[kappa(Y-b(t))-c_0], physical reset at b(t)+g, and
refractory delay measured in operational time. Then

\[
U^{phys}(t,Y)=U(Y-b(t))
\]

solves the pulled-back HJB/QVI. The -b_dot U' time derivative cancels the
+b_dot U' drift term; the remaining differential equation is c(t) times the
reference equation. Discount accumulated during refractory time is rd.
The reference value matching and smooth fit transport to Y=b(t).

For the infinite-horizon interpretation require A(t) tending to infinity and
the discounted integrability condition; c_min>0 suffices for the clock part.
If an individual's alternative stopping decisions can change its clock,
boundary controller or population field, this fixed-path verification does not
prove optimality in that new coupled game/control problem. At most it supplies
the conditional, prescribed-environment value. The task optimizer trains the
controller using task loss, which is a separate objective. This is a solvable
control family by construction, not a solution of general endogenous moving
optimal stopping or of the original He–Xiong economic model under arbitrary
parameter trajectories.

## 5. Memory and identifiability limits

For mu_i<0 the reference inter-event interval has finite mean
\(d_i+g_i/|\mu_i|\). Its continuous nonlattice renewal law gives

\[
j_i^0(a)\longrightarrow\frac1{d_i+g_i/|\mu_i|},\qquad
R_i(a)\longrightarrow\frac{d_i}{d_i+g_i/|\mu_i|}.
\]

Consequently a reference-risk/refractory feature eventually becomes insensitive
to additional clock displacement. An exact representation of a law does not
imply a well-conditioned representation of task history. A positive-drift
template can instead stop firing with positive probability; zero drift has an
infinite mean hitting time. Those are different regimes, not cures supplied by
the same stationarity formula.

Count grows approximately linearly in the negative-drift regime. It can preserve
an accumulated clock signal, but it must be declared as an additive event
observable, normalized without leaking future labels, and separated from rate.
The first pilot uses refractory probability to expose, rather than conceal,
its saturation risk. A matched linear-clock ablation retains A while replacing
the renewal observation. This determines whether a task gain actually requires
the renewal feature.

Without recurrent state-dependent speed, A(T) is just an integral of an input
function; rearranging input blocks with the same integral does not change it.
Recurrent clock and boundary/controller feedback can make input-driven vector
fields noncommuting and thus retain order, but this must be shown on tasks.
The auxiliary s-controller could carry most or all useful memory. Training-only
channel ablations and derivatives are therefore required in addition to a
standard RNN comparison. Gauge motion of B is not evidence of new memory.

## 6. Numerical and physiological scope

The exact law statement is conditional on the supplied clock paths. The proposed
controller uses an explicit sampled update, so changing its internal step
changes a numerical approximation to the coupled controller ODE. The reference
law decoder itself has no physical time-stepping mesh. A held constant speed
and held leak target compose exactly over subdivided intervals, up to floating
error; a feedback controller recomputed more frequently need not.

Logical dynamic state is two scalars per cell. Reverse-mode training also stores
autograd intermediates for the finite-renewal evaluation at every control step;
actual training memory and cost need measurement. No neural-hardware sparsity
or energy advantage follows from deterministic dense probability features.

The static 64-term device primitive admits operational time at most 3.2 and
positive parameter floors. The pilot admits physical horizons at most 1.25
with c_max=2.5, giving A<=3.125. Larger horizons must be rejected, or require a
new predeclared term cap and numerical qualification. No long-horizon success
will be inferred from a finite kernel silently truncated beyond its admission.

Physical refractory duration varies with clock speed, reset follows the moving
wall, noise is diffusion-like, and feedback uses law observables. These are
substantive modeling restrictions. The construction is a computational neural
operator family, not a detailed physiological neuron model.
