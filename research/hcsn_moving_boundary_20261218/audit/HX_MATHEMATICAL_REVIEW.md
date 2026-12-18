# Independent He–Xiong and moving-boundary mathematical review

Date: 2026-12-18. Temporary research note for the parent agent; existing
repository files were not modified.

## Primary sources and scope

He, Z. and Xiong, W. (2012), *Rollover Risk and Credit Risk*, Journal of
Finance 67(2), 391–430, DOI 10.1111/j.1540-6261.2012.01721.x.

- Author PDF: https://www.princeton.edu/~wxiong/papers/rollover.pdf
- Alternate author PDF: https://zhiguohe.net/wp-content/uploads/2023/12/The-Journal-of-Finance-2012-HE-Rollover-Risk-and-Credit-Risk.pdf
- Model: paper pp. 394–400, Eqs. (1)–(11).
- Free boundary: p. 401, Eq. (12); Appendix Eq. (A6), p. 421.
- Equity: Appendix Eq. (A7), p. 422.
- Calibration: Table I p. 403; Figure 2 and discussion pp. 404–405.

The original model has a positive-state diffusion, debt valuation, equity
continuation and optimal stopping. It does not specify a regenerative neuron,
reset, repeated spikes, or an equity-gradient restoring force. The original
default CDF is not a put price. Only equity imposes value matching and smooth
pasting. A newly designed debt-loss contract can impose another C1 contact,
as existing `hcsn_hx_wire_20261214/debt_put` research already does; this is an
additional admissibility problem, not an original probability identity.

## 1. Original equations and exact barrier

Under the model measure, `dV/V=(r-delta)dt+sigma*dW`. Principal and coupon
rates are `p=P/m` and `c=C/m`. Put `kappa=xi*k`, `R=r+kappa`, recovery
`alpha`, tax benefit `pi`, `v=log(V/B)`, and `nu=r-delta-sigma^2/2`.
The bond equation is

\[
\partial_\tau d=(r-\delta)Vd_V+\tfrac12\sigma^2V^2d_{VV}-Rd+c,
\quad d(B,\tau)=\alpha B/m,\quad d(V,0)=p.
\]

Define the first hit `tauB=inf{t>=0:v+nu*t+sigma*W_t<=0}`, its CDF
`F(v,t)=P(tauB<=t)`, and discounted mass
`Gq(v,t)=E[exp(-q*tauB) 1(tauB<=t)]`. For `v,t,sigma>0`, let
`s=sigma*sqrt(t)` and `uq=sqrt(nu^2+2q*sigma^2)`. Then

\[
F=\Phi((-v-\nu t)/s)+e^{-2\nu v/\sigma^2}\Phi((-v+\nu t)/s),
\]

\[
G_q=e^{(u_q-\nu)v/\sigma^2}\Phi((-v-u_qt)/s)
+e^{-(u_q+\nu)v/\sigma^2}\Phi((-v+u_qt)/s).
\]

Original Eq. (8) is exactly

\[
d=\frac cR+e^{-R\tau}(p-c/R)(1-F)+(\alpha B/m-c/R)G_R.
\]

Equity obeys

\[
(\mathcal L-r)E+\delta V-(1-\pi)C+d(V,m;B)-p=0,
\qquad E(B)=E_V(B)=0,
\]

with no superlinear growth at infinity. Omitting `d(V,m;B)-p` changes the
rollover model. Set `a=nu/sigma^2`, `z=sqrt(a^2+2r/sigma^2)`,
`eta=z-a>1`, and `gamma=z+a>0`. In log coordinates the operator factors as
`(sigma^2/2)(D-eta)(D+gamma)`. For running source `g(v;B)`, its killed
half-line resolvent is

\[
E(v)=\frac1{\sigma^2z}\left[
e^{-\gamma v}\int_0^v(e^{\gamma s}-e^{-\eta s})g(s;B)ds
+(e^{\eta v}-e^{-\gamma v})\int_v^\infty e^{-\eta s}g(s;B)ds\right].
\]

Thus `Ev(0)=(2/sigma^2)*integral exp(-eta*s)g(s;B) ds`. Since this source
is affine in B, smooth pasting can be solved directly. Write

