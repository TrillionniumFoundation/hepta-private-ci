# Random terminal outputs and a shared phase field

`endpoint_counts.py` merges disjoint binary observations for fixed queries and
returns simultaneous probability intervals using exact rational arithmetic.
`endpoint_count_contraction.py` propagates their shared phase relation to a
tighter rate interval. These APIs take counts and declared query semantics;
they do not receive teacher weights or a complete probability table.

For the existing four-phase, single-rate, symmetric-emission HCSN family, an
ordinary forecast after a zero-time positive observation is
`q_a(t) = 1/2 + (a-1/2) exp(-r*t) cos(r*t)`.
Three zero-time queries and two timed queries constrain four free parameters
in the 25-element F32 storage layout. With `u=(q(t)-1/2)/(a-1/2)` and
`v=(q(2t)-1/2)/(a-1/2)`, `2*u*u-v=exp(-2*r*t)`. The original phase relation
still needs checking; arbitrary positive decay invariants do not ensure it.

For each fixed query, merging `(n,k)` preserves the parameter-dependent
Bernoulli likelihood under the declared independence and common-field
assumptions. Query meanings, conditioning state and time units must agree.
Duplicate block identities and incompatible cohorts are rejected. Distinct
identities alone cannot establish independence or prevent dishonest reuse.

Given `m` queries and failure probability `alpha`, choose integer `K` with
`2*m*2**(-K) <= alpha`, then round each radius upward on a dyadic grid until
`2*n*epsilon**2 >= K`. Hoeffding's inequality and a union bound give joint
coverage at least `1-alpha` for that fixed sampling budget. An externally
justified consumer-to-ideal probability error is added separately.
This does not cover repeated adaptive stopping without an additional rule.

On `0 < r*t <= 3/4`, `(q(2t)-1/2)/(q(t)-1/2)` is the strictly decreasing
function `exp(-r*t)*cos(2*r*t)/cos(r*t)`. Rational Taylor remainders and
interval-sign bisection invert it without new observations. This contraction
uses the same simultaneous coverage event. An interval overlapping a tested
value never supplies a strict sign. Logarithms also use rational series
with an explicit tail bound; displayed binary64 endpoints round outward.

Returned regions are outer enclosures. They do not establish joint
reachability, unique F32 weights, task quality or deployment acceptance.
The premise requires repeated random outputs from a known family; one
deterministic token does not supply these observations.

Run `python -m unittest tools.parameter_field.test_endpoint_counts` from the
repository root. The tests independently check Decimal logarithms, saved
count inverses, pooled observation equality and unresolved versus impossible
phase constraints. No new random observations or model training are performed.

Statistical source: Hoeffding (1963), JASA 58(301), 13-30,
<https://doi.org/10.1080/01621459.1963.10500830>.
