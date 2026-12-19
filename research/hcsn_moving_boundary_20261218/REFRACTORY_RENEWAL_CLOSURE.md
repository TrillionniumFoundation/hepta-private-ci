# Regenerative closure for a deterministic moving boundary

This note specifies the extra dynamics needed to turn the first-hit operator
into a repeated-event neuron. It does not change the current first-passage
implementation or claim a new production runtime. The repository already has
constant-coefficient deterministic-delay renewal research; the extension here
states the calendar-time moving-boundary law and its sensitivity conditions.

## 1. A precise reset convention

Let the active margin satisfy

\[
dX_t=a(t)dt+\sigma dW_t,\qquad a(t)=\mu-\dot b(t),\quad X_t>0,
\]

for a deterministic continuous polygon boundary. On first contact with zero,
the neuron enters a refractory state of fixed duration \(r>0\). At release it
is placed at margin \(x_r>0\) relative to the **current** boundary. Equivalently,
the absolute state is set to \(b(t)+x_r\) at release. Brownian increments after
each release are fresh increments of the same process by the strong Markov
property. No active diffusion evolves during the refractory interval.

Other conventions, such as resetting an absolute state once at contact and
allowing the boundary to move during refractory time, give a different model.
They cannot silently reuse the equations below.

The positive refractory period gives a pathwise bound

\[
N_T\le 1+\lfloor T/r\rfloor.
\]

The last term can have zero probability when its available active time is
zero. Thus this model has no finite-time event accumulation. This is a model
property; a numerical event scheduler still needs to respect the convention.

## 2. Mass-conserving active and refractory populations

Let \(\rho(x,t)\) be the unnormalized active density, \(J(t)\) the event flux,
and \(R(t)\) the refractory probability. Assume \(x_0>0,N_0=0\),
\(\rho(x,0)=\delta(x-x_0)\), \(R(0)=0\), and zero probability flux at
infinity. With these initial conditions,

\[
\partial_t\rho=-\partial_x(a(t)\rho)
+\tfrac12\sigma^2\partial_{xx}\rho
+\mathbf1_{t\ge r}J(t-r)\delta(x-x_r),\qquad \rho(0,t)=0,
\]

\[
J(t)=\tfrac12\sigma^2\partial_x\rho(0+,t),\qquad
R(t)=\int_{\max(0,t-r)}^tJ(s)ds.
\]

Integrating the PDE gives

\[
\frac d{dt}\int_0^\infty\rho(x,t)dx=-J(t)+\mathbf1_{t\ge r}J(t-r),
\quad R'(t)=J(t)-\mathbf1_{t\ge r}J(t-r).
\]

Consequently \(\int\rho+R=1\). The total event count is not a probability:
\(\mathbb E[N_T]=\int_0^T J(t)dt\) can exceed one. This distinction matters
when connecting a first-hit probability layer to a recurrent network.

## 3. Calendar-time renewal equation

Let \(f(t;s,x)\) be the first-hit density at calendar time \(t>s\), starting
from margin \(x\) at calendar time \(s\). It uses the remaining deterministic
boundary from \(s\), including any split of a polygon interval at that time.
Write \(j_0(t)=f(t;0,x_0)\). Decomposing according to the preceding event,

\[
J(t)=j_0(t)+\int_0^{t-r}J(s)f(t;s+r,x_r)ds.
\]

The integral is zero for \(t<r\). With \((KJ)(t)\) equal to this integral,

\[
J=\sum_{n=0}^{\lfloor T/r\rfloor}K^n j_0\quad\text{on }[0,T].
\]

Each application consumes at least \(r\) units of calendar time, so higher
generations vanish on the finite horizon. Nonnegative kernels imply a
nonnegative solution, and induction on intervals of length \(r\) gives
uniqueness. This is a finite causal closure, without an assumed contractive
fixed-point iteration. It is generally **not** a time-translation-invariant
convolution: a moving boundary makes the release time relevant.

## 4. Sensitivities and ordinary backpropagation

For parameters in a compact region with \(\sigma,x_0,x_r,r>0\), the polygon
first-hit law is smooth away from degeneracies of the declared parameter
profile. For parameters other than \(r\), differentiating the renewal law
gives

\[
J_\theta=(j_0)_\theta+K_\theta J+KJ_\theta.
\]

The same causal generation expansion solves the sensitivity. This accounts
for the effect of parameters on both the initial event and later events; it
is not obtained by differentiating only the first-hit CDF.

If \(r\) is trained, both the upper integration limit and the release-time
argument must be differentiated. At its upper endpoint the new active
duration is zero. For strictly positive reset margin, the first-hit density
vanishes faster than every power there, so the endpoint contribution has
the corresponding zero limit. Derivatives with respect to release time also
depend on the calendar boundary profile. At a polygon knot, use one-sided
profile derivatives or explicitly qualify continuity across knot relocation.
No assertion of a globally smooth changing-event-order implementation is
made here.

A time-discretized positive Volterra solver can be differentiated through
its complete causal solve. Its gradients are gradients of that discretized
solver until time, space, mass and derivative convergence are checked.
Neither the finite-generation identity nor positivity alone supplies those
numerical error bounds.

## 5. Independent constant-drift reference

When \(a(t)=a\) is constant, the first-hit Laplace transform is

\[
\mathbb E[e^{-q\tau_x};\tau_x<\infty]
=\exp\left[-\frac{a+\sqrt{a^2+2q\sigma^2}}{\sigma^2}x\right].
\]

It multiplies under addition of starting distances. Hence the \(n\)-th event
time has the defective distribution

\[
T_n\overset d=(n-1)r+\tau_{x_0+(n-1)x_r}.
\]

This includes the possibility of never hitting for positive drift. With
\(F(x,h;a,\sigma)=0\) for \(h\le0,x>0\),

\[
\mathbb E[N_T]=\sum_{n=1}^{1+\lfloor T/r\rfloor}
F(x_0+(n-1)x_r,T-(n-1)r;a,\sigma),
\]

\[
\mathbb E[N_T^2]=\sum_{n=1}^{1+\lfloor T/r\rfloor}(2n-1)
F(x_0+(n-1)x_r,T-(n-1)r;a,\sigma).
\]

These are independent references for a future moving-boundary renewal
implementation, not measured results in the present first-hit experiment.

## 6. Network scope

For a neuron whose boundary is a deterministic forecast conditional on
information fixed at the forecast origin, this renewal law is consistent.
For a network with state-dependent stochastic boundaries, conditioning on
their realized future paths generally changes the Brownian law. Exact
closure then needs a joint Markov model, a justified conditional filtering
model, or an explicitly qualified mean-field approximation. Substituting a
random endogenous boundary into this deterministic formula does not solve
that network problem.
