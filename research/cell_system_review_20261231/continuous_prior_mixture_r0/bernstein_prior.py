"""Four-component continuous prior reference on the original PRED rectangle."""
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path
import hashlib
import importlib.util
import sys

DEPENDENCY = Path(__file__).resolve().parent.parent / "pred_horizon_reprojection_r0" / "exact_count_history.py"


def load_count_reference(expected_sha):
    if hashlib.sha256(DEPENDENCY.read_bytes()).hexdigest() != expected_sha:
        raise RuntimeError("frozen exact-count source changed")
    spec = importlib.util.spec_from_file_location("frozen_bernstein_count_reference", DEPENDENCY)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


# The protocol independently pins this dependency before any experiment.
count = None
COMPONENTS = ((0, 0), (0, 1), (1, 0), (1, 1))
MOMENTS = ("sign", "p", "h", "ph", "p_sign", "h_sign", "ph_sign")


def initialize(expected_sha):
    global count
    if count is not None:
        raise ValueError("one immutable reference initialization required")
    count = load_count_reference(expected_sha)


def validate_weights(weights):
    if (type(weights) is not tuple or len(weights) != 4
            or any(type(w) is not F or w <= 0 for w in weights)
            or sum(weights) != 1):
        raise ValueError("four positive normalized exact mixture weights required")


def density(weights, p, h):
    validate_weights(weights)
    if type(p) is not F or type(h) is not F or not F(1, 2) <= p <= 1 or not 0 <= h <= F(1, 2):
        raise ValueError("exact coordinates in the original rectangle required")
    u, v = 2 * p - 1, 2 * h
    return sum(w * 4 * (u if a else 1 - u) * (v if b else 1 - v)
               for w, (a, b) in zip(weights, COMPONENTS))


@lru_cache(maxsize=4096)
def component_integral(successes, failures, upper, side):
    if count is None or type(side) is not int or side not in (0, 1):
        raise ValueError("initialized reference and binary basis side required")
    if upper:
        if side == 0:
            return 4 * count.integral(successes, failures + 1, True)
        return 4 * count.integral(successes + 1, failures, True) - 2 * count.integral(successes, failures, True)
    if side == 0:
        return 2 * count.integral(successes, failures, False) - 4 * count.integral(successes + 1, failures, False)
    return 4 * count.integral(successes + 1, failures, False)


def component_statistics(state):
    state.validate_structure()
    if state.cursor > 6:
        raise ValueError("finite reference is qualified only through six observations")
    t, transitions = state.cursor, max(0, state.cursor - 1)
    result = []
    for a, b in COMPONENTS:
        totals = {key: F() for key in ("evidence",) + MOMENTS}
        for sign, switches, correct, multiplicity in state.rows:
            p0 = component_integral(correct, t - correct, True, a)
            p1 = component_integral(correct + 1, t - correct, True, a)
            h0 = component_integral(switches, transitions - switches, False, b)
            h1 = component_integral(switches + 1, transitions - switches, False, b)
            factor = F(multiplicity, 2)
            z, pm, hm, ph = factor * p0 * h0, factor * p1 * h0, factor * p0 * h1, factor * p1 * h1
            totals["evidence"] += z
            for key, value in zip(MOMENTS, (sign * z, pm, hm, ph, sign * pm, sign * hm, sign * ph)):
                totals[key] += value
        result.append(totals)
    return tuple(result)


def evaluate_components(components, weights, cursor):
    validate_weights(weights)
    evidence = sum(w * component["evidence"] for w, component in zip(weights, components))
    if evidence <= 0:
        raise ValueError("positive evidence required")
    out = {key: sum(w * component[key] for w, component in zip(weights, components)) / evidence
           for key in MOMENTS}
    out["evidence"] = evidence
    out["component_posterior"] = tuple(w * c["evidence"] / evidence for w, c in zip(weights, components))
    out["posterior_plus"] = (1 + out["sign"]) / 2
    out["forecast_plus"] = F(1, 2) + out["p_sign"] - out["sign"] / 2
    if cursor:
        out["forecast_plus"] += out["h_sign"] - 2 * out["ph_sign"]
    return out


def score(before, after):
    return tuple(a - b for a, b in zip(before["component_posterior"], after["component_posterior"]))