\[
I_F=\int_0^\infty e^{-\eta v}F(v,m)dv,\quad
I_G=\int_0^\infty e^{-\eta v}G_R(v,m)dv,
\quad K_0=(1-\pi)C+(1-e^{-Rm})(p-c/R).
\]

Then

\[
B=\frac{K_0/\eta+e^{-Rm}(p-c/R)I_F+(c/R)I_G}
{\delta/(\eta-1)+(\alpha/m)I_G}.
\]

This equals original Eq. (12), not a constant-rollover approximation.
For stability use `delta/(eta-1)=sigma^2*(gamma+1)/2`. The denominator is
positive for `delta,sigma>0,alpha>=0`; a positive interior barrier also
requires a positive numerator. Outside that regime, treat the boundary
endpoint separately.

Let

\[
B_z(x)=\frac{\Phi(x\sigma\sqrt m)
-e^{(z^2-x^2)\sigma^2m/2}\Phi(-z\sigma\sqrt m)}{z+x}.
\]

Then `IF=B_z(-a)+B_z(a)` and `IG=B_z(-zR)+B_z(zR)`, with
`zR=sqrt(a^2+2R/sigma^2)`. The liquid limit `kappa=0` has a removable
singularity:

\[
B_z(-z)=s\phi(zs)-zs^2\Phi(-zs),\qquad s=\sigma\sqrt m.
\]

Use the limit and its Taylor expansion near this point; epsilon substitutions
change values and gradients. Root differences should be rationalized, e.g.

\[
z-z_R=-\frac{2\kappa}{\sqrt{\nu^2+2r\sigma^2}
+\sqrt{\nu^2+2R\sigma^2}}.
\]

For `H(B,theta)=B*D(theta)-N(theta)=0`, the implicit derivative is
`B_theta=(N_theta-B*D_theta)/D`. Differentiating only `E(B)=0` is singular
because `E_V(B)=0`; use the nondegenerate full boundary equation.

### Stable first-passage tails

Direct exponential times CDF can overflow despite its bounded result. Put
`K=-(v+nu*t)^2/(2*sigma^2*t)-q*t`. The first term of Gq equals

\[
\tfrac12e^K\operatorname{erfcx}((v+u_qt)/(\sigma\sqrt{2t})).
\]

When `v>=uq*t`, its second term has the same expression with minus replacing
plus. Otherwise evaluate the second term in log space, with nonpositive
prefactor. For `nu<0`, rationalize `(uq+nu)/sigma^2=2q/(uq-nu)`. Add with
logaddexp. This also gives F at q=0, including negative drift.

## 2. Reference computations actually run

Code: `hx_reference.py`; output: `hx_reference_results.json`.
SciPy quadrature independently checks the analytical divided differences.

| Parameters | Analytic boundary | Independent integral agreement |
|---|---:|---:|
| Published Table I | 67.44151539060367 | relative 4.22e-16 |
| Same, xi=2 | 69.81805488067813 | relative 1.23e-15 |
| kappa=0 | 65.0484029360354 | identical float output |
| kappa=1e-12 | 65.04840293627556 | relative 2.19e-16 |
| delta=r | 71.66708262634677 | relative 3.97e-16 |
| sigma=1e-6 | 48.281733088350336 | identical float output |
| maturity=1e-6 | 102.7425165695022 | relative 5.11e-13 |

Table I gives spreads 330.3517268bp at xi=1 and 499.7786614bp at xi=2,
close to the paper's rounded 330/499.6. Debt price is 61.12967918, while
principal is 61.68. The article's word “par” is not a suitable exact regression
oracle: at par continuous coupon yield must equal C/P, which differs from
r+330bp for the printed table. This is a calibration/text consistency
observation, not a misconduct claim.

A 480-case grid spanning negative/zero/positive drift, sigma 1e-6 to 2,
horizon 1e-8 to 100 and margin zero to 100 had no violation of `0<=G<=F<=1`.
These checks are evidence, not formal float error bounds. An initial ordinary
quadrature missed the narrow positive-drift layer at tiny sigma. Scaling the
integral by `min(sigma*sqrt(m),sigma^2/(2nu))` repaired the reference. Boundary
agreement alone can hide an incorrect tiny first-passage integral.

