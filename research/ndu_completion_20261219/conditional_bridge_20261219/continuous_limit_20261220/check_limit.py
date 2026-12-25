"""Exact Fourier checks for a declared scalar Bernoulli BSDE discretization."""
import argparse
import cmath
import hashlib
import json
import math
from pathlib import Path
import platform
import time


def step_multiplier(n, p, frequency, parameters):
    alpha, beta, drift, sigma, horizon = parameters
    h = horizon / n
    positive = math.sqrt((1 - p) / p)
    negative = -math.sqrt(p / (1 - p))
    correction = beta * math.sqrt(h * p * (1 - p))
    denominator = 1 - alpha * h
    weights = ((p + correction) / denominator, (1 - p - correction) / denominator)
    assert denominator > 0 and min(weights) >= 0
    phase = cmath.exp(1j * frequency * drift * h)
    multiplier = phase * sum(weight * cmath.exp(1j * frequency * sigma * math.sqrt(h) * event)
                             for weight, event in zip(weights, (positive, negative)))
    return multiplier, weights, (positive, negative), h


def binomial_value(n, p, frequency, parameters, x):
    _, weights, events, h = step_multiplier(n, p, frequency, parameters)
    _, _, drift, sigma, horizon = parameters
    total = 0.
    for plus_count in range(n + 1):
        position = x + drift * horizon + sigma * math.sqrt(h) * (
            plus_count * events[0] + (n - plus_count) * events[1])
        total += math.comb(n, plus_count) * weights[0] ** plus_count * weights[1] ** (n - plus_count) * math.sin(frequency * position)
    return total


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    directory = Path(__file__).resolve().parent
    protocol_path = directory / "PROTOCOL.json"
    protocol = json.loads(protocol_path.read_bytes())
    parameters = tuple(protocol["parameters"][name] for name in ("alpha", "beta", "drift", "sigma", "horizon"))
    alpha, beta, drift, sigma, horizon = parameters
    started = time.perf_counter()
    rows = []
    for p in protocol["probabilities"]:
        for frequency in protocol["frequencies"]:
            exact = cmath.exp(horizon * (alpha - .5 * frequency ** 2 * sigma ** 2 + 1j * frequency * (drift + beta * sigma)))
            previous = None
            levels = []
            for n in protocol["steps"]:
                multiplier, weights, events, h = step_multiplier(n, p, frequency, parameters)
                discrete = multiplier ** n
                error = abs(discrete - exact)
                rate = None if previous is None else math.log(previous / error, 2)
                levels.append({"steps": n, "h": h, "sup_norm_error": error, "observed_doubling_order": rate,
                               "positive_weight": weights[0], "negative_weight": weights[1]})
                previous = error
            comparisons = []
            for n in protocol["enumeration_steps"]:
                multiplier, _, _, _ = step_multiplier(n, p, frequency, parameters)
                for x in protocol["positions"]:
                    direct = binomial_value(n, p, frequency, parameters, x)
                    fourier = (cmath.exp(1j * frequency * x) * multiplier ** n).imag
                    comparisons.append(abs(direct - fourier))
            third_moment = (1 - 2 * p) / math.sqrt(p * (1 - p))
            leading = third_moment * (-.5 * beta * frequency ** 2 * sigma ** 2 - 1j * frequency ** 3 * sigma ** 3 / 6)
            assert max(comparisons) < 2e-12
            assert levels[-1]["sup_norm_error"] < levels[0]["sup_norm_error"]
            rows.append({"p": p, "frequency": frequency, "predicted_generic_order": 1. if p == .5 else .5,
                         "binary_third_moment": third_moment, "leading_sqrt_h_log_coefficient": [leading.real, leading.imag],
                         "binomial_vs_fourier_max_error": max(comparisons), "levels": levels})
    result = {"schema": "hepta.ndu.bernoulli-continuous-limit-check.v1", "passed": True,
              "scope": "Exact known fixed-policy scalar Fourier model; no model training, learned dynamics, multidimensional convergence, or timing comparison.",
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "protocol_sha256": hashlib.sha256(protocol_path.read_bytes()).hexdigest(),
              "python": platform.python_version(), "results": rows, "elapsed_seconds": time.perf_counter() - started}
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"passed": True, "cases": len(rows), "last_orders": [r["levels"][-1]["observed_doubling_order"] for r in rows],
                      "max_independent_value_error": max(r["binomial_vs_fourier_max_error"] for r in rows)}, indent=2))


if __name__ == "__main__":
    main()
