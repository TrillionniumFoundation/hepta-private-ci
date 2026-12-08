"""Differentiate probability/CDF definitions independently of candidate formulas."""

import hashlib
import json
from pathlib import Path
import time

import mpmath as mp


PARAMETERS = ("x", "b", "mu", "sigma", "dt", "reset")
PIN = "8e4f65fd31236508d4772d2e274e0e44dc4edf2fcb42eaecf1a16ca67bf3edb3"


def exact(value):
    n, d = float.fromhex(value).as_integer_ratio()
    return mp.mpf(n) / d


def cdf(value):
    return mp.erfc(-value / mp.sqrt(2)) / 2


def masses(values):
    x, b, mu, sigma, dt, _ = values
    distance, scale = b - x, sigma * mp.sqrt(dt)
    first = cdf((mu * dt - distance) / scale)
    reflected = mp.exp(2 * mu * distance / sigma**2) * cdf((-mu * dt - distance) / scale)
    hit = first + reflected
    return hit, 1 - hit


def conditional_cdf(values, y):
    x, b, mu, sigma, dt, _ = values
    scale, mean, distance = sigma * mp.sqrt(dt), x + mu * dt, b - x
    killed_cdf = cdf((y - mean) / scale) - mp.exp(2 * mu * distance / sigma**2) * cdf((y - mean - 2 * distance) / scale)
    return killed_cdf / masses(values)[1]


def replaced(values, index, value):
    result = list(values)
    result[index] = value
    return result


def main():
    start = time.monotonic()
    script = Path(__file__).resolve()
    root = script.parents[2]
    source = root / "experiments/hepta_logmass_v1/inputs/HIGH_PRECISION_REFERENCE.json"
    raw = source.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == PIN
    reference = json.loads(raw)
    records, derivative_calls = [], 0
    with mp.workdps(400):
        tolerance = mp.mpf("1e-60")
        for row in reference["rows"]:
            point, expected = row["point"], row["reference"]
            values = tuple(exact(point["input_binary64_hex"][name]) for name in PARAMETERS)
            gaussian, uniform = exact(point["gaussian_binary64_hex"]), exact(point["uniform_binary64_hex"])
            x, b, mu, sigma, dt, reset = values
            y = x + mu * dt + sigma * mp.sqrt(dt) * gaussian
            bridge = mp.exp(-2 * (b - x) * max(b - y, 0) / (sigma**2 * dt))
            hit = uniform < bridge
            assert hit == row["expected_hit"]
            errors = {}
            for i, name in enumerate(PARAMETERS):
                def log_probability(value):
                    hit_mass, _ = masses(replaced(values, i, value))
                    return mp.log(hit_mass) if hit else mp.log1p(-hit_mass)

                score = mp.diff(log_probability, values[i])
                derivative_calls += 1
                if hit:
                    transport = mp.mpf(name == "reset")
                else:
                    # y is held fixed. Differentiate the conditional CDF itself,
                    # then divide by its y derivative: implicit quantile transport.
                    numerator = mp.diff(lambda value: conditional_cdf(replaced(values, i, value), y), values[i])
                    denominator = mp.diff(lambda endpoint: conditional_cdf(values, endpoint), y)
                    derivative_calls += 2
                    assert denominator > 0
                    transport = -numerator / denominator
                for group, actual in (("score", score), ("transport", transport)):
                    known = mp.mpf(expected[group][name])
                    if known == 0:
                        assert actual == 0, (point["point_id"], name, group, str(actual))
                        error = mp.mpf(0)
                    else:
                        error = abs(actual - known) / abs(known)
                        assert error < tolerance, (point["point_id"], name, group, str(error))
                    errors[group + "/" + name] = mp.nstr(error, 15)
            records.append({"point_id": point["point_id"], "event_hit": bool(hit),
                            "maximum_relative_difference": mp.nstr(max(mp.mpf(v) for v in errors.values()), 15),
                            "relative_differences": errors})
    assert len(records) == 72
    result = {"schema": "hepta.logmass-reference-independent-implicit-differentiation.v1",
              "status": "all_72_reference_points_passed",
              "reference_sha256": PIN,
              "verifier_sha256": hashlib.sha256(script.read_bytes()).hexdigest(),
              "candidate_kernel_or_analytic_reference_modules_imported": False,
              "precision_decimal_digits": 400,
              "comparison_relative_tolerance": "1e-60",
              "nonzero_gradient_absolute_floor": "0",
              "independent_derivative_evaluations": derivative_calls,
              "parameter_gradient_components_checked": 72 * 6 * 2,
              "torch_or_model_calls": 0, "optimizer_updates": 0,
              "random_draws": 0, "directed_rounding_certificate": False,
              "wall_seconds": time.monotonic() - start,
              "records": records}
    target = root / "audit/LOGMASS_REFERENCE_INDEPENDENT_ROOT_REVIEW.json"
    target.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"path": str(target), "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                      "status": result["status"], "derivative_calls": derivative_calls,
                      "wall_seconds": result["wall_seconds"]}))


if __name__ == "__main__":
    main()