## 3. Exact deterministic piecewise-linear boundary operator

Let `A_t=A0+mu*t+sigma*W_t`, with deterministic continuous boundary b.
On interval `[t_i,t_{i+1}]`, let `h_i>0`, boundary slope
`c_i=(b_{i+1}-b_i)/h_i`, and margin drift `a_i=mu-c_i`. For x,y>0 the killed
transition density is

\[
k_i(y|x)=\frac{e^{-(y-x-a_ih_i)^2/(2\sigma^2h_i)}}
{\sigma\sqrt{2\pi h_i}}
\left[1-e^{-2xy/(\sigma^2h_i)}\right].
\]

**Proof.** Reflection gives unrestricted Gaussian minus
`exp(-2a_i*x/sigma^2)` times the image Gaussian starting at -x. Their ratio
is exactly `exp(-2xy/(sigma^2*h_i))`, proving formula and positivity.
Numerically use `-expm1(-2xy/(sigma^2*h_i))`.

Start with delta mass at `x0=A0-b0>0`; propagate
`rho_{i+1}(y)=integral rho_i(x)*k_i(y|x)dx`. This density is exact. Slope
changes at continuous boundary knots require no reset. Integrate the last
stage with analytic local survival `S_i=1-F_i` to obtain exact continuous-time
survival, not a discrete-node crossing test.

An equivalent positive sum avoids cancellation for tiny risks:

\[
F_b(T)=\sum_i\int_0^\infty\rho_i(x)F(x,h_i;a_i,\sigma)dx,
\]

\[
G_{b,q}(T)=\sum_i e^{-qt_i}\int_0^\infty\rho_i(x)
G_q(x,h_i;a_i,\sigma)dx.
\]

The latter discounts to the actual hit time within each interval. Discounting
all an interval's first-hit mass to its endpoint is an approximation.

### Differentiability theorem

With fixed finite knot count, positive intervals, volatility and initial
margin, the exact integrals are continuously differentiable in boundary knot
values, drift, volatility, and initial margin. On compact parameter domains
bounded away from `sigma=0,h_i=0,x0=0`, polynomial-times-Gaussian domination
allows differentiation under the finite product integrals. A differentiated
finite quadrature approximates this exact derivative.

With `d=y-x-a*h`, `c=2/(sigma^2*h)`, `zeta=c*x*y`,

\[
\partial_x\log k=\frac d{\sigma^2h}+\frac{cy}{e^\zeta-1},\quad
\partial_y\log k=-\frac d{\sigma^2h}+\frac{cx}{e^\zeta-1},
\]

\[
\partial_a\log k=\frac d{\sigma^2},\quad
\partial_\sigma\log k=-\frac1\sigma+\frac{d^2}{\sigma^3h}
-\frac{2\zeta}{\sigma(e^\zeta-1)}.
\]

At zero endpoints differentiate the product, not its singular log. At large
zeta the final ratios tend to zero. Each trainable internal knot affects both
adjacent drifts. The first boundary also affects x0 if A0 stays fixed. Shifting
A0 and all boundary values by the same constant must leave results invariant.

This is a distributional sensitivity theorem. Brownian sample paths are not
differentiable ODE trajectories; deterministic saltation is not a formula for
their samplewise first-passage-time derivatives.

### Exact truncation bound

Restrict only internal margins to `0<X_i<=U_i`, and use analytic survival for
the final interval. Let S_U be the exact truncated integral. Unrestricted
endpoints obey `X_i~Normal(m_i,sigma^2*t_i)` with
`m_i=x0+mu*t_i-(b_i-b0)`. Therefore

\[
0\le S-S_U\le\min\left(1,\sum_{i=1}^{n-1}
\overline\Phi((U_i-m_i)/(\sigma\sqrt{t_i}))\right)=\epsilon_U.
\]

**Proof.** Missing surviving trajectories must exceed an internal truncation.
A union bound on unrestricted Gaussian endpoint events bounds their mass.
No independence between knot events is assumed.

Hence `1-S_U-epsilon_U<=F<=1-S_U`. If H_U is the positive first-hit sum on
retained trajectories, also `H_U<=F<=1-S_U`. Missing mass
`L_U=1-H_U-S_U` is nonnegative. The truncated discounted hit sum is a lower
bound; mass discarded at time t_i can contribute at most exp(-q*t_i) times
its size to the omitted discounted expectation.

