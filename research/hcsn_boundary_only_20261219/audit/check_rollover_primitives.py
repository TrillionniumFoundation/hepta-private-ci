"""Compare fixed-boundary first-passage formulas with independent quadrature."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import scipy
from scipy.integrate import quad
from scipy.special import log_ndtr


def first_passage_pair(log_margin, log_drift, volatility, discount, horizon):
    values = (log_margin, log_drift, volatility, discount, horizon)
    if not all(math.isfinite(value) for value in values):
        raise ValueError("Finite parameters required")
    if log_margin <= 0 or volatility <= 0 or discount <= 0 or horizon <= 0:
        raise ValueError("Positive margin, volatility, discount and horizon required")
    variance = volatility * volatility
    denominator = volatility * math.sqrt(horizon)
    tilted_drift = math.sqrt(log_drift * log_drift + 2 * discount * variance)
    probability = math.exp(log_ndtr((-log_margin - log_drift * horizon) / denominator))
    probability += math.exp(-2 * log_drift * log_margin / variance
                            + log_ndtr((-log_margin + log_drift * horizon) / denominator))
    discounted = math.exp((-log_drift - tilted_drift) * log_margin / variance
                          + log_ndtr((-log_margin + tilted_drift * horizon) / denominator))
    discounted += math.exp((-log_drift + tilted_drift) * log_margin / variance
                           + log_ndtr((-log_margin - tilted_drift * horizon) / denominator))
    return probability, discounted


def quadrature_pair(log_margin, log_drift, volatility, discount, horizon):
    def density(elapsed, discounted):
        if elapsed == 0:
            return 0.0
        exponent = -(log_margin + log_drift * elapsed) ** 2 / (2 * volatility ** 2 * elapsed)
        if discounted:
            exponent -= discount * elapsed
        return log_margin * math.exp(exponent) / (volatility * math.sqrt(2 * math.pi * elapsed ** 3))

    probability = quad(density, 0, horizon, args=(False,), epsabs=1e-12, epsrel=1e-11)
    discounted = quad(density, 0, horizon, args=(True,), epsabs=1e-12, epsrel=1e-11)
    return probability, discounted


def validate():
    records = []
    for log_drift in (-0.2, 0.0, 0.15):
        for log_margin in (0.03, 0.25, 0.8):
            for horizon in (0.2, 2.0, 12.0):
                parameters = (log_margin, log_drift, 0.35, 0.07, horizon)
                probability, discounted = first_passage_pair(*parameters)
                reference_probability, reference_discounted = quadrature_pair(*parameters)
                error = max(abs(probability - reference_probability[0]),
                            abs(discounted - reference_discounted[0]))
                if error > 2e-10 or not 0 <= discounted <= probability <= 1 + 1e-14:
                    raise AssertionError((parameters, error, probability, discounted))
                records.append({"log_margin": log_margin, "log_drift": log_drift,
                    "volatility": 0.35, "discount": 0.07, "horizon": horizon,
                    "probability": probability, "discounted": discounted,
                    "quadrature_probability": reference_probability,
                    "quadrature_discounted": reference_discounted, "max_error": error})
    return {"schema": "hcsn.rollover.fixed-boundary-numerical-check.v1", "cases": records,
        "case_count": len(records), "max_error": max(record["max_error"] for record in records),
        "tolerance": 2e-10, "scipy_version": scipy.__version__,
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "scope": "Finite numerical consistency check of fixed-boundary GBM first-passage formulas; not a proof, free-boundary solve, reset neural implementation, or speed benchmark."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    arguments = parser.parse_args()
    if arguments.output.exists():
        raise FileExistsError(arguments.output)
    result = validate()
    with arguments.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({key: result[key] for key in ("case_count", "max_error", "tolerance")}))


if __name__ == "__main__":
    main()
