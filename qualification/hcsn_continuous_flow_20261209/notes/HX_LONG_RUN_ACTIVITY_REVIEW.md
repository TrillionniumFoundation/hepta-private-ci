# Independent static review: long-run activity

**Disposition: reviewed and mathematically consistent under the stated fixed-generator assumptions.**
No change to the reviewed source is required.

Reviewed source:
`hcsn_long_run_activity.md`, SHA-256
`a1ecf238de0c0bfa69770f785b6cca20cd02d22623abc7a2d132e86c5582f458`.

This review is a proof audit. It does not import a candidate, evaluate a new
numerical case, fit a model, or expand the existing finite-time qualification.
The source correctly distinguishes a stationary control policy from a
positive asymptotic firing rate.

## 1. First-hit transform and its meaning

For the active gap process
\[
Y_t=d+\nu t+\sigma W_t,\qquad d>0,\quad \sigma>0,
\]
and first hit \(T_0\), the bounded decaying solution of
\[
\tfrac12\sigma^2 H''+\nu H'-sH=0,\qquad H(0)=1
\]
is
\[
H_s(d)=\mathbb E_d[e^{-sT_0};T_0<\infty]
 =\exp\!\left[-d\frac{\sqrt{\nu^2+2s\sigma^2}+\nu}{\sigma^2}\right],
 \quad s>0.
\]
The displayed transform therefore includes the defective hitting mass when
\(\nu>0\); no normalization by the eventual-hit probability is appropriate.
The source explicitly holds \(\nu,\sigma\) fixed as the auxiliary \(s\) varies.
This avoids confusing observation discount with a change of financial \(r\)
and its associated generator.

The strong Markov argument can be stated as independent potential reset
cycles, including a possibly infinite first-hit time. Actual firings cease
after the first nonreturn in the positive-drift regime. This is the
interpretation used by the source's tail formula.

## 2. The three drift regimes

### Positive drift

For \(\nu>0\), letting \(s\downarrow0\) gives
\[
p(d)=\mathbb P_d(T_0<\infty)=e^{-2\nu d/\sigma^2}<1.
\]
With active initial gap \(d_0>0\), fixed reset gap \(d=a-c>0\), and \(N_\infty\)
the total count, successive strong Markov restarts give, for \(k\ge1\),
\[
\mathbb P(N_\infty\ge k)=p(d_0)p(d)^{k-1}.
\]
Taking \(k\to\infty\) proves that the total count is finite almost surely;
summing the tail gives \(p(d_0)/(1-p(d))\).
A finite positive refractory delay changes event times but not this eventual
count. The claim presupposes the source's initially active state; an initially
waiting or immediately intervening state would require its own first-event
accounting.

### Zero drift

For \(\nu=0\), \(p(d)=1\), while the derivative of \(H_s\) at zero has infinite
magnitude. Each hit is almost surely finite and has infinite mean. Every
fixed number of regenerative cycles is completed in finite time almost
surely, so the eventual event count is infinite.

Let \(Z_i=\tau+T_i\) be reset interarrival times. For every integer \(M>0\),
the ordinary strong law applied to \(\min(Z_i,M)\) implies
\[
\liminf_{n\to\infty}\frac1n\sum_{i=1}^n Z_i
 \ge \mathbb E[\min(Z_1,M)]
\]
on a common probability-one event. Increasing \(M\) makes the right side
diverge, proving that the average interarrival time tends to infinity.
Inversion of the renewal epochs then gives \(N(T)/T\to0\) almost surely.
The source's truncation argument is sufficient; no finite-mean renewal
theorem is applied incorrectly to this regime.

### Negative drift

For \(\nu<0\), the eventual-hit probability is one. Since
\[
\left.\frac{d}{ds}
 \frac{\sqrt{\nu^2+2s\sigma^2}+\nu}{\sigma^2}\right|_{s=0}
 =\frac1{-\nu},
\]
the mean active duration is \(d/(-\nu)\). Hence the mean reset interarrival
time is \(\tau+d/(-\nu)\), and its reciprocal is the positive almost-sure
long-run rate
\[
\lambda(c)=\frac1{\tau+(a-c)/(-\nu)}.
\]
The initial positive gap changes the first delay but not this limit.
The assumption \(\tau>0\) also supplies a deterministic nonexplosion bound,
independently of the drift classification.