**Numerical qualification.** Positive Gauss–Legendre weights ensure positive
summands, not exact sub-Markov row mass or rigorous quadrature error.
N/2N/4N differences are convergence diagnostics. The analytic tail bound is
for exact truncated integrals. A strict computed enclosure must additionally
bound quadrature and roundoff, expanding both endpoints. Clamping erroneous
mass into [0,1] does not prove a bound and changes derivatives.

### C2 boundary enclosure

If `|b''|<=M_i` on each interval, its chord ell satisfies

\[
|b(t)-\ell(t)|\le M_i(t-t_i)(t_{i+1}-t)/2\le M_i h_i^2/8.
\]

Take `epsilon=max_i M_i*h_i^2/8`. The continuous piecewise-linear boundaries
`ell-epsilon` and `ell+epsilon` bracket b. Higher boundaries cause earlier
hits under the same Brownian path, proving

\[
F_{\ell-\epsilon}\le F_b\le F_{\ell+\epsilon},\qquad
G_{\ell-\epsilon,q}\le G_{b,q}\le G_{\ell+\epsilon,q}.
\]

Hold absolute A0 fixed: initial margins become `x0+epsilon` and
`x0-epsilon`. If the latter is nonpositive the upper process has already hit,
so its first-passage mass is one. Different constant shifts per interval can
create jumps and are not admissible inputs to the continuous-boundary solver.

A sharper continuous endpoint-preserving alternative uses tangents to the
error parabola. Its piecewise-linear upper envelope at fractional knots
`0,1/4,3/4,1` has offsets `0,M*h^2/8,M*h^2/8,0`: it is the minimum of the
parabola's tangent lines at the left endpoint, midpoint, and right endpoint.
Each tangent dominates the concave parabola. Adding/subtracting this offset
from each chord gives conservative continuous envelopes preserving b0, at
the expense of additional knots.

Probability enclosure is not gradient enclosure. Claiming derivatives of the
true curved-boundary model needs separate sensitivity convergence analysis.

### Independent continuous-time Monte Carlo oracle

Sample unrestricted Gaussian endpoints X_i. Conditional on them, interval
Brownian bridges are independent. With positive endpoints, each bridge's
survival probability is `1-exp(-2*X_i*X_{i+1}/(sigma^2*h_i))`; if either is
nonpositive it is zero. The product is a bounded unbiased survival estimator
for the piecewise-linear model, with no missed intra-interval crossings.
Report sampling uncertainty separately from quadrature error.

## 4. Neural interpretation and training limits

- Fixed stationary B(theta) has no input-specific information. Pass margins,
  values or first-passage statistics, or make parameters depend on state.
- Conditioning on a random endogenous boundary generated from the same noise
  does not generally leave Brownian noise unconditional. The deterministic
  kernel is not exact for arbitrary endogenous stochastic boundaries.
  Deterministic pathwise envelopes can still give comparison bounds.
- Stationary formulas evaluated at evolving parameters are frozen features
  until a joint PDE or exact moving-boundary construction proves otherwise.
- Equity extended by zero is C1 under smooth pasting but generally not C2;
  its gradient vanishes at the boundary. A margin channel keeps informative
  first-order sensitivity there.
- First passage terminates a process; repeated spikes need explicit reset or
  reinjection. For deterministic transversal events `h(x,theta,t)=0`, event
  derivatives divide by `h_t+h_x*f^-`, and state derivatives require a
  saltation correction. Grazing and changed event order need separate care.
- Exact event-based BP for hard-threshold LIF already exists: Wunderlich and
  Pehle (2021), Scientific Reports 11,12829, DOI 10.1038/s41598-021-91786-z,
  https://www.nature.com/articles/s41598-021-91786-z .
- Closed-form neurons do not solve the global inverse problem for synaptic
  weights. Constrained local editing and analytic readout fits can solve
  selected subproblems; representation learning and credit assignment remain.
- Streaming state may reduce sequence memory, but cost must include channel
  transcendental functions, mixing and quadrature. Dense continuous messages
  do not automatically inherit event-sparse energy or communication savings.
