# Direct optimization of one declared Reset parameter

This extends a known renewal calculation into a bounded, checkable parameter
optimization problem. It is not a new claim that renewal resolvents were
invented here. The user's November 10 HCSN audit already describes a fixed
reset target, refractory delay and constant-reward renewal value. The
December 4 Reset theorem fixes the stochastic process considered below.
The added work here concerns state-dependent reward, explicit reset/edit
costs, the one-parameter optimization reduction, and a rational global-gap
certificate for the serialized parameter.

## Fixed-law assumptions

Between hits of zero, let `dX = a dt + sigma dW`, with `sigma > 0`. At each
hit, pay a declared cost `c(r)` and reset to the same `r > 0`. There is no
refractory delay in this profile. The coefficients, reward function `g`,
and reset rule remain fixed in future time. Let `q > 0` be the discount.
Assume non-explosion and absolute integrability of the discounted reward
and costs; these conditions are verified separately for the instance below.

For the killed, no-reset process and its hitting time tau, write

\[
 H_q(x)=\mathbb E_x[e^{-q\tau};\tau<\infty]
       = e^{-\theta x},\qquad
 \theta=\frac{a+\sqrt{a^2+2q\sigma^2}}{\sigma^2}>0,
\]

\[
 v(x)=\mathbb E_x\int_0^\tau e^{-qt}g(X_t)\,dt.
\]

The total value includes all running reward and every reset cost, including
the cost of a first hit from the initial state. Strong Markov decomposition
gives

\[
 V_r(x)=v(x)+H_q(x)[V_r(r)-c(r)].
\]

Putting `x=r` and using `H_q(r)<1` proves

\[
 J(r)=\frac{v(r)-c(r)}{1-H_q(r)},\qquad
 V_r(x)=v(x)+H_q(x)J(r).
\]

The expected discounted event count is `H_q(x)/(1-H_q(r))`. Positive
inter-hit times are independent with the same law after each reset and
cannot accumulate almost surely. The discount also makes this event count
finite. A reset cost is not interchangeable with a running cost, a terminal
payoff or a first-event-only cost.

## What can be optimized globally

For a compact admitted domain `r in [r_min,r_max]`, with `r_min>0` and
continuous finite `v,c`, maximizing `J` maximizes `V_r(x)` for every fixed
finite `x>0`. A strict improvement in J gives a strict gross improvement at
each such x because `H_q(x)>0`. This concerns one fixed parameter family;
it is not a global optimum over arbitrary neural weights or policies.
Here gross means before the separate one-time edit fee; every recurring
reset cost has already been subtracted in V.

For an initial law mu, let `h_mu = E_mu[H_q(X)]`. If a one-time edit fee k
is charged, the comparison with an unedited baseline r0 is

\[
 \Delta U_\mu(r)=h_\mu[J(r)-J(r_0)]-k.
\]

A uniform J gap of at most epsilon implies an expected-value gap of at most
`h_mu*epsilon <= epsilon` among the edited candidates when the edit fee is
constant. The no-edit choice must still be compared separately.

There is a useful obstruction: **positive gross improvement does not imply
all-state net improvement after a positive edit fee.** Since `H_q(x)->0`
as `x->infinity`, any fixed `k>0` defeats a bounded positive J improvement
for sufficiently large x. A belief lower bound or an explicitly restricted
initial-state domain is needed for a uniform net claim. Call/Put means or a
mean state do not generally determine `h_mu`.

If costs, coefficients or reset rules depend on history, observations,
another cell or the candidate's future policy, the scalar renewal state
above may not close. If a reset also changes the boundary/physical law,
`v` and `H` must be recomputed; they cannot be held fixed silently.

## A fully specified qualification instance

The instance is a declared analytic fixture, not a model fitted to trading
returns. Its utility is unitless and is not measured USD, production NDU,
or a price for actual compute.

| Quantity | Exact declaration |
| --- | --- |
| Drift a | -1/2 |
| sigma | 1 |
| Discount q | 1 |
| Running reward g(x) | x |
| Reset cost c(r) | 1/20 + r^2/4 |
| Admitted reset parameter | [1/4,3] |
| Baseline reset parameter | 1/2, represented as an actual F32 word |
| Initial belief | mass 1/2 at x=1/4 and mass 1/2 at x=3/4 |
| Assumed one-time edit fee | 1/100 unitless fixture utility |
| Global objective gap target | 1/100000000 |