## 3. The cost-phase derivative of the long-run rate

Put \(\Delta=K_{\max}-K\) and \(u=-\nu>0\). The reviewed global boundary
theorem supplies
\[
c(K)=\log\!\left(\frac{\gamma}{(\gamma+1)b_0}\Delta\right)+o(1),
\qquad c_K\sim-\frac1\Delta.
\]
The derivative statement uses the established boundary derivative, not a
formal differentiation of an unspecified \(o(1)\) remainder.

Consequently
\[
\lambda(K)=\frac{u}{u\tau+a-c(K)}
 \sim \frac{u}{\log(1/\Delta)}
\]
with any fixed reference scale making the logarithm dimensionless. The exact
chain rule is
\[
\lambda_K=\frac{u\,c_K}{(u\tau+a-c)^2}
 \sim-\frac{u}{\Delta\log^2(1/\Delta)}.
\]
The sign and divergence in the source are correct. Both the active derivative
and the one-sided difference quotient at the inactive zero extension have
unbounded negative magnitude; the extended rate is continuous but not
differentiable at the phase.

For every fixed \(p>0\),
\[
\frac{d}{dK}\lambda(K)^p
 \sim-\frac{p u^p}{\Delta\log^{p+1}(1/\Delta)},
\]
which still diverges. A fixed power regularizes the algebraic risk asymptotic
in the other note but cannot regularize this logarithmic stationary-rate
asymptotic. The distinction is substantive and correctly preserved.

There is no contradiction with the fixed-finite-time flow's \(C^1\) extension:
that theorem fixes observation time before taking the phase limit. This
review does not exchange the long-time and phase limits or assert a uniform
bound in time. Decoding a smooth boundary-squared message into this rate
restores its singular conditioning.

## 4. Compatible physical shape

The source identities
\[
r=D\eta\gamma,\quad
\nu=D(\gamma-\eta),\quad
\delta=D(\eta-1)(\gamma+1),\quad
\sigma=\sqrt{2D}
\]
satisfy \(r-\delta-D=\nu\) and the corresponding characteristic equation.
Thus \(D>0,\eta>\gamma>1\) gives simultaneously:

- a positive rate and dividend parameter;
- positive volatility;
- negative log drift and therefore persistent finite-threshold renewal;
- \(\gamma>1\), the condition for the original discounted count's \(C^1\)
  cost-phase extension at fixed physical observation.

For \(D=1/32,\gamma=3/2,\eta=2\), direct substitution gives
\[
\sigma=\tfrac14,\quad r=\tfrac3{32},\quad
\delta=\tfrac5{64},\quad \nu=-\tfrac1{64},
\]
as stated. These are exact binary-representable shape values. They do not
supply coupon/principal/recovery admissibility by themselves, and the source
explicitly retains that separate requirement. The example is a mathematical
construction and has not been added to the executed scalar roster.

## 5. Relation to the saved global scalar cases

The frozen three-shape roster has
\[
\nu_{\gamma=.5}=-\tfrac3{64},\qquad
\nu_{\gamma=1}=-\tfrac1{64},\qquad
\nu_{\gamma=2}=+\tfrac1{64}.
\]
These equalities follow from its registered exact shape coordinates.
The last case therefore has finite total event count almost surely under a
finite threshold. Its positive finite-time firing density is compatible with
a zero long-run rate. A successful scalar phase qualification must describe
these as finite-threshold policies, not three persistently firing examples.

## Scope and residual obligations

The reviewed assertions require a fixed threshold and generator within each
stationary model, independent Brownian restarts through the strong Markov
property, a fixed reset gap and positive refractory delay. They do not cover
arbitrary inputs changing drift during an episode. The source states this
limit and makes no new performance or novelty claim.

No mathematical blocker was found in the stated note. The numerical
qualification of long-time rates, any uniform-in-time derivatives, and a
trainable population implementation remain separate tasks; this proof review
does not mark those tasks complete.

