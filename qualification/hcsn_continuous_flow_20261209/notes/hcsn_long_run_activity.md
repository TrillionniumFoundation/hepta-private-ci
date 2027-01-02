# Long-run firing of the fixed-generator regenerative neuron

This note distinguishes a time-independent control policy from a stationary
positive firing rate. It applies to the same Brownian log-state, fixed
finite neural threshold c, fixed reset a>c and positive refractory delay tau.
It uses classical first-passage and renewal arguments, not a new experiment
or a claim of novelty for those probability results.

Let the initial positive gap be d0=x-c, the reset gap d=a-c, and
`X_t=d+nu*t+sigma*W_t` during each active episode. Following every hit the
neuron waits tau and restarts at gap d. The strong Markov property makes the
successive active first-hit times independent with this same law. Tau>0
prevents explosion even before imposing a drift condition.

## 1. Three drift regimes

For an auxiliary observation discount s>0, holding nu and sigma fixed, the
first-hit transform is

\[
 H_s(d)=\exp\left[-d\frac{\sqrt{\nu^2+2s\sigma^2}+\nu}{\sigma^2}\right].
\]

This auxiliary s is not a variation of the financial r or its generator.

- If nu>0, the probability of ever hitting is
  `p(d)=exp(-2nu*d/sigma^2)<1`. If n is the total number of future firings,
  `P(n>=k)=p(d0)*p(d)^(k-1)`. Thus n is finite almost surely and
  `E[n]=p(d0)/(1-p(d))`. A finite optimal boundary does not guarantee an
  indefinitely firing neuron in this regime.
- If nu=0, each first-hit time is finite almost surely, but its mean is
  infinite: the derivative at s=0 of H_s has infinite magnitude. Infinitely
  many firings occur over an infinite horizon, while their asymptotic rate
  is zero. The renewal strong law with infinite-mean interarrival times
  gives `n(T)/T -> 0` almost surely. One can obtain the required diverging
  average interarrival time by applying the ordinary strong law to every
  truncated interarrival variable and then increasing the truncation bound.
- If nu<0, differentiating H_s at s=0 gives mean active first-hit time
  `d/(-nu)`. Regenerative cycles have finite mean `tau+d/(-nu)`, and the
  asymptotic firing rate is

\[
 \boxed{\lambda(c)=\frac1{\tau+(a-c)/(-\nu)}.}
\]

The initial positive gap changes the first cycle but not this asymptotic
rate. The no-intervention cost phase has zero events by its policy, separately
from these finite-boundary drift classifications.

## 2. The stationary rate and finite-time flow have different phase limits

For nu<0 and K approaching Kmax from below, the global boundary theorem gives
`b0 exp(c) ~ A(Kmax-K)`, A=gamma/(gamma+1), and
`c_K ~ -1/(Kmax-K)`. Put u=-nu>0. Then

\[
 \lambda(K)=\frac{u}{u\tau+a-c(K)}
 \sim \frac{u}{\log(1/(K_{max}-K))},
\]

and

\[
 \lambda_K=
 \frac{u c_K}{(u\tau+a-c)^2}
 \sim-{u\over (K_{max}-K)\log^2(1/(K_{max}-K))}.
\]

The expression with log uses the usual arbitrary fixed reference scale
inside its argument; changing that scale adds only a bounded constant.
The rate tends to zero, but its left derivative diverges. Its inactive zero
extension is therefore not C1. This does not contradict the reviewed C1
result for firing density at every fixed finite T: taking a long-time limit
is a different operation. No uniform-in-T gradient conclusion follows from
the finite-time result.

Raising this steady rate to any fixed positive power does not remove the
derivative divergence: the factor `(Kmax-K)^(-1)` still dominates every
fixed logarithmic power. The already-defined B^2 communication remains C1;
decoding it into the asymptotic firing rate reintroduces conditioning near
the silent phase.

## 3. An explicit persistent-firing physical parameter family

The HX roots satisfy

\[
 r=D\eta\gamma,\quad
 \nu=D(\gamma-\eta),\quad
 \delta=D(\eta-1)(\gamma+1),\quad \sigma=\sqrt{2D}.
\]

Choosing D>0 and eta>gamma>1 gives positive r,delta,sigma, a negative
physical drift and gamma>1. It therefore allows a positive long-run firing
rate for finite thresholds and the original discounted count's C1 cost-phase
extension, simultaneously. These shape conditions must still be combined
with the separate coupon/principal/recovery admissibility conditions. They
do not imply the whole financial parameter space is valid.

For example, the exact-real shape D=1/32, gamma=3/2, eta=2 gives
sigma=1/4, r=3/32, delta=5/64 and nu=-1/64. This is a parameter construction,
not an additional executed case. The new global scalar roster instead
deliberately includes both negative and positive drifts to check distinct
phase exponents; its gamma-two case is not a persistent-firing example.

This classification informs model selection and the choice of communicated
statistic. Keeping a constant generator preserves the derived HX operators.
Changing drift continuously with incoming signals creates a different
time-dependent problem and requires its own value/first-passage treatment.