Here `theta=1`. The killed resolvent for linear reward is

\[
 v(x)=x-\tfrac12+\tfrac12e^{-x}.
\]

For general a,q it is `x/q + a(1-H_q(x))/q^2`. This follows either by
discounted stopped Dynkin applied to X, or by checking the killed generator
equation with the growth condition. The killed integral is finite: its
nonnegative integrand is bounded in expectation by
`x+|a|t+sigma E|W_t|`, whose discounted time integral is finite. Stopping,
localization and dominated convergence justify the Dynkin identity. The
reset expression is finite by the geometric renewal denominator and the
finite killed cycle value.

It is enough to maximize

\[
 K(r)=\frac{r-1/20-r^2/4}{1-e^{-r}},\quad
 J(r)=K(r)-\tfrac12,\quad
 V_r(x)=x-\tfrac12+e^{-x}K(r).
\]

The numerator is strictly positive over the admitted interval. The
certificate generator may use derivative bounds to eliminate monotone
subintervals, but its final witness must cover the entire original interval.
It must certify the value at the **serialized F32 candidate**, not only at a
nearby unrounded optimizer iterate. Bounds refer to exact real evaluation of
the declared formula at that F32 value; they do not qualify an arbitrary
F32 approximation of the stochastic kernel.

## Rational exponential enclosure

For rational `x>=0`, let `S_N=sum_{j=0}^N x^j/j!` and
`t=x^(N+1)/(N+1)!`. When `x<N+2`, all later positive terms are bounded by a
geometric series of ratio `x/(N+2)`. Therefore

\[
 S_N\le e^x\le S_N+\frac{t}{1-x/(N+2)}.
\]

Taking positive reciprocals gives exact rational lower/upper bounds on
`e^-x`. No floating-point exp, Decimal exp, quadrature error estimate or
assumed machine epsilon is used in this certificate arithmetic. This
instance fixes N=32 and x in [0,3].

For each interval [l,u], monotonicity encloses `e^-r` between the lower bound
at u and upper bound at l. The concave quadratic numerator has its minimum
at an endpoint and its maximum at an endpoint or the vertex r=2. Ordinary
rational interval products/quotients then bound K. The derivative sign is
the sign of `n'(r)(1-e^-r)-n(r)e^-r`; a nonnegative lower bound proves the
maximum is at u, and a nonpositive upper bound proves it is at l.

The final certificate is a contiguous partition of [1/4,3]. A verifier must
recompute the enclosure for every leaf and check every leaf upper bound is
at most the candidate lower bound plus epsilon. It must check exact coverage,
the F32 word/rational identity, baseline and belief bounds, all source and
profile bindings, and actual cost scope. Claimed bounds supplied by a planner
are never accepted without recomputation.

This is a global gap certificate on the declared compact scalar domain. It
does not prove that the optimum is unique, that the whole neural system is
optimal, or that an altered reset parameter improves classification or real
trading returns. Any external source/semantic/effect admission remains false
until independently bound by the relevant owner.

## Prior work and process binding

- [Hepta HCSN audit, November 10](https://chatgpt.com/library?file_id=libfile_fde3_f-dfa3edcfa7fc8191bb97939fdbfdc1c3_2a707b49f4e88191b36ca8a6f555e3a2&account_id=personal),
  section 5.2 and its saved `renewal_closed` implementation: fixed-policy
  renewal and refractory delay were already established there. Its constant
  running reward becomes a constant perpetual value at zero refractory delay;
  the state-dependent running reward and reset costs here change that case.
- The current stochastic Reset theorem, `THEOREM_v2.zh.md`, is bound by
  SHA256 `c4577cc4e9ee7bc1cb3f50531df784807bb5f39c35e73e1126668a04b88e97d6`.
  The original and repaired-readback qualification are preserved separately
  in [PR #8001](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8001).
- The November 30 `Hepta_WSP_Renewal_Fixed_Ray` archive was inspected before
  this experiment. It optimizes a multiplier scale for a recorded affine
  necessary-condition certificate; it is not a reset-height resolvent search
  and has not been rerun or counted as new work here.
