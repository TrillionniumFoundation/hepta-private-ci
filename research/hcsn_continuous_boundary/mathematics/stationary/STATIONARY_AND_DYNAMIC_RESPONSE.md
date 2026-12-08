# Exact regenerative branches and their full-law dynamic response

This is a new derivation for the HCSN reset model. It borrows the free-boundary
method from structural credit models; it is not a theorem in He–Xiong (2012).
The stationary results concern the natural half-line process. The finite
absorbing corridor used in the training prototype has a different infinite-
time limit, addressed explicitly in Section 6.

## 1. Model and exact occupation measure

Let the active state obey `dX=-v dt+sigma dW`, with `v>0`,
`D=sigma^2/2>0`. At its first hit of the fixed boundary `b<a`, it enters a
deterministic refractory interval of duration `tau>0`, then resets at the
fixed physical point `a`. Put `g=a-b` and use relative position `y=X-b`.
One cycle has mean length `tau+g/v`, hence event rate

\[
 j_b=\frac{1}{\tau+g/v}.
\]

The expected active occupation density of one reset-to-hit excursion is

\[
 G_g(y)=\begin{cases}
 (1-e^{-vy/D})/v,&0\le y\le g,\\
 (1-e^{-vg/D})e^{-v(y-g)/D}/v,&y>g.
 \end{cases}
\]

It solves the forward Green equation with a unit source at `g`, absorbing
boundary at zero, and natural decay at infinity. Integrating it directly gives

\[
 A_0=\int G_g=\frac gv,\quad
 A_y=\int yG_g=\frac{g^2}{2v}+\frac{Dg}{v^2},\quad
 A_\lambda=\int e^{-\lambda y}G_g(y)dy
 =\frac{1-e^{-\lambda g}}{D\lambda^2+v\lambda}.
 \tag{1}
\]

The stationary active density is `j_b G_g`. The density at every remaining
refractory age `xi in (0,tau)` is `j_b`. Their total mass is exactly one.
This is an explicit stationary measure of the whole renewal process, not a
claim that two observations close its transient dynamics.

## 2. Exact stationary Call and Risk observations

Let `r,q>0` be the local QVI discount and reward scales, and define

\[
 \kappa=\frac{2r}{\sqrt{v^2+4Dr}+v},\quad
 \delta=e^{-r\tau},\quad H=e^{-\kappa g},\quad
 I=\frac qr\left(b+\frac{D\kappa}{r}\right).
\]

The active restoring advantage and normalized regenerative field are

\[
 C(y)=\frac{q}{r\kappa}(\kappa y+e^{-\kappa y}-1),\qquad
 R(y,b)=A(b)(2e^{-\kappa y}-e^{-2\kappa y}),
\]

where `A=(1-delta)/(1-delta(2H-H^2))`. The factor `1-delta` matches the
normalized Risk channel actually used in the prototype. This field includes
a running source; it is not a probability or a vanilla financial put.
At remaining refractory age `xi`, the two fields are

\[
 C_{age}(\xi,b)=e^{-r\xi}(I+C(g))-I,\qquad
 R_{age}(\xi,b)=e^{-r\xi}A(2H-H^2).
\]

Normalize Call by the positive fixed scale `S=C(L_ref)`, with `L_ref=2` in
the prototype. The stationary normalized means are therefore exactly

\[
 m_C(b)=\frac{j_b}{S}\left[
 \frac q{r\kappa}(\kappa A_y+A_\kappa-A_0)
 +(I+C(g))\frac{1-\delta}{r}-I\tau\right],
 \tag{2}
\]

\[
 m_R(b)=j_b A\left[2A_\kappa-A_{2\kappa}
 +(2H-H^2)\frac{1-\delta}{r}\right].\tag{3}
\]

The denominator is uniformly positive on a compact positive-gap set, so
these expressions are smooth. Fourteen independent adaptive quadratures
over the Green density and refractory ages agree within `7.22e-16`.
Complex-step derivatives agree with independent central differences within
`3.95e-10`; complete raw records and source hashes are retained.

## 3. Actual static folds of the full-law feedback

For the one-cell feedback law

\[
 \dot b=\alpha\{B_-+S_b\operatorname{sigmoid}
 [d-g_C m_C+g_Rm_R+\ell(2u-1)]-b\},
 \quad u=(b-B_-)/S_b,\ S_b=B_+-B_-,
\]

the exact stationary equation is

