# A separate reflecting-upper-boundary profile

This note specifies a continuous probability-law model with reflection at the
upper boundary, delayed reset at the lower boundary, and analytic local
valuation fields. This analytic derivation preceded model execution. The
subsequent [numerical qualification](../../tools/hcsn/reflected_boundary_20261221/RESULT_REPORT.md)
and [coupled-network pilot](../../tools/hcsn/reflected_network_20261221/RESULT_REPORT.md)
have separate evidence and scope; none of their timings is attributed to this note.
Its upper-boundary behavior differs from the absorbing escape ledger in
[HCSNQ001](../../codex-rs/hepta-neuron/src/hcsn_qvi.rs).
The previous profile, its measurements and its failed editing experiments
retain their original interpretation.

A subsequent [stationary verification proof](../../tools/hcsn/reflected_network_20261221/STATIONARY_VERIFICATION.md)
establishes the Call control value against the full specified admissible class
for each fixed compatible environment. The learned moving-boundary controller
requires its own dynamic control problem.

## 1. Domain and assumptions

Let D = sigma²/2 > 0, r > 0, Q > 0, L > 0 and tau > 0. For a frozen
boundary b, the active coordinate is y = X - b in (0,L). It follows a
diffusion of drift mu and diffusion coefficient D, reflected at L and
stopped at its first hit of zero. After that hit it spends exactly tau in a
refractory state and restarts at g = R_reset - b, with 0 < g < L.
There is no reward during the refractory interval; a reset cost, when used,
is paid at the hit. Brownian increments after a restart have their usual
strong Markov law.

The frozen generator is

\[
\mathcal L f=\mu f'+D f'',\qquad f'(L)=0.
\]

The derivative condition is a **backward** generator condition. The forward
density condition is zero probability flux, mu p(L)-D p_y(L)=0. Setting
p_y(L)=0 would be incorrect when mu is nonzero.

Define the distinct characteristic roots

\[
k_\pm=\frac{-\mu\pm\sqrt{\mu^2+4Dr}}{2D},\qquad k_-<0<k_+,
\]

and

\[
A=\frac{1-e^{k_-L}}{e^{k_+L}-e^{k_-L}},\qquad B=1-A.
\]

Here 0 < A,B < 1. Keeping L fixed while varying b also moves the physical
reflecting wall b+L. This is the intended neural coordinate family. A fixed
physical wall H would require L=H-b and different b derivatives.

## 2. Call field, smooth pasting and reset cost

Set

\[
q(y)=\frac Qr[1-Ae^{k_+y}-Be^{k_-y}],\qquad
C(y)=\frac Qr\left[y-A\frac{e^{k_+y}-1}{k_+}
                       -B\frac{e^{k_-y}-1}{k_-}\right].
\tag{1}
\]

Then C'=q, C(0)=C'(0)=0, and C'(L)=0. Moreover,

\[
(r-\mathcal L)q=Q,\qquad
(r-\mathcal L)C=Qy-D C''(0).
\tag{2}
\]

The first identity follows by substitution of the characteristic roots.
Integrating it from zero to y gives the second identity, including its
constant term. With

\[
I(b)=\frac{Qb+D C''(0)}r,\qquad V_b(y)=I(b)+C(y),
\]

equation (2) becomes

\[
(r-\mathcal L)V_b(y)=Q(b+y),\qquad
V_b(0)=I(b),\quad V_b'(0)=V_b'(L)=0.
\tag{3}
\]

Thus the proposed I formula has the correct sign and factor D. The maximum
principle for (r-L)q=Q, with q(0)=q(L)=0, gives 0<q<Q/r on (0,L).
Consequently C is strictly increasing, C''(0)>0 and C(L)>0. It need not be
globally convex: q'(L)<0, so C is concave near the reflecting endpoint.

Let delta=exp(-r tau). The delayed value-matching identity

\[
I(b)=-K(b)+\delta V_b(g)
\]

determines the cost

\[
K(b)=\delta[I(b)+C(g)]-I(b).
\tag{4}
\]

The value of a refractory state with remaining duration s is
exp(-rs)V_b(g); the cost has already been paid. A centered Call observation
can therefore use C(y)/C(L) in active states and
[exp(-rs)V_b(g)-I(b)]/C(L) in refractory states. These are the analogues of
the existing observation convention, with different analytic fields.

For a prescribed cost K, equation (4) is an additional compatibility
condition on b; b and K cannot both be independently prescribed while
claiming value matching. Within this fixed-L family,

