"""Exact finite-grid checks of the bounded-value total-variation lemma."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import platform
import sys
import time


def moments(probability, values):
    mean = sum(p * x for p, x in zip(probability, values))
    variance = sum(p * (x - mean) ** 2 for p, x in zip(probability, values))
    return mean, variance


def require(condition, label):
    if not condition:
        raise ValueError("exact bound check failed: " + label)
    return 1


def run():
    started = time.perf_counter()
    denominator = 12
    laws = [tuple(Fraction(x, denominator) for x in (i, j, denominator - i - j))
            for i in range(denominator + 1) for j in range(denominator - i + 1)]
    profiles = [(Fraction(0), Fraction(1, 2), Fraction(1)),
                (Fraction(-2), Fraction(-1), Fraction(0)),
                (Fraction(-10), Fraction(-3), Fraction(-1))]
    comparisons = 0
    checks_executed = 0
    worst_mean = Fraction(0)
    worst_variance = Fraction(0)
    zero_distance = 0
    for values in profiles:
        width = max(values) - min(values)
        cached = [moments(p, values) for p in laws]
        for i, p in enumerate(laws):
            for j, q in enumerate(laws):
                eta = sum(abs(x - y) for x, y in zip(p, q)) / 2
                mean_error = abs(cached[i][0] - cached[j][0])
                variance_error = abs(cached[i][1] - cached[j][1])
                checks_executed += require(mean_error <= width * eta, "mean TV")
                checks_executed += require(variance_error <= width * width * eta, "variance TV")
                if eta:
                    worst_mean = max(worst_mean, mean_error / (width * eta))
                    worst_variance = max(worst_variance, variance_error / (width * width * eta))
                else:
                    checks_executed += require(mean_error == variance_error == 0, "zero TV")
                    zero_distance += 1
                comparisons += 1
    epsilon = Fraction(1, 2**54)
    p, q = (Fraction(1), Fraction(0)), (1 - epsilon, epsilon)
    values = (Fraction(0), Fraction(1))
    error = abs(moments(p, values)[1] - moments(q, values)[1])
    checks_executed += require(error == epsilon * (1 - epsilon), "sharpness identity")
    checks_executed += require(error > epsilon / 4, "invalid quarter coefficient")
    source = Path(__file__).resolve()
    return {
        "schema": "hepta.memory-utility-tv-lemma-check.v2",
        "all_passed": True,
        "python": platform.python_version(),
        "arithmetic": "fractions.Fraction; explicit checks use no floating tolerance",
        "checks_executed": checks_executed,
        "python_optimization_level": sys.flags.optimize,
        "python_debug": __debug__,
        "uses_assert_for_qualification": False,
        "grid_denominator": denominator,
        "probability_laws": len(laws),
        "value_profiles": [[str(x) for x in v] for v in profiles],
        "ordered_law_profile_comparisons": comparisons,
        "zero_distance_comparisons": zero_distance,
        "largest_mean_bound_ratio": str(worst_mean),
        "largest_variance_bound_ratio": str(worst_variance),
        "sharpness_epsilon": str(epsilon),
        "sharpness_variance_bound_ratio": str(error / epsilon),
        "invalid_quarter_constant_rejected": True,
        "elapsed_seconds": time.perf_counter() - started,
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "training_steps": 0,
        "ndu_solver_executions": 0,
        "policy_optimizations": 0,
        "scope": "Exact mean/variance TV checks, including zero probabilities; not independent tasks or a replacement for the conditional NDU proof.",
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