\[
 d=d_*(b)=\log\frac{u}{1-u}+g_Cm_C(b)-g_Rm_R(b)-\ell(2u-1).
 \tag{4}
\]

Use the canonical physical constants `v=.5, sigma=.25, r=.5, q=1,
a=.2, tau=.1, B_-=-.45, B_+=-.05`, and the illustrative feedback
`g_C=.7, g_R=14.5, ell=0`. At `d=-4.185`, outward 50-digit interval
arithmetic proves at least three distinct equilibria in disjoint intervals.
Their approximate boundaries and event rates are

| Boundary | Events per model-time unit |
| --- | --- |
| -0.3486002744 | 0.8352819426 |
| -0.1751407137 | 1.1760811982 |
| -0.0762199425 | 1.5327082585 |

The same outward interval arithmetic, propagated through explicit first and
second derivatives, proves one nondegenerate stationary fold in each of
`[-.271000,-.270998]` and `[-.107469,-.107466]`. The respective second
derivative intervals lie inside `[-51.514,-51.501]` and `[206.051,206.175]`.
The bias parameter is transverse because the stationary residual is
`d_*(b)-d`, whose derivative with respect to `d` is `-1`.

These statements establish genuine branches of the full-law model; they
neither assert that these are its only folds nor infer delayed dynamical
stability from a static plot.

## 4. Exact full-renewal susceptibility

Perturb the stationary boundary by `z exp(st)`. Let `eta(y) exp(st)` be the
active density perturbation and `J exp(st)` the event-rate perturbation.
In moving coordinates the drift is `-v-b_dot`, and the reset gap is `a-b`.
Thus, with `L* = D partial_yy + v partial_y`,

\[
 (s-\mathcal L^*)\eta
 =s z\rho_b' + e^{-s\tau}J\delta_g+j_b z\delta'_g,
 \quad \eta(0)=0,\quad J=D\eta'(0).\tag{5}
\]

The derivative of the reset source has the **positive** distributional
`delta'_g` sign. Dropping that term or the delayed birth term changes the
answer. Let

\[
 \kappa_s=\frac{2s}{\sqrt{v^2+4Ds}+v},\quad H_s(y)=e^{-\kappa_s y}.
\]

`H_s` is the first-hit Laplace transform. Apply the lower-flux functional
of the resolvent to (5). Since
`integral H_s rho_b'=j_b kappa_s(1-H_s(g))/s` and
`<H_s,delta'_g>=kappa_s H_s(g)`, the two forcing terms sum to
`j_b kappa_s z`. This gives

\[
 \boxed{\frac Jz=\frac{j_b\kappa_s}
 {1-e^{-s\tau-\kappa_s g}}.}\tag{6}
\]

For real `s>0` the denominator is strictly positive. Its removable limit at
zero is `j_b^2/v`, exactly the derivative of the stationary rate. The
normalization is the mass-zero tangent of a probability law; its zero limit
must not be confused with an unconstrained mass conservation eigenmode.

For any active observation `f`, let `u_s^f` solve
`(s-L)u=f`, `u(0)=0`. Integrating (5) against this backward value gives

\[
 \frac1z\int f\eta
 =-s j_b\int (u_s^f)'G_g
 +e^{-s\tau}\frac Jz u_s^f(g)-j_b(u_s^f)'(g).\tag{7}
\]

Only four elementary backward values are needed for the Call/Risk fields:

\[
 u_s^1=\frac{1-H_s}s,\quad
 u_s^y=\frac ys-\frac{v(1-H_s)}{s^2},\quad
 u_s^{e^{-\lambda y}}=
 \frac{e^{-\lambda y}-H_s(y)}{s-D\lambda^2-v\lambda},
 \quad \lambda=\kappa,2\kappa.
\]

The apparent pole in the last expression is removable by its derivative
limit. To obtain the full mean response `M_f(s)`, add to (7) the direct
field derivative `j_b integral partial_b f G_g`, the direct refractory
derivative `j_b integral partial_b f_age dxi`, and the delayed age-flow term

\[
 \frac Jz\int_0^\tau f_{age}(\xi,b)e^{-s(\tau-\xi)}d\xi.
\]