\[
K'(b)=-(1-\delta)Q/r-\delta q(g)<0.
\tag{5}
\]

It has at most one admissible b for a given K. Costs outside the image of the
admissible interval have no compatible boundary in that interval. General
parameter choices need not give K>=0; a negative value would be a subsidy.
The current numerical parameters give positive costs, as recorded below.

Equations (1)-(4) specify stationary continuation and matching identities.
They do not make the learned, time-varying coupled boundary an optimizer of
a time-dependent intervention problem. Any such control claim needs its own
admissible controls and verification argument.

## 3. Discounted hitting field and a Risk field with both endpoint slopes zero

The discounted first-passage transform h(y)=E_y exp(-r T_0) is the unique
solution of

\[
(r-\mathcal L)h=0,\qquad h(0)=1,\quad h'(L)=0.
\]

An explicit expression with bounded exponentials on the domain is

\[
h(y)=
\frac{k_+e^{k_-y}-k_-e^{(k_--k_+)L+k_+y}}
     {k_+-k_-e^{(k_--k_+)L}}.
\tag{6}
\]

It satisfies 0<h<=1 and h'<0 on (0,L). Reflection makes the eventual
undiscounted hitting probability one; h is a discounted transform, not that
probability.

Set psi=2h-h². The product rule gives

