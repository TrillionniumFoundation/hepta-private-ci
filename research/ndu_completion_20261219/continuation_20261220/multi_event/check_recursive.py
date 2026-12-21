"""Independent root/gradient checks; no network or neural model calls."""

import argparse
from decimal import Decimal, localcontext
import hashlib
import json
import math
from pathlib import Path
import time

import numpy as np
from scipy.optimize import brentq

from recursive import categorical_step


def reference(values, logits, settings):
    """Separate scalar equation/root solver and pairwise variance identity."""
    weights = np.array([math.exp(float(x - max(logits))) for x in logits])
    weights /= sum(weights)
    mean = sum(float(p * v) for p, v in zip(weights, values))
    var = sum(float(weights[i] * weights[j] * (values[i] - values[j]) ** 2)
              for i in range(len(values)) for j in range(i))
    h, a, b, c = (settings[k] for k in ("duration", "alpha", "beta", "constant"))
    risk = var / (h + var)
    f = lambda y: y - mean - h * (a * math.tanh(y) - b * risk + c)
    radius = h * (abs(a) + b + abs(c)) + 1
    return brentq(f, mean - radius, mean + radius, xtol=5e-15, rtol=1e-14)


def checks():
    rng = np.random.default_rng(20261220)
    rows, derivatives, invariants = [], [], 0
    for count in (2, 3, 4, 8, 16, 64):
        for repeat in range(12):
            values, logits = rng.uniform(-.5, 1.2, count), rng.normal(0, .8, count)
            settings = dict(duration=float(rng.uniform(.1, .6)),
                            alpha=float(rng.uniform(-.4, .4)),
                            beta=float(rng.uniform(.01, .12)),
                            constant=float(rng.uniform(-.1, .1)), value_bounds=(-1., 2.))
            step = categorical_step(values, logits, **settings)
            error = abs(step.value - reference(values, logits, settings))
            assert error < 3e-13 and np.all(step.continuation_gradient > 0)
            assert abs(sum(step.continuation_gradient) - 1 / step.denominator) < 3e-14
            assert abs(sum(step.logit_gradient)) < 3e-14
            shifted = categorical_step(values, logits + 7., **settings)
            order = rng.permutation(count)
            permuted = categorical_step(values[order], logits[order], **settings)
            assert abs(step.value - shifted.value) < 2e-14
            assert abs(step.value - permuted.value) < 2e-14
            assert np.max(abs(step.logit_gradient[order] - permuted.logit_gradient)) < 2e-14
            plus = np.minimum(values + rng.uniform(0, .05, count), 1.3)
            assert categorical_step(plus, logits, **settings).value >= step.value - 1e-14
            invariants += 8
            epsilon = 2e-5
            for kind, vector, analytic in (("continuation", values, step.continuation_gradient),
                                           ("logit", logits, step.logit_gradient)):
                for coordinate in range(count):
                    vp, vm = vector.copy(), vector.copy()
                    vp[coordinate] += epsilon
                    vm[coordinate] -= epsilon
                    ap = (vp, logits) if kind == "continuation" else (values, vp)
                    am = (vm, logits) if kind == "continuation" else (values, vm)
                    finite = (reference(*ap, settings) - reference(*am, settings)) / (2 * epsilon)
                    derivatives.append(dict(outcomes=count, case=repeat, kind=kind,
                                            coordinate=coordinate, analytic=float(analytic[coordinate]),
                                            central_difference=finite, error=abs(finite - analytic[coordinate])))
            for parameter, analytic in step.parameter_gradient.items():
                sp, sm = settings.copy(), settings.copy()
                sp[parameter] += epsilon
                sm[parameter] -= epsilon
                finite = (reference(values, logits, sp) - reference(values, logits, sm)) / (2 * epsilon)
                derivatives.append(dict(outcomes=count, case=repeat, kind=parameter,
                                        coordinate=None, analytic=analytic,
                                        central_difference=finite, error=abs(finite - analytic)))
            rows.append(dict(outcomes=count, case=repeat, independent_root_error=error,
                             root_residual=step.residual, denominator=step.denominator,
                             minimum_adjoint=float(min(step.continuation_gradient))))
    assert max(row["error"] for row in derivatives) < 3e-8
    return rows, derivatives, invariants


