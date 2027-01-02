# Direct F32 selection from a parameter uncertainty interval

`minimax_f32(interval, kind="rate" | "emission")` minimizes the maximum endpoint KL over positive finite F32 values **inside the supplied exact interval**. A verified result contains the actual stored coefficient, bit pattern, rigorous objective enclosure, and optimal bit patterns. An empty storage grid or unresolved numerical comparison returns no candidate.

The rate divergence is `D(r,s)=r log(r/s)-r+s`. The emission divergence is Bernoulli KL. These are components of the declared four-phase family's full-path KL bound; they are not measured task losses. See `PHASE_RISK_BOUND.md` for the predictive-risk premises.

## Why only two adjacent storage values are needed

For interval endpoints `l<u`, let `g(q)=D(l,q)-D(u,q)`. Its derivative is `(u-l)/q` for rates and `(u-l)/(q(1-q))` for emissions, so it increases strictly. At the lower endpoint it is negative; at the upper endpoint it is positive. Before its unique root, the upper endpoint dominates the worst-case objective, which decreases; after the root, the lower endpoint dominates and the objective increases.

The continuous centers are:

- Rate: `exp((u log u-l log l)/(u-l)-1)`.
- Emission: `sigmoid((h(u)-h(l))/(u-l))`, where `h(p)=p log p+(1-p)log(1-p)`.

Therefore a discrete optimum is one of the center's two adjacent feasible F32 values, or the closest feasible endpoint if only one side exists. The implementation searches the ordered positive F32 bit domain using exact rational logarithm enclosures. It does not round a computed continuous center twice.

Logarithm bounds use 24, 48, then 64 series terms as necessary, respecting the existing logarithm API's precision limit. Unknown signs and overlapping objective enclosures fail explicitly. Symmetric Bernoulli intervals at `q=1/2` are handled by exact symmetry. Singleton intervals and intervals with no representable value are separate cases.

For a rectangular parameter region and nonnegative independent schedule weights, the full-path objective is a sum of independent coordinate maxima. The same coordinate choices consequently minimize that box objective for every nonnegative choice of expected horizon and sensor counts. Correlated constraints and schedules changed by the candidate do not have this separation property.

## Scope and use

The input must be an `Interval` with exact `Fraction` endpoints. Rates are strictly positive; emission intervals lie strictly within `(0,1)`. A particular consumer can impose further admissibility rules, which must be checked when materializing the returned value. No teacher weights, task labels, or sample generator enter the selector.

Choosing a candidate from a random calibration region preserves a uniform region bound on its original coverage event. Interpreting the bound as future predictive loss still requires independent future episodes and the common-initial-state and exogenous-schedule assumptions of `PHASE_RISK_BOUND.md`. Minimizing a full-path upper objective does not imply optimal actual prediction risk, old-task retention, or automatic adoption.

```python
from fractions import Fraction
from tools.parameter_field.endpoint_counts import Interval
from tools.parameter_field.kl_minimax_f32 import minimax_f32

proposal = minimax_f32(Interval(Fraction(3, 4), Fraction(5, 4)), kind="rate")
if proposal["status"] == "verified_minimax_f32":
    stored_rate = proposal["candidate"]
```

The regression tests compare the search against independent 100-digit exhaustive enumeration of six small storage grids. They also check symmetric and singleton intervals, empty storage sets, invalid domains, and explicit refusal when logarithm bounds cannot resolve a sign. The real near-symmetric interval `[1/4, 3/4+10^-100]` checks the precision limit: it must return unresolved, without requesting unsupported logarithm terms or asserting an optimum.
