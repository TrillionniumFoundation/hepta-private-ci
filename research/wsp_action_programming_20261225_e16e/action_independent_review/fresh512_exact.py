"""Exact, outcome-independent arithmetic for 256/512-world PMF audits.

Derived from the previously frozen independent CDF/variational verifier.
No original metrics, Actor, sampling, fitting, or NumPy imports are used.
"""
from collections import defaultdict
from fractions import Fraction
from functools import lru_cache
import hashlib
import math

METRIC_NAMES = ("mean", "pooled_CVaR95", "calls", "J", "F_eta", "eta_gap")


def require(condition, code):
    if not condition:
        raise ValueError(code)


@lru_cache(maxsize=32768)
def fraction(text):
    return Fraction(text)


def scalar(value):
    absolute = abs(value.numerator)
    numerator = absolute.to_bytes((absolute.bit_length() + 7) // 8, "big")
    denominator = value.denominator.to_bytes((value.denominator.bit_length() + 7) // 8, "big")
    encoding = (bytes([value < 0]) + len(numerator).to_bytes(8, "big") + numerator
                + len(denominator).to_bytes(8, "big") + denominator)
    return {"display": float(value), "exact_rational_identity_sha256": hashlib.sha256(encoding).hexdigest()}


def compare_scalar(value, reported):
    require(scalar(value)["exact_rational_identity_sha256"] == reported["exact_rational_identity_sha256"], "EXACT_SCALAR_HASH_MISMATCH")
    require(float(value) == reported["display"], "SCALAR_DISPLAY_MISMATCH")
    require(Fraction(reported["lower"]) <= value <= Fraction(reported["upper"]), "SCALAR_DISPLAY_ENCLOSURE_MISMATCH")
    if "exact" in reported:
        require(value == fraction(reported["exact"]), "SCALAR_RATIONAL_MISMATCH")


def parse_pmf(record):
    distribution = tuple((fraction(reward), fraction(probability)) for reward, probability in record["payoff"])
    require(distribution and len({reward for reward, probability in distribution}) == len(distribution), "PMF_ATOMS_NOT_UNIQUE")
    require(all(-3 <= reward <= 1 and probability > 0 for reward, probability in distribution), "PMF_SUPPORT_OR_MASS_RANGE")
    require(sum((probability for reward, probability in distribution), Fraction()) == 1, "LOCAL_MASS_NOT_ONE")
    mean = sum((reward * probability for reward, probability in distribution), Fraction())
    require(mean == fraction(record["mean"]), "LOCAL_MEAN_MISMATCH")
    calls, fees, completion = (fraction(record[field]) for field in ("calls", "fees", "completion"))
    require(1 <= calls <= 7 and 0 <= fees <= 2 and 0 <= completion <= 1, "LOCAL_EXPECTATION_RANGE")
    return distribution, {"mean": mean, "calls": calls, "fees": fees, "completion": completion}


def pooled_metrics(terms, calls, eta, world_count):
    """Full coalesced loss CDF, then t+20*E[(loss-t)+], with exact integers.

    Each term is a mass in one world. The probability denominator explicitly
    includes the number of worlds, which is 256 per domain or 512 combined.
    """
    require(world_count in (256, 512), "UNEXPECTED_COHORT_SIZE")
    probability_denominator, loss_denominator = 1, eta.denominator
    for reward, probability in terms:
        probability_denominator = math.lcm(probability_denominator, probability.denominator)
        loss_denominator = math.lcm(loss_denominator, reward.denominator)
    mixture_denominator = world_count * probability_denominator
    atoms = defaultdict(int)
    for reward, probability in terms:
        loss_units = -reward.numerator * (loss_denominator // reward.denominator)
        atoms[loss_units] += probability.numerator * (probability_denominator // probability.denominator)
    cumulative = 0
    threshold = None
    for loss_units, mass_units in sorted(atoms.items()):
        previous = cumulative
        cumulative += mass_units
        if threshold is None and 20 * cumulative >= 19 * mixture_denominator:
            threshold, below, tied = loss_units, previous, mass_units
    require(cumulative == mixture_denominator, "POOLED_MASS_NOT_ONE")
    require(threshold is not None, "CDF_QUANTILE_MISSING")
    require(20 * below < 19 * mixture_denominator <= 20 * (below + tied), "CDF_TIE_CONDITION_FAILURE")
    above = mixture_denominator - below - tied
    require(20 * above <= mixture_denominator <= 20 * (above + tied), "VARIATIONAL_SUBGRADIENT_FAILURE")
    denominator = mixture_denominator * loss_denominator
    quantile = Fraction(threshold, loss_denominator)
    excess = Fraction(sum(mass * max(loss - threshold, 0) for loss, mass in atoms.items()), denominator)
    risk = quantile + 20 * excess
    mean = -Fraction(sum(loss * mass for loss, mass in atoms.items()), denominator)
    eta_units = eta.numerator * (loss_denominator // eta.denominator)
    hinge = Fraction(sum(mass * max(loss - eta_units, 0) for loss, mass in atoms.items()), denominator)
    support = mean - 5 * hinge - calls / 100 - eta / 4
    objective = mean - risk / 4 - calls / 100
    require(1 <= calls <= 7 and objective >= support, "POOLED_CALLS_OR_ETA_GAP_FAILURE")
    values = dict(mean=mean, pooled_CVaR95=risk, calls=calls, J=objective, F_eta=support, eta_gap=objective - support)
    certificate = {"world_count": world_count, "distinct_loss_atoms": len(atoms), "mass_exactly_one": True,
                   "VaR95": scalar(quantile), "CDF_below": scalar(Fraction(below, mixture_denominator)),
                   "CDF_at": scalar(Fraction(below + tied, mixture_denominator)),
                   "atom_mass": scalar(Fraction(tied, mixture_denominator)), "positive_part_expectation": scalar(excess),
                   "full_CDF_and_atom_tie_conditions_pass": True}
    return values, certificate


def budget(values, baseline):
    return {"mean": values["mean"] >= baseline["mean"], "risk": values["pooled_CVaR95"] <= baseline["pooled_CVaR95"],
            "calls": values["calls"] <= baseline["calls"], "NDU_strict": values["J"] > baseline["J"]}
