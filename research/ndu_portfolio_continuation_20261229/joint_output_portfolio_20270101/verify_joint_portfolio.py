"""Exact finite-law checks for the joint-output portfolio distinction."""
from fractions import Fraction as F
from math import isqrt
from pathlib import Path
import hashlib
import json
import time


def moments(probabilities, atoms):
    assert sum(probabilities) == 1
    mean = sum(p * y for p, y in zip(probabilities, atoms))
    variance = sum(p * (y - mean) ** 2 for p, y in zip(probabilities, atoms))
    return mean, variance


def paired(probabilities, rows, weights):
    columns = list(zip(*rows))
    means = [moments(probabilities, column)[0] for column in columns]
    covariance = [[sum(p * (row[i] - means[i]) * (row[j] - means[j])
                       for p, row in zip(probabilities, rows))
                   for j in range(len(weights))] for i in range(len(weights))]
    atoms = [sum(w * y for w, y in zip(weights, row)) for row in rows]
    direct = moments(probabilities, atoms)
    matrix = (sum(w * m for w, m in zip(weights, means)),
              sum(weights[i] * covariance[i][j] * weights[j]
                  for i in range(len(weights)) for j in range(len(weights))))
    assert direct == matrix
    return direct, means, covariance


def sqrt_bounds(value):
    scale = 2 ** 256
    n = isqrt(value.numerator * scale * scale // value.denominator)
    lo, hi = F(n, scale), F(n + 1, scale)
    assert lo * lo <= value <= hi * hi
    return lo, hi


def score_bounds(mean, variance):
    lo, hi = sqrt_bounds(1 + variance)
    return mean - hi + 1, mean - lo + 1


def serialize(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, (tuple, list)):
        return [serialize(x) for x in value]
    if isinstance(value, dict):
        return {key: serialize(x) for key, x in value.items()}
    return value


def main():
    started = time.monotonic()
    source = Path(__file__).read_bytes()
    checks = []
    fixtures = {}
    half = (F(1, 2), F(1, 2))
    rows_by_name = {
        "anticorrelated": (half, [(-1, 0), (0, -1)], F(0)),
        "correlated": (half, [(-1, -1), (0, 0)], F(1, 4)),
        "independent": ((F(1, 4),) * 4,
                        [(-1, -1), (-1, 0), (0, -1), (0, 0)], F(1, 8)),
    }
    for name, (probabilities, raw_rows, expected_variance) in rows_by_name.items():
        rows = [tuple(map(F, row)) for row in raw_rows]
        direct, means, covariance = paired(probabilities, rows, half)
        assert direct == (F(-1, 2), expected_variance)
        assert means == [F(-1, 2), F(-1, 2)]
        checks.append(name + ": direct paired law equals covariance quadratic")
        mixture_p = [p * alpha for alpha in half for p in probabilities]
        mixture_y = [row[action] for action in range(2) for row in rows]
        assert moments(mixture_p, mixture_y) == (F(-1, 2), F(1, 4))
        checks.append(name + ": random routing keeps original marginal risk")
        fixtures[name] = {"mean_variance": direct, "covariance": covariance,
                          "score_interval": score_bounds(*direct)}
    anti = fixtures["anticorrelated"]["score_interval"]
    indep = fixtures["independent"]["score_interval"]
    corr = fixtures["correlated"]["score_interval"]
    assert anti[0] > indep[1] > corr[1]
    assert indep[0] > corr[1]
    checks.append("strict score order distinguishes identical marginals with different coupling")
    for t in (F(0), F(1, 8), F(1, 3), F(1, 2), F(7, 8), F(1)):
        direct, _, _ = paired(half, [(F(-1), F(0)), (F(0), F(-1))], (t, 1 - t))
        assert direct == (F(-1, 2), (t - F(1, 2)) ** 2)
    checks.append("six rational weights satisfy the unique-midpoint variance formula")
    gain = (-F(1, 2) - corr[1], -F(1, 2) - corr[0])
    assert gain[0] > F(118, 1000) and gain[1] < F(119, 1000)
    checks.append("joint gain is strictly enclosed between 0.118 and 0.119")
    unequal_p = (F(1, 4), F(3, 4))
    unequal_rows = [(F(-1), F(0)), (F(0), F(-1))]
    pure, unequal_means, unequal_cov = paired(unequal_p, unequal_rows, (F(1), F(0)))
    midpoint, _, _ = paired(unequal_p, unequal_rows, half)
    assert pure == (F(-1, 4), F(3, 16))
    assert midpoint == (F(-1, 2), F(0))
    s_lo, _ = sqrt_bounds(F(19, 16))
    gradient_difference_lower = F(1, 2) - F(3, 8) / s_lo
    assert gradient_difference_lower > 0
    checks.append("unequal means: pure-first has strict outward KKT inequality")
    pure_score = score_bounds(*pure)
    midpoint_score = score_bounds(*midpoint)
    assert pure_score[0] > midpoint_score[1]
    assert pure_score[1] - midpoint_score[0] < F(1, 4)
    checks.append("unequal means: strict pure improvement is below midpoint global-gap upper bound")
    extra_joint_cost = F(1, 8)
    assert -F(1, 2) - extra_joint_cost < corr[0]
    checks.append("additional joint-delivery cost can reverse the unpriced diversification gain")
    report = {
        "schema": "hepta.joint-output-portfolio.exact-finite-checks.v1",
        "status": "passed", "checks": checks, "checks_count": len(checks),
        "paired_fixtures": fixtures,
        "joint_gain_interval": gain,
        "unequal_fixture": {"means": unequal_means, "covariance": unequal_cov,
                            "pure_score_interval": pure_score,
                            "midpoint_gap_upper": F(1, 4),
                            "pure_KKT_gradient_difference_lower": gradient_difference_lower},
        "arithmetic": "Fraction original rational fixtures and 256-bit integer-square-root bounds",
        "ndu_inverse_solves": 0, "model_calls": 0, "training_updates": 0,
        "owner_or_hia_calls": 0, "real_multimodal_quality_claimed": False,
        "source_sha256": hashlib.sha256(source).hexdigest(),
        "source_unchanged": source == Path(__file__).read_bytes(),
        "elapsed_seconds": time.monotonic() - started,
    }
    assert report["source_unchanged"]
    raw = (json.dumps(serialize(report), indent=2, sort_keys=True) + "\n").encode()
    output = Path(__file__).with_name("EXACT_FINITE_CHECKS.json")
    with output.open("xb") as stream:
        stream.write(raw)
    print(json.dumps({"status": "passed", "checks": len(checks),
                      "ndu_inverse_solves": 0, "model_calls": 0,
                      "output_bytes": len(raw), "output_sha256": hashlib.sha256(raw).hexdigest(),
                      "elapsed_seconds": report["elapsed_seconds"]}))


if __name__ == "__main__":
    main()
