"""Independent Gaussian-CDF partition expectation; no density formula imports."""
import math
from fractions import Fraction as F


class CdfReference:
    def __init__(self, ledger):
        self.ledger = ledger
        self.root_two = ledger.call("sqrt_cdf", math.sqrt, 2.0)

    def partition(self, thresholds, scores, mu, sigma, label):
        if (type(mu) is not float or type(sigma) is not float
                or not math.isfinite(mu) or not math.isfinite(sigma) or sigma <= 0
                or type(thresholds) is not tuple or not thresholds
                or any(type(x) is not float or not math.isfinite(x) for x in thresholds)
                or any(a >= b for a, b in zip(thresholds, thresholds[1:]))
                or set(scores) != {"quality", "moment"}
                or any(type(values) is not tuple or len(values) != len(thresholds) + 1
                       or any(type(x) is not float or not math.isfinite(x) for x in values)
                       for values in scores.values())):
            raise ValueError("Fixed explicit finite CDF partition")
        cumulative = tuple(0.5 * self.ledger.call(
            "cdf_erfc", math.erfc, -(threshold - mu) / (sigma * self.root_two))
                           for threshold in thresholds)
        cuts = (0.0,) + cumulative + (1.0,)
        masses = tuple(b - a for a, b in zip(cuts, cuts[1:]))
        return {"label": label, "mu": mu, "sigma": sigma,
                "thresholds": thresholds, "cumulative": cumulative,
                "masses": masses, "mass_sum": self.ledger.call("cdf_mass_fsum", math.fsum, masses),
                "quality": self.ledger.call("cdf_value_fsum", math.fsum,
                    tuple(value * mass for value, mass in zip(scores["quality"], masses))),
                "moment": self.ledger.call("cdf_value_fsum", math.fsum,
                    tuple(value * mass for value, mass in zip(scores["moment"], masses))),
                "ordinary_f64_approximation": True}

    def mixture(self, backgrounds, mu, sigma, label):
        rows = tuple(self.partition(thresholds, scores, mu, sigma, label + ":" + str(i))
                     for i, (thresholds, scores) in enumerate(backgrounds))
        if len(rows) not in (1, 2):
            raise ValueError("Declared single or antithetic pair only")
        return {"label": label, "mu": mu, "sigma": sigma, "backgrounds": rows,
                "quality": self.ledger.call("cdf_mixture_fsum", math.fsum,
                                           tuple(row["quality"] for row in rows)) / len(rows),
                "moment": self.ledger.call("cdf_mixture_fsum", math.fsum,
                                          tuple(row["moment"] for row in rows)) / len(rows),
                "fixed_equal_background_weights": True}


def independent_scores(reference_rows, probabilities, fee, ledger):
    """Build fixed bin values from full-output oracle qualities, independently of source nets."""
    quality, moment = [], []
    codes = tuple(row["code"] for row in reference_rows[0])
    for column in range(len(codes)):
        gross = tuple(rows[column]["gross_quality"] for rows in reference_rows)
        quality.append(float(sum((p * g for p, g in zip(probabilities, gross)), F())))
        moment.append(ledger.call("reference_score_fsum", math.fsum,
            tuple(float(p) * ledger.call("reference_moment_exp", math.exp, -4.0 * float(g - fee))
                  for p, g in zip(probabilities, gross))))
    return {"codes": codes, "quality": tuple(quality), "moment": tuple(moment),
            "constructed_from_full_output_reference": True}
