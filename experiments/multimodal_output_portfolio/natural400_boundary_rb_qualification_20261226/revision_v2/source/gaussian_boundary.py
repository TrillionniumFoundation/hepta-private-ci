"""Ideal-Gaussian boundary derivatives, evaluated with ordinary F64 math.

The caller supplies admitted conditional quality/moment tables. This module
does not sample noise or generate a hard payload, and makes no outward claim.
"""
import math
from fractions import Fraction


def finite_float(value, label):
    if type(value) is not float or not math.isfinite(value):
        raise ValueError(label + " must be finite builtin F64")
    return value


class MathLedger:
    """Every primitive request/return is retained before a finite-value gate."""
    def __init__(self, store, parent_counts=None):
        self.store = store
        self.counts = {}
        if parent_counts is not None:
            parent_counts["math"] = self.counts
        self.scale = self.call("sqrt_density", math.sqrt, 2.0 * math.pi)

    def call(self, name, function, *arguments):
        self.store.check_time("math_entry:" + name)
        row = self.counts.setdefault(name, {"attempted": 0, "returned": 0, "failed": 0})
        row["attempted"] += 1
        self.store.event("math_request", name, arguments=arguments, ordinal=row["attempted"])
        try:
            value = function(*arguments)
        except BaseException as error:
            row["failed"] += 1
            self.store.event("math_exception", name, type=type(error).__name__, message=str(error))
            raise
        row["returned"] += 1
        self.store.event("math_return_before_gate", name, arguments=arguments, value=value,
                         ordinal=row["returned"])
        self.store.check_time("math_return_written:" + name)
        return finite_float(value, name)

    def density(self, z):
        finite_float(z, "standardized boundary")
        return self.call("density_exp", math.exp, -0.5 * z * z) / self.scale

    def moment(self, net_reward):
        finite_float(net_reward, "net reward")
        return self.call("moment_exp", math.exp, -4.0 * net_reward)


def score_columns(target_input, ledger):
    probabilities = target_input["probabilities_exact"]
    rows = target_input["rows"]
    fee = target_input["fee_exact"]
    if (type(probabilities) is not tuple or not probabilities
            or any(type(p) is not Fraction or p < 0 for p in probabilities)
            or sum(probabilities, Fraction()) != 1
            or type(rows) is not tuple or not rows or len(rows) > 65535
            or type(fee) is not Fraction or not 0 <= fee <= 1
            or target_input["eta_exact"] != Fraction(4)):
        raise ValueError("Exact admitted target law, fee, eta and finite score rows")
    quality, moment = [], []
    for row in rows:
        net = row["target_net_rewards_exact"]
        gross = row["gross_quality_mean_exact"]
        if (type(net) is not tuple or len(net) != len(probabilities)
                or any(type(value) is not Fraction or not 0 <= value + fee <= 1 for value in net)
                or type(gross) is not Fraction
                or gross != sum((p * (value + fee) for p, value in zip(probabilities, net)), Fraction())):
            raise ValueError("Target atoms and gross mean must agree before exponentiation")
        quality.append(float(gross))
        moment.append(ledger.call("score_fsum", math.fsum,
            tuple(float(p) * ledger.moment(float(net))
                  for p, net in zip(probabilities, row["target_net_rewards_exact"]))))
    return {"codes": tuple(row["code"] for row in rows),
            "quality": tuple(quality), "moment": tuple(moment),
            "fixed_fee": target_input["fee_exact"],
            "fixed_probabilities": probabilities,
            "ordinary_f64_approximation": True}


def conditional(thresholds, scores, mu, sigma, ledger, label):
    """Sum all supplied jumps. Full-grid completeness is a caller contract."""
    finite_float(mu, "mean")
    finite_float(sigma, "sigma")
    if sigma <= 0.0 or type(thresholds) is not tuple or not thresholds:
        raise ValueError("Positive fixed sigma and explicit nonempty thresholds")
    for value in thresholds:
        finite_float(value, "threshold")
    if any(a >= b for a, b in zip(thresholds, thresholds[1:])):
        raise ValueError("Strictly increasing boundaries")
    if type(scores) is not dict or set(scores) != {"quality", "moment"}:
        raise ValueError("Explicit two fixed scalar functions")
    for values in scores.values():
        if type(values) is not tuple or len(values) != len(thresholds) + 1:
            raise ValueError("One fixed score per quantizer bin")
        for value in values:
            finite_float(value, "fixed bin score")
    terms = []
    for i, threshold in enumerate(thresholds):
        z = (threshold - mu) / sigma
        density = ledger.density(z)
        terms.append({"threshold": threshold, "z": z, "density": density,
                      "quality_jump": scores["quality"][i + 1] - scores["quality"][i],
                      "moment_jump": scores["moment"][i + 1] - scores["moment"][i],
                      "quality_term": (scores["quality"][i + 1] - scores["quality"][i]) * density / sigma,
                      "moment_term": (scores["moment"][i + 1] - scores["moment"][i]) * density / sigma})
    return {"label": label, "mu": mu, "sigma": sigma, "thresholds": thresholds,
            "scores": scores, "terms": tuple(terms),
            "quality_bar": ledger.call("boundary_fsum", math.fsum,
                                       tuple(row["quality_term"] for row in terms)),
            "moment_bar": ledger.call("boundary_fsum", math.fsum,
                                      tuple(row["moment_term"] for row in terms)),
            "ordinary_f64_approximation": True,
            "completeness_of_supplied_boundaries_is_not_inferred": True}


def antithetic(plus, minus):
    """Each input is a complete conditional derivative over one other-noise background."""
    if (type(plus) is not dict or type(minus) is not dict
            or plus["mu"].hex() != minus["mu"].hex()
            or plus["sigma"].hex() != minus["sigma"].hex()):
        raise ValueError("Same fixed mean and sigma for both conditional backgrounds")
    return {"plus": plus, "minus": minus,
            "quality_bar": 0.5 * (plus["quality_bar"] + minus["quality_bar"]),
            "moment_bar": 0.5 * (plus["moment_bar"] + minus["moment_bar"]),
            "ordinary_f64_approximation": True,
            "not_a_claim_of_finite_mc_root_unbiasedness": True}
