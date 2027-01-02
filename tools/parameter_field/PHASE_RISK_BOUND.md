# Phase parameter regions and future loss

`phase_risk_bound.py` converts a common parameter region into a conservative
bound on future expected excess natural-log loss for the declared C4 phase
family. The coefficients are one shared positive rate and symmetric sensor
accuracies. The caller establishes the model family and joint region coverage.

## Interface

Start with a nonempty result from [endpoint counts](ENDPOINT_COUNTS.md).
An optional phase contraction can tighten the rate by intersection with the
base rate interval. Preserve the same calibration data and coverage event.
Flatten the result to a mapping containing `rate` and each sensor name:

```python
from fractions import Fraction as F
from tools.parameter_field.phase_risk_bound import (
    midpoint_f32, population_excess_nll_bound,
)

region = {"rate": recovered["rate"], **recovered["accuracies"]}
candidate = {name: midpoint_f32(box) for name, box in region.items()}
bound = population_excess_nll_bound(
    region, candidate,
    expected_horizon=F(761, 100),
    expected_sensor_counts={name: F(8) for name in recovered["accuracies"]},
)
upper = bound["expected_excess_nll_upper"]  # exact rational upper bound
```

The displayed schedule moments are those of the original `frequent` research
group: 32 spacings, their mean 0.23 seconds, mean final delay 0.25 seconds,
missing probability 0.25 and three equally likely sensors. Callers must supply
moments for their own schedule. Time includes unobserved intervals and the
final pending time; sensor counts include only actual observations.

`midpoint_f32` returns the actual stored value as a Fraction and requires it
to remain inside the interval. This is a candidate rule, with no optimality
claim. Pass actual stored coefficients after any other materialization path.
All rates and schedule moments must be Fractions; parameter intervals use
`endpoint_counts.Interval`. Sensor names must exclude the reserved key `rate`.

## Why the bound holds

Assume a common uniform initial phase and an exogenous observation schedule
independent of the hidden process and observation noise. For a given schedule,
let T be total physical time and n_j the observed sensor counts. The full
Poisson phase path and sensor observations have relative entropy

    T * [r*log(r/rhat) - r + rhat]
      + sum_j n_j * BerKL(a_j || ahat_j).

Data processing to history and terminal label, followed by the KL chain rule,
bounds the expected conditional prediction KL by this expression. That
conditional KL is excess NLL above the true family's ideal Bayes predictor.
Fixed candidate coefficients make both divergences convex in the true
coefficient, so interval maxima occur at endpoints. Average over the independent
schedule using E[T] and E[n_j]. The implementation encloses logarithms with
rational intervals and reports each contribution as well as their sum.

## Statistical and numerical scope

On a jointly covered calibration-region event, the selected candidate has the
reported bound on its expected loss over independent future histories. A 99%
fixed-budget calibration region transfers that same event; it does not give a
99% per-history loss guarantee. Separate fixed budgets do not automatically
have simultaneous coverage, and selecting a stopping budget needs its own
valid coverage argument. The API does not supply that argument.

The result concerns ideal Bayes predictions for fixed coefficients. Adaptive
observation schedules, tail risk, unknown model families, old-task retention
and deployment acceptance require separate analysis. A midpoint field need not
satisfy every calibration constraint; the region can be an outer box.

`numerical_nll_correction(m, epsilon)` returns `epsilon/(m-epsilon)` only when
the caller independently justifies a positive ideal label-probability floor m
and an absolute implementation error epsilon below m. It does not establish
either premise. Prediction clipping is another explicit scoring choice.

Run the fixed regressions with:

```sh
python -m unittest tools.parameter_field.test_phase_risk_bound
```

Tests include saved count-derived fields, independent directed 900-digit log
references, the near-equal-rate cancellation case, invalid storage intervals
and the reserved-key regression. They generate no new random observations,
model forecasts or task labels.