All these terms are elementary exponentials or the integrals in (1).
`susceptibility.py` implements the complete expression. Its zero-frequency
Call/Risk responses match the derivatives of (2)--(3) within `1.12e-15`.
An independent finite-volume resolvent, B3 reset derivative, and exact
Laplace delay converge to all three responses across real and complex
frequencies. The largest error occurs in high-frequency event flux at `20i`;
it falls `9.549, 2.595, .6556, .1642, .04108, .01027` under successive
halving of `h=.05`. The initial coarse accuracy check failed; the extra
refinements and that failure are recorded rather than suppressed.

## 5. A rigorous dynamic conclusion: the middle branch is linearly unstable

The full-law boundary characteristic equation, after eliminating active
and refractory density perturbations, is

\[
 F(s)=s+\alpha-\alpha S_bu(1-u)
 [-g_CM_C(s)+g_RM_R(s)+2\ell/S_b]=0.\tag{8}
\]

At zero,

\[
 F(0)=\alpha S_bu(1-u)d_*'(b).
\]

Outward intervals isolate the middle equilibrium in
`[-.175141,-.175140]`, and bound its `d_*'` inside
`[-3.496477,-3.495253]`. Therefore `F(0)<0` rigorously. For positive real
`s`, (6)--(7) have no renewal pole, and the displayed elementary formulas
give `M_C(s), M_R(s)=O(1)` as `s` tends to infinity: the active term
`-s j_b integral (u_s^f)'G_g` tends to `-j_b integral f'G_g`,
the delayed flow is `O(sqrt(s))` times an age integral of order `1/s`,
and direct field derivatives are finite. Hence
`F(s)=s+O(1)>0` eventually. Continuity proves a positive real characteristic
root. Equation (5) constructs its integrable active eigenfunction; the age
component is `J exp(-s(tau-xi))`, and mass conservation forces their combined
mass to zero. It is thus a genuine unstable mode on the probability-law
tangent, rather than a spurious free-mass direction.

This proves linear instability. A nonlinear Lyapunov-instability claim would
additionally require an appropriate differentiable-semiflow instability
theorem in the chosen law space; it is not being inferred silently.
The numerically located root is `s=0.4492761786` for `alpha=1.5`; the
characteristic residual is below `2e-16`. This numerical value accompanies
the independent existence argument. Stability of the two exterior branches
requires excluding all right-half-plane modes and is not asserted here.

## 6. Finite-horizon control of the upper truncation

The continuous corridor model has permanent escape at `b(t)+L`. Repeated cycles
give nonzero eventual escape probability, so its stationary law cannot be
silently identified with the regenerative half-line law. For any adapted
boundary in `[B_-,B_+]`, point initialization at `a`, and point reset at `a`, a cycle's escape event is contained
in the event that the fixed physical diffusion hits `B_-+L` before `B_-`.
The latter probability is

\[
 p_* =\frac{e^{v(a-B_-)/D}-1}{e^{vL/D}-1}.
\]

Each completed renewal consumes at least `tau`, so by conditioning at reset
and a union bound,

\[
 P(\text{escape by }T)\le
 \min\{1,(1+\lfloor T/\tau\rfloor)p_*\}.\tag{9}
\]

The proof does not require a stationary or deterministic feedback boundary.
It does require the continuous diffusion and these point-reset assumptions.
For the canonical constants and `L=2`, `p_*=4.16127e-10`. At one million
steps of size `.0125`, (9) is `5.20163e-5` per cell. To prescribe an upper
bound `epsilon`, choose

\[
 L\ge\frac Dv\log\left[
 1+(e^{v(a-B_-)/D}-1)\frac{1+\lfloor T/\tau\rfloor}{\epsilon}\right].
\]

For the same million-step horizon and `epsilon=1e-6`, this gives `L>=2.24698`.
The formula implementation uses stable log-exponential arithmetic. The
million-step wording only converts a numerical step count into a physical
horizon; it does not turn (9) into a bound for the FV/B3 numerical chain.
B3 starts/resets have nonzero variance, and preserving their mean at `a`
does not preserve the exponential hitting probability. Even a continuous
diffusion with such random resets needs its reset exponential moment in the
numerator, or a support bound such as `a+2h`. The Euler chain additionally
has a different path law. A strict bound for that chain remains separate.
Finally, (9) controls probability mass, not whole feedback-network task
error, which also requires a sensitivity or stability estimate.

## Reproduction

Run `python qualify_stationary.py`, `python qualify_folds.py`, and
`python qualify_susceptibility.py` from this directory. They write all
observations, failures/refinements, and exact source SHA256 values into the
three result files. NumPy, SciPy and mpmath suffice; no training labels or
GPU are used in these mathematical checks.
