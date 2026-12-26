# Reset location determines the spiking threshold

The current Call/Put force model has a verified interior minimum, but its **nominal reset uses an endpoint logarithmic threshold**, not the fold's square-root threshold. `PROOF_ZH.md` proves both cases and the critical half-bottleneck case. This resolves a concrete mechanism ambiguity in describing the neuron as having smooth phase transitions.

## Global shape qualification

For the fixed financial contract on `[0,.8]`, outward interval arithmetic and an analytic derivative bound establish:

| Quantity | Bound or value |
|---|---:|
| Call curvature over the full interval | `A'' >= 0.4391642694` |
| Nominal combined curvature over the full interval | `g'' >= 1.1003022674` |
| Nominal third derivative magnitude | `|g'''| <= 193.626329454` |
| Unique minimum location | `x* = 0.339815591924174` |
| Fold input | `I* = 0.472293190576291` |
| Fold curvature | `g''(x*) = 2.39864824134` |

The interval check uses 401 points, 60 decimal digits, and a 100-term alternating normal-CDF series with an explicit remainder. The analytic third-derivative bound extends those point intervals to every location between them. This is not an assertion of convexity from a favorable plot. The full interval records and source identities are committed.

For this fixed curve, any nonzero nonnegative force pair produces a strictly convex `g`; an interior minimum additionally requires `rho > 0` and `kappa/rho > 0.1408461961158`. The condition is verified for the nominal `.4/.7` pair and is not claimed for every financial contract or domain.

## Three different reset regimes

| Reset | Deterministic silence threshold | Period near threshold |
|---|---|---|
| Nominal `a=.3 < x*` | `g(a)=0.474283328754288` | `log(1/epsilon) / (-g'(a)) + O(1)` |
| Critical `a=x*` | `I*` | `pi / (2 sqrt(c epsilon))` |
| Alternative `a=.5 > x*` | `I*` | `pi / sqrt(c epsilon)` |

Here `c=g''(x*)/2` and epsilon is the distance below the relevant threshold. The nominal model still fires deterministically at the global fold, with period `16.43618149` and rate `0.06084138`. Replacing its mechanism with the alternative reset's fold scaling would misdescribe the actual model.

At the smallest predefined epsilon `1e-7`, the normalized full-fold period is `0.9990606`, the half-fold value is `0.9981060`, and the normalized endpoint logarithmic increment is `0.9992049`. Four independent ODE first-hit integrations and two non-hitting stable-equilibrium trajectories agree with the derived classification. All 30 predefined positive-noise cases have strictly positive stationary flux.

## Numerical warnings retained and checked

Two float64 quadratures at epsilon `1e-7` report roundoff warnings; their messages and estimates remain in `CHECKS.json`. `high_precision.py` independently recomputes both cases at 80 decimal digits with the same binary64 input/reset values. Relative differences are `4.01e-9` and `3.78e-9`, respectively. These are numerical comparisons, not rigorous interval enclosures of the periods. The analytic asymptotic proof does not depend on declaring those warnings absent.

The deterministic model is examined directly; the stochastic implementation is not forced to accept zero noise outside its numerical domain. For every fixed positive noise and finite top, stationary flux is positive and smooth, so there is no exact deterministic silent phase. Reset events remain meaningful, while probability/flux derivatives can support ordinary differentiation across the deterministic threshold. Small-noise conditioning and full spike-time information are separate questions.

## Reproduction

Use Python 3 with NumPy, SciPy, mpmath and matplotlib. The `continuous_rate` sibling supplies the pinned financial fields and stochastic rate operator. Run evidence-generating scripts in a fresh copied directory because they refuse to overwrite their committed outputs:

```bash
python convexity.py
python call_convexity.py
python check.py
python high_precision.py
python figure.py
```

`PHASE_DIAGNOSTICS.png`, its SVG and `PLOT_DATA.json` expose the force shape, distinct deterministic thresholds, asymptotic scales and positive-noise smoothing. The figures describe a mathematical neuron model; they do not represent a new trained-task benchmark.