\[
(r-\mathcal L)\psi
=r h^2+2D(h')^2>0,\qquad
\psi(0)=1,\quad \psi'(0)=\psi'(L)=0.
\tag{7}
\]

The left derivative vanishes because h(0)=1; the right derivative vanishes
because h'(L)=0. Also 0<psi<=1. For the same delayed intervention
normalization used by the current Risk observation, take

\[
a_R(b)=\frac{1-\delta}{1-\delta\psi(g)},\qquad P_b(y)=a_R(b)\psi(y).
\tag{8}
\]

Its denominator is at least 1-delta>0 and 0<a_R<=1. This field satisfies

\[
P_b(0)=(1-\delta)+\delta P_b(g),\qquad
(r-\mathcal L)P_b=a_R[rh^2+2D(h')^2].
\tag{9}
\]

The refractory field is exp(-rs)P_b(g). Thus (8) represents a specified
discounted running source and a hit cost 1-delta. It does not introduce an
independent vanilla put payoff or assert a shared optimal stopping policy.
Both local channels have the requested stationary boundary slopes, with
the source terms and matching rules explicitly stated.

## 4. Mean first-passage time and exact stationary renewal law

For a frozen b, the mean active lifetime m(y)=E_y T_0 solves

\[
\mu m'+D m''=-1,\qquad m(0)=0,\quad m'(L)=0.
\]

For mu nonzero its solution is

\[
m(y)=-\frac y\mu+\frac D{\mu^2}
 \left[e^{\mu L/D}-e^{\mu(L-y)/D}\right].
\tag{10}
\]

Indeed, m'=[exp(mu(L-y)/D)-1]/mu and
m''=-exp(mu(L-y)/D)/D. Substitution verifies all three conditions.
The continuous limit at mu=0 is

\[
m(y)=\frac{2Ly-y^2}{2D}.
\tag{11}
\]

For every finite mu and 0<y<=L this is finite and strictly positive.
To identify it with the expectation without assuming finite hitting time,
apply Itô's formula to this bounded nonnegative candidate at t wedge T_0.
Its Neumann condition removes the reflection local-time term, giving
E[t wedge T_0]=m(y)-E[m(Y_(t wedge T_0))]<=m(y).
Monotone convergence first proves finite mean and almost-sure hitting;
bounded convergence then proves E T_0=m(y).
Successive release-to-release durations have the iid law T_0(g)+tau.
The renewal strong law therefore gives the long-time event rate

\[
j_*=\frac1{\tau+m(g)}.
\tag{12}
\]

Threshold hits and releases differ in cumulative count by at most one.
For tau>0 their count divided by time is uniformly bounded at large times,
so the same limit holds for expected counts per unit time. A different
initial active or refractory state affects only the first incomplete cycle.

The complete stationary law is also explicit. The remaining-time density
on 0<s<tau is a_*(s)=j_*. For mu nonzero, the active density is

\[
p_*(y)=
\begin{cases}
\dfrac{j_*}{\mu}(e^{\mu y/D}-1),&0<y\le g,\\[4pt]
\dfrac{j_*}{\mu}(e^{\mu g/D}-1)e^{\mu(y-g)/D},&g\le y<L.
\end{cases}
\tag{13}
\]

For mu=0 it is j_* min(y,g)/D. The flux is -j_* below g and zero above g.
The density is continuous at g and its derivative has jump -j_*/D,
as required by a point source of strength j_*. Direct integration gives

\[
\int_0^L p_*(y)\,dy=j_*m(g),\qquad
\int_0^\tau a_*(s)\,ds=j_*\tau.
\]

Equation (12) therefore normalizes the full law to one. Reflection removes
the permanent upper-escape mechanism and leaves a positive stationary
event flux in this fixed-boundary model.

For fixed L, useful boundary derivatives are

\[
\frac{d}{db}h(R_{\rm reset}-b)=-h'(g),\qquad
\frac{d j_*}{db}=\frac{m'(g)}{[\tau+m(g)]^2}>0.
\tag{13a}
\]

They are explicit stationary scalar sensitivities, not derivatives of the
full feedback network.

## 5. Moving boundaries: conserved mass, but no iid rate formula

For a prescribed or well-defined coupled boundary b(t), assume it is adapted,
absolutely continuous, remains in the admissible interval, and has bounded
predictable velocity v(t). Reset must remain strictly inside the interval.
The active reflected equation, up to a lower hit, is

\[
dY=(\mu-v(t))\,dt+\sigma\,dW-dK_L,
\]

where K_L is nondecreasing and increases only at Y=L. In the absolute
coordinate, dX=mu dt+sigma dW-dK_L. Reflection therefore changes the
physical active dynamics; it cannot be implemented merely by renaming the
old escape ledger.

For the following closed marginal PDE, additionally require b(t) to be
deterministic. This includes a fixed input driving a well-defined
deterministic population-law feedback controller with deterministic initial
law. Writing J=(mu-v)p-D p_y and g(t)=R_reset-b(t), the law equations are

\[
\partial_t p=-\partial_yJ+j_{\rm rel}(t)\delta_{g(t)},\qquad
p(0,t)=0,\quad J(L,t)=0,
\]

\[
\partial_t a-\partial_s a=0,\quad
a(\tau,t)=j_{\rm hit}(t)=-J(0,t),\quad j_{\rm rel}(t)=a(0,t).
\tag{14}
\]

Integration gives active mass derivative -j_hit+j_rel and refractory mass
derivative j_hit-j_rel. Their sum is exactly zero, including when b moves.
This identity uses the relative flux; no additional upper loss is present.
The stationary fields (1) and (6) may still be evaluated as frozen-boundary
features, but do not solve the full nonstationary valuation equation.

For an arbitrary adapted boundary correlated with the same particle's
Brownian motion, this PDE is not closed in the unconditional marginal p.
Where the relevant densities exist, its drift would instead involve

\[
J(y,t)=\{\mu-E[v_t\mid Y_t=y,\ {\rm active}]\}\,p(y,t)-D p_y(y,t).
\]

Its reset source is the expected joint release measure
E[delta_(R_reset-b_t)(dy) dN_rel(t)], not generally a scalar marginal release
rate times a deterministic point mass. A joint or appropriately conditional
law is needed to close that stochastic-boundary problem. Total mass still
equals one because every path is either active or refractory and reflection
creates no escape; the closed PDE (14) is only asserted in the deterministic
boundary setting just specified.

There is nevertheless a useful pathwise recurrence conclusion for the
general adapted case, without a closed marginal PDE or iid cycles. Suppose
mu-v(t)<=a_bar. During a surviving active episode started at a stopping
time S,

\[
Y_{S+t}\le L+a_{\rm bar}t+\sigma(W_{S+t}-W_S).
\]

For any fixed t_0>0, let

\[
p_0=\Phi\!\left(-\frac{L+a_{\rm bar}t_0}{\sigma\sqrt{t_0}}\right)>0.
\]

The Brownian increment on the right is conditionally Gaussian. If it is
small enough to make the right side nonpositive, survival is impossible.
Repeating the argument conditionally at S+n t_0 yields

\[
\Pr(T_0>n t_0\mid\mathcal F_S)\le(1-p_0)^n,\qquad
E(T_0\mid\mathcal F_S)\le t_0/p_0.
\tag{15}
\]

Thus every active episode returns to the lower boundary almost surely,
uniformly over such adapted boundary motions. The strictly positive delay
prevents infinitely many resets in finite time. For the present controller
a_bar=mu+RELAXATION*SPAN=.1 is valid. This conservative recurrence statement
does not prove a stationary coupled law, contraction, or bounded gradients
over infinite horizons. Nor does it replace (12) with a time-varying iid
formula.

## 6. Current-parameter substitution

The following values are direct evaluation of the displayed scalar formulas
at 70 decimal working digits, rounded here. No grid, trajectory, training or
benchmark was executed for this note.

Use mu=-.5, sigma=.25, D=.03125, r=.5, Q=1, L=2, tau=.1 and R_reset=.2.
Then

\[
k_+=16.94427190999916,\quad k_-=-.944271909999159,
\]

\[
A=1.626113057727239\,10^{-15},\quad
C''(0)=1.888543819998259,\quad C(L)=2.102231122425237,
\]

and h(L)=.159723168618599.

| b | g | I(b) | K(b) | m(g) | j_* |
| ---: | ---: | ---: | ---: | ---: | ---: |
| -.45 | .65 | -.781966011250109 | .350580991389663 | 1.299999999947984 | .714285714312253 |
| -.25 | .45 | -.381966011250109 | .177274888731366 | .899999999997881 | 1.000000000002119 |
| -.05 | .25 | .018033988749891 | .051090524996936 | .499999999999915 | 1.666666666666902 |

Since K decreases with b and m increases with g, these endpoint values bound
their entire current boundary interval. K is positive throughout that
interval. The negative-drift mean is close to -g/mu because the exponential
reflection correction is tiny at these reset gaps. This says nothing by
itself about the accuracy or optimization quality of a network using the
new normalized fields; even C(L) differs from the old normalization.

## 7. A concrete discretization and qualification boundary

A future finite-volume profile can retain the existing interior drift
rates, lower killing, FIFO delay and B3 reset, but put exactly zero flux on
the upper face. At the top active cell this removes the outgoing upper kill
and assigns that probability to staying active. The other column entries
are unchanged. Under the original positivity/CFL bounds, every column of
the active-plus-age transition then sums to one, without an escape state.
This is a different transition, requiring its own tangent and adjoint.

There is also an exact finite-grid stationary check. Let G_h be the active
subgenerator with lower killing and upper reflection, and w_h the
normalized reset deposit. Strictly positive neighbor rates and reachable
lower killing make -G_h invertible. The discrete mean lifetime vector m_h
solves

\[
-G_h^T m_h=\mathbf1.
\]

Its stationary event rate is

\[
j_h=\frac1{A_{\rm age}dt+w_h^T m_h}.
\tag{16}
\]

Stationary active mass is j_h(-G_h)^{-1}w_h and each age slot has mass
j_h dt. These formulas verify both the reset timing and normalization.
For end-of-step discounted hit observations, the corresponding resolvent
uses r_h=(exp(r dt)-1)/dt, not r:
(r_h I-G_h^T)h_h=k_h, where k_h is the lower-killing rate vector.
With a fixed grid generator, the reset-boundary derivative is
-[(d w_h/db)^T m_h]/[A_age dt+w_h^T m_h]^2 for j_h, and
(d w_h/db)^T h_h for the discounted reset-hit transform.

The consistent refinement schedule in
[the continuum note](../../tools/hcsn/qvi_sensitivity_20261221/CONTINUUM_AND_TRAINABILITY.md)
can be reused as a schedule: M=40*2^n, h=.05/2^n,
dt=.0125/4^n and A_age=8*4^n, with the lower kill 25*4^n.
It does not transfer the old absorbing-boundary convergence theorem to
this new boundary condition. The first independent checks should compare
the reflected h, m, stationary density and reset-boundary derivatives
against (6), (10)-(13), at the stated three b values and successively
refined grids; (16) is an exact grid oracle before taking a limit.

Numerical implementation must also qualify near y=0 evaluation:
C(y)=C''(0)y²/2+O(y³). The two large first-order terms in (1) cancel there.
For large k_+L, A exp(k_+y) should be evaluated using nonpositive scaled
exponents, for example

\[
A e^{k_+y}
=\frac{(1-e^{k_-L})e^{k_+(y-L)}}{1-e^{(k_--k_+)L}}.
\]

The mu=0 mean-time limit must use (11), with a series near zero, to avoid
cancelling divergent terms in (10). None of these numerical qualifications
is asserted complete by this analytic note.
