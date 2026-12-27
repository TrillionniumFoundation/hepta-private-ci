"""Exact finite checks of outward intervals and retained model-path lower bounds."""
from fractions import Fraction as F
import hashlib
import itertools
import json
import math
from pathlib import Path
import sys
import time

from interval_credit import Bounds, actual_step_lower_bound, bernoulli_interval, ceil_div, radius_units, value_gradient_box
from reference_model import Jet, value_path


def contains(interval, value, scale):
    assert F(interval[0], scale) <= value <= F(interval[1], scale), (interval, value)


def point_box(model, arithmetic):
    def enclose(value):
        return arithmetic.rational(value.numerator, value.denominator)
    return {"p0": [[enclose(p[0]) for p in row] for row in model["transition"]],
            "reward": [[enclose(v) for v in row] for row in model["reward"]],
            "terminal": list(map(enclose, model["terminal"])), "mu0": enclose(model["initial"][0])}


def model_from(parameters):
    p00, r01, t0, mu0 = parameters
    return {"transition": [[[p00, 1 - p00], [F(4, 5), F(1, 5)]],
                           [[F(13, 20), F(7, 20)], [F(7, 20), F(13, 20)]]],
            "reward": [[F(-1, 10), r01], [F(1, 20), F(-1, 5)]],
            "terminal": [t0, F(-1, 20)], "initial": [mu0, 1 - mu0]}


def main(destination):
    start = time.perf_counter()
    small = Bounds(3)
    intervals = [(lo, hi) for lo in range(-8, 9) for hi in range(lo, 9)]
    multiply_cases = 0
    for x, y in itertools.product(intervals, repeat=2):
        result = small.multiply(x, y)
        for a, b in itertools.product(x, y):
            assert result[0] * small.S <= a * b <= result[1] * small.S
        multiply_cases += 1
    values = [(-8, -3), (-3, 0), (-3, 5), (0, 8), (5, 8)]
    probabilities = [(lo, hi) for lo in range(9) for hi in range(lo, 9)]
    mix_cases = 0
    for p, x, y in itertools.product(probabilities, values, values):
        result = small.mix(p, x, y)
        for pp, xx, yy in itertools.product(p, x, y):
            numerator = pp * xx + (small.S - pp) * yy
            assert result[0] * small.S <= numerator <= result[1] * small.S
        mix_cases += 1
    assert small.multiply((-1, -1), (4, 4)) == (-1, 0)
    assert not 0 * small.S <= -1 * 4  # Toward-zero is invalid as the lower endpoint.
    arithmetic = Bounds()
    s = arithmetic.S
    parameter_ranges = [(F(1, 5), F(3, 10)), (F(1, 10), F(3, 20)),
                        (F(-1, 10), F(1, 10)), (F(2, 5), F(3, 5))]
    midpoint = tuple((lo + hi) / 2 for lo, hi in parameter_ranges)
    models = [model_from(p) for p in itertools.product(*parameter_ranges)] + [model_from(midpoint)]
    box = point_box(models[0], arithmetic)
    entries = [arithmetic.rational(lo.numerator, lo.denominator)[:1]
               + arithmetic.rational(hi.numerator, hi.denominator)[1:] for lo, hi in parameter_ranges]
    box["p0"][0][0], box["reward"][0][1], box["terminal"][0], box["mu0"] = entries
    paths = [([0, 0], [s // 10, -s // 20]),
             ([s // 5, -3 * s // 10], [21 * s // 100, -63 * s // 200]),
             ([9 * s // 10, -(9 * s // 10)], [89 * s // 100, -88 * s // 100])]
    path_cases, point_checks = 0, 0
    for horizon, gamma, (before, after) in itertools.product((1, 2, 3), (F(-3, 20), F(3, 20)), paths):
        bound = actual_step_lower_bound(box, before, after, horizon, gamma, arithmetic)
        rectangle = [(min(x, y), max(x, y)) for x, y in zip(before, after)]
        enclosure = value_gradient_box(box, rectangle, horizon, gamma, arithmetic)
        for model in models:
            old = value_path([F(x, s) for x in before], model, horizon, gamma)[0]
            new = value_path([F(x, s) for x in after], model, horizon, gamma)[0]
            assert new - old >= F(bound["gain_lower_numerator"], bound["gain_lower_denominator"])
            for t in (F(0), F(1, 2), F(1)):
                theta = [F(before[i], s) + t * F(after[i] - before[i], s) for i in range(2)]
                jets = [Jet(theta[i], [F(int(i == j)) for j in range(2)]) for i in range(2)]
                value = value_path(jets, model, horizon, gamma)[0]
                contains(enclosure["value"], value.value, s)
                for j in range(2):
                    contains(enclosure["gradient"][j], value.gradient[j], s)
                point_checks += 1
            path_cases += 1
    K, M, inverse_delta, L = 24 * 11, 327680, 20, 22
    exp_lower = sum(F(L ** k, math.factorial(k)) for k in range(81))
    assert exp_lower > 2 * K * M * inverse_delta
    for count in (0, 1, 2, 31, 8192, M):
        radius = radius_units(count, arithmetic, L)
        if count and radius < s:
            assert 2 * count * radius * radius >= L * s * s
        for successes in sorted({0, count // 2, count}):
            interval = bernoulli_interval(successes, count, arithmetic, L)
            if count:
                contains(interval, F(successes, count), s)
    true = {"transition": [[[F(1, 2), F(1, 2)]] * 2 for _ in range(2)],
            "reward": [[F(-1, 10), F(1, 10)], [F(0), F(0)]],
            "terminal": [F(0), F(0)], "initial": [F(1, 2), F(1, 2)]}
    misleading = {**true, "reward": [[F(1, 10), F(-1, 10)], [F(0), F(0)]]}
    before, after = [0, 0], [-s // 64, 0]
    misleading_bound = actual_step_lower_bound(point_box(misleading, arithmetic), before, after, 1, F(0), arithmetic)
    uncertainty = point_box(true, arithmetic)
    uncertainty["reward"][0] = [(-ceil_div(s, 10), ceil_div(s, 10))] * 2
    guarded = actual_step_lower_bound(uncertainty, before, after, 1, F(0), arithmetic)
    true_gain = value_path([F(x, s) for x in after], true, 1, F(0))[0] - value_path([F(0), F(0)], true, 1, F(0))[0]
    assert misleading_bound["gain_lower_numerator"] > 0 and true_gain < 0
    assert guarded["gain_lower_numerator"] < 0
    result = {"schema": "hepta.cell.interval-credit.exact.v1", "passed": True,
              "small_scale_multiply_intervals": multiply_cases, "small_scale_complementary_mix_intervals": mix_cases,
              "exact_model_path_cases": path_cases, "exact_dual_value_gradient_points": point_checks,
              "fixed_count_configuration": {"sequences": K, "max_visits_each": M, "delta": "1/20", "log_upper": L,
                                            "exponential_positive_series_terms": 81, "exact_union_bound_check": True},
              "negative_control": {"misleading_point_model_lower": misleading_bound["gain_lower_numerator"],
                                   "uncertainty_aware_lower": guarded["gain_lower_numerator"],
                                   "common_denominator": s * s, "true_gain": str(true_gain)},
              "elapsed_seconds": time.perf_counter() - start, "training_runs": 0, "native_calls": 0,
              "source_identities": {name: hashlib.sha256((Path(__file__).parent / name).read_bytes()).hexdigest()
                                    for name in ("interval_credit.py", "reference_model.py", "qualify.py")}}
    with destination.open("x") as out:
        json.dump(result, out, sort_keys=True, indent=2); out.write("\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