def counterexamples():
    v, logits = np.array([-.3, .25, .9, 1.2]), np.array([-.2, .4, -.1, .6])
    settings = dict(duration=.23, alpha=.27, beta=.12, constant=-.04, value_bounds=(-1., 2.))
    step = categorical_step(v, logits, **settings)
    s = step.normalized_variance
    driver = settings["alpha"] * math.tanh(step.value) - settings["beta"] * s / (1 + s) + settings["constant"]
    wrong_duration = driver / step.denominator
    shortcuts = dict(actor_gradient_max_abs=float(max(abs(step.logit_gradient))),
                     duration_correct=step.parameter_gradient["duration"],
                     duration_without_innovation_chain=wrong_duration,
                     duration_error=abs(wrong_duration - step.parameter_gradient["duration"]))
    assert shortcuts["actor_gradient_max_abs"] > .05 and shortcuts["duration_error"] > .01
    # A tiny category probability keeps variance finite although v**2 overflows.
    # This previously produced NaN from infinity times an underflowed scale.
    extreme = categorical_step([0., 1e200], [0., -230.25850929940458],
                               duration=1., alpha=0., beta=1e-202, constant=0.,
                               value_bounds=(0., 1e200))
    assert np.isfinite(extreme.logit_gradient).all()
    assert math.isclose(extreme.logit_gradient[1], 1e100, rel_tol=1e-12)
    shortcuts["rare_large_outcome_gradient_finite"] = True
    tiny = categorical_step([0., 1e-12], [0., 0.], duration=5e-324,
                            alpha=0., beta=1e11, constant=0., value_bounds=(0., 1e-12))
    assert math.isfinite(tiny.parameter_gradient["duration"])
    sparse = categorical_step([0., 1e160], [0., -400.], duration=1.,
                              alpha=0., beta=1e-161, constant=0., value_bounds=(0., 1e160))
    assert math.isclose(sparse.logit_gradient[1], math.exp(-400.) * 1e160, rel_tol=1e-12)
    critical_rows = []
    for mean, constant in ((0., 1e-15), (1e-16, 0.)):
        alpha = 1 - 1e-12
        critical = categorical_step([mean, mean], [0., 0.], duration=1., alpha=alpha,
                                    beta=0., constant=constant, value_bounds=(0., 1.))
        with localcontext() as context:
            context.prec = 90
            a = Decimal.from_float(alpha)
            b = Decimal.from_float(mean) + Decimal.from_float(constant)
            low, high = Decimal(-1), Decimal(1)
            for _ in range(340):
                mid = (low + high) / 2
                exponential = (2 * mid).exp()
                tangent = (exponential - 1) / (exponential + 1)
                if mid - a * tangent - b > 0:
                    high = mid
                else:
                    low = mid
            exact = (low + high) / 2
            true_d = 1 - a + a * tangent * tangent
        error = abs(critical.value - float(exact))
        assert error < 2e-14
        assert abs(critical.denominator / float(true_d) - 1) < 1e-8
        critical_rows.append(dict(mean=mean, constant=constant, value=critical.value,
                                  decimal_90_reference=str(exact), error=error,
                                  conditioned_residual_indicator=critical.residual_error_indicator))
    shortcuts["tiny_duration_gradient_finite"] = True
    shortcuts["rare_1e160_logit_gradient"] = float(sparse.logit_gradient[1])
    shortcuts["critical_root_checks"] = critical_rows
    rejected = []
    for name, vv, ll, replacement in (
        ("root_uniqueness", v, logits, {"alpha": 5.}),
        ("global_comparison", v, logits, {"beta": .2}),
        ("declared_range", v, logits, {"value_bounds": (0., 2.)}),
        ("nonfinite", [0., math.nan], [0., 0.], {}),
        ("lost_probability_support", [0., 1.], [0., -10000.], {}),
        ("zero_duration", v, logits, {"duration": 0.}),
    ):
        try:
            categorical_step(vv, ll, **(settings | replacement))
        except ValueError:
            rejected.append(name)
        else:
            raise AssertionError(name)
    return shortcuts, rejected


def main(output):
    if output.exists():
        raise FileExistsError(output)
    started = time.perf_counter()
    rows, derivatives, invariants = checks()
    shortcuts, rejected = counterexamples()
    result = dict(schema="hepta.ndu.categorical-recursive.v1",
                  scope="Known finite categorical operators; no neural training or continuous-limit inference.",
                  source={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in (Path(__file__), Path(__file__).with_name("recursive.py"))},
                  root_cases=rows, derivative_checks=derivatives,
                  derivative_count=len(derivatives), invariant_checks=invariants,
                  maximum_independent_root_error=max(r["independent_root_error"] for r in rows),
                  maximum_derivative_error=max(r["error"] for r in derivatives),
                  shortcut_counterexamples=shortcuts, invalid_domains_rejected=rejected,
                  wall_seconds=time.perf_counter() - started,
                  numerical_scope="float64 roots and central differences; residual indicators are not rigorous floating-point enclosures")
    with output.open("x") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({k: result[k] for k in ("schema", "derivative_count", "invariant_checks",
                                           "maximum_independent_root_error", "maximum_derivative_error",
                                           "shortcut_counterexamples", "wall_seconds")}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    main(parser.parse_args().output)
