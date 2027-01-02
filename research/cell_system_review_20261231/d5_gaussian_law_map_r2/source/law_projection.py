"""Exact conditional law/projection bounds, never a floating filter or native call."""
from fractions import Fraction as F
import hashlib
import json
import re
import struct

U = F(1, 1 << 53)
ONE = F(1)
Q = 1 << 24
RULE_PINS = (
    (852046, "b675c739c9b95aebdd95a0c9de1eb70aadb0e6a4d616154942ebcd5ca92ab5b1", "upper"),
    (848561, "961d9cce0831c2d17d35d167fc96a93769e598daf0059d1cb741a4aa4089a6d1", "lower"),
)
SOURCE_BITS = 32768
ARITHMETIC_BITS = 131072
BOUND_BITS = 128


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def bounded(q, bits=ARITHMETIC_BITS):
    need(type(q) is F and max(abs(q.numerator).bit_length(), q.denominator.bit_length()) <= bits,
         "rational bit budget")
    return q


def unique(pairs):
    out = {}
    for key, value in pairs:
        need(key not in out, "duplicate JSON key")
        out[key] = value
    return out


def degree_guard(t, *, future=0, p_power=0, h_power=0):
    need(type(t) is int and 0 <= t <= 64 and
         all(type(k) is int and 0 <= k <= 2 for k in (future, p_power, h_power)),
         "bounded requested functional")
    end = t + future
    degrees = (end + p_power, max(0, end - 1) + 1 + h_power)
    need(max(degrees) <= 65, "degree exceeds 33-node exactness")
    return end, degrees


def path_factors(p, h, end, p_power=0, h_power=0):
    lo = p["wl"] * h["wl"] * p["cl"] ** (end + p_power) * h["cl"] ** (max(0, end - 1) + h_power)
    hi = p["wu"] * h["wu"] * p["cu"] ** (end + p_power) * h["cu"] ** (max(0, end - 1) + h_power)
    return bounded(lo), bounded(hi)


def conditional_factors(p, h, t, *, future=0, p_power=0, h_power=0):
    """Named monomials/sign/words only; no arbitrary parameter subsets or cancellations."""
    end, degrees = degree_guard(t, future=future, p_power=p_power, h_power=h_power)
    nl, nu = path_factors(p, h, end, p_power, h_power)
    dl, du = path_factors(p, h, t)
    return bounded(nl / du), bounded(nu / dl), degrees


def ratio_record(lo, hi):
    need(0 < lo <= hi, "positive ratio interval")
    return dict(lower=qhex(floor_dyadic(lo)), upper=qhex(ceil_dyadic(hi)),
                relative_error_upper=qhex(ceil_dyadic(max(F(), 1 - lo, hi - 1))))


def machine_factors(t):
    need(type(t) is int and 0 <= t <= 64, "native horizon")
    def pair(a, b):
        return bounded((1 - U) ** a / (1 + U) ** b), bounded((1 + U) ** a / (1 - U) ** b)
    if t == 0:
        return dict(posterior=pair(2, 12), cumulative=(ONE, ONE), before_forecast=(ONE, ONE))
    return dict(posterior=pair(7 * t + 12, 7 * t + 23),
                cumulative=pair(7 * t + 11, 13),
                before_forecast=pair(16, 12) if t == 1 else pair(7 * t + 22, 7 * t + 16))


def projection_record(p, h, t, *, actual_weight_sum=None):
    degree_guard(t)
    pl, pu = path_factors(p, h, t)
    wlo, whi = path_factors(p, h, 0)
    # Universal mode keeps W in its proven interval; specific mode uses exact W.
    if actual_weight_sum is not None:
        need(type(actual_weight_sum) is F and 0 < actual_weight_sum, "exact raw prior sum")
        wlo = whi = actual_weight_sum
    evidence = (bounded(pl / whi), bounded(pu / wlo))
    if t == 0:
        evidence = (ONE, ONE)
    posterior = conditional_factors(p, h, t)[:2]
    functions = {}
    for name, pp, hp, future in (("terminal_sign_posterior", 0, 0, 0), ("mean_p", 1, 0, 0),
                                 ("mean_h", 0, 1, 0), ("cross_p_h", 1, 1, 0),
                                 ("next_forecast", 0, 0, 1)):
        lo, hi, degrees = conditional_factors(p, h, t, future=future, p_power=pp, h_power=hp)
        functions[name] = dict(ratio_record(lo, hi), numerator_degrees=list(degrees))
    errors = {}
    for name in ("mean_p", "mean_h", "cross_p_h"):
        errors[name] = F(int(functions[name]["relative_error_upper"][0], 16),
                         int(functions[name]["relative_error_upper"][1], 16))
    ep, eh, ec = (errors[k] for k in ("mean_p", "mean_h", "cross_p_h"))
    mf = machine_factors(t)
    native_cumulative = (bounded(evidence[0] * mf["cumulative"][0]),
                         bounded(evidence[1] * mf["cumulative"][1]))
    native_selected = (bounded(posterior[0] * mf["posterior"][0]),
                       bounded(posterior[1] * mf["posterior"][1]))
    if t == 0:
        native_forecast = (ONE, ONE)
    else:
        fl, fu, _ = conditional_factors(p, h, t - 1, future=1)
        native_forecast = (bounded(fl * mf["before_forecast"][0]),
                           bounded(fu * mf["before_forecast"][1]))
    return {
        "t": t, "raw_prior_sum_interval": [qhex(wlo), qhex(whi)],
        "exact_grid_evidence": ratio_record(*evidence),
        "exact_grid_positive_functionals": functions,
        "exact_grid_covariance_absolute_error_upper": qhex(ceil_dyadic(ec + ep + eh + ep * eh)),
        "conditional_source_RNE": {
            "stored_terminal_sign_mass_exact_sum": ratio_record(*native_selected),
            "continuous_comparison_subset": "one terminal sign across all p/h nodes; not arbitrary parameter/grid subsets",
            "external_RNE_cumulative_evidence": ratio_record(*native_cumulative),
            "offset136_before_most_recent_observation": ratio_record(*native_forecast),
            "finite_grid_state_relative_and_L1": ratio_record(*mf["posterior"]),
            "includes_host_readout_rounding": False,
            "native_executed_here": False,
            "assumes_source_RNE_and_verified_positive_domain": True,
        },
        "next_forecast_after_t_is_not_offset136_at_t": True,
        "native_65th_step_available": False,
        "continuous_parameter_TV_claim": False,
    }



def strict_json(raw, limit=1048576):
    need(type(raw) is bytes and len(raw) <= limit, "bounded JSON bytes")
    def integer(s):
        need(len(s) <= 32, "bounded JSON integer")
        return int(s)
    def constant(s):
        raise ValueError("nonfinite JSON constant")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique,
                      parse_int=integer, parse_constant=constant)


def from_qhex(pair):
    need(type(pair) is list and len(pair) == 2, "qhex pair")
    for text in pair:
        need(type(text) is str and len(text) <= SOURCE_BITS // 4 + 1 and
             re.fullmatch(r"-?(?:0|[1-9a-f][0-9a-f]*)", text), "bounded canonical hex")
    n, d = (int(x, 16) for x in pair)
    need(d > 0, "positive rational denominator")
    q = bounded(F(n, d), SOURCE_BITS)
    need(qhex(q) == pair, "reduced canonical rational")
    return q


def qhex(q):
    bounded(q)
    return [format(q.numerator, "x"), format(q.denominator, "x")]


def floor_dyadic(q, bits=BOUND_BITS):
    bounded(q)
    scale = 1 << bits
    return F(q.numerator * scale // q.denominator, scale)


def ceil_dyadic(q, bits=BOUND_BITS):
    bounded(q)
    scale = 1 << bits
    return F(-((-q.numerator * scale) // q.denominator), scale)


def bits_value(bits):
    need(type(bits) is int and 0 <= bits < 1 << 64, "u64")
    e, m = (bits >> 52) & 2047, bits & ((1 << 52) - 1)
    need(bits >> 63 == 0 and 1 <= e <= 2046, "positive normal")
    shift = e - 1075
    return F((1 << 52) + m) * (F(1 << shift) if shift >= 0 else F(1, 1 << -shift))


def hex_word(text):
    need(type(text) is str and len(text) <= 32, "bounded float hex")
    value = float.fromhex(text)
    need(value.hex() == text, "canonical binary64 spelling")
    word = struct.unpack("<Q", struct.pack("<d", value))[0]
    bits_value(word)
    return word


def load_rule(raw, axis):
    need(type(axis) is int and axis in (0, 1), "p/h axis")
    size, digest, side = RULE_PINS[axis]
    need(type(raw) is bytes and len(raw) == size and hashlib.sha256(raw).hexdigest() == digest,
         "original rule bytes")
    obj = strict_json(raw)
    need(obj["config"] == dict(alpha=1, beta=1, nodes=33, root_bits=256, side=side),
         "fixed uniform Gaussian rule")
    need(obj["schema"] == "hepta.truncated-beta-gaussian.interval-candidate.r0",
         "original certificate schema")
    need(all(obj[k] is False for k in
             ("authority_granted", "f64_filter_qualified", "float_weights_renormalized")),
         "original rule scope")
    need(from_qhex(obj["moments"][0]) == 1 and
         from_qhex(obj["moments"][1]) == (F(3, 4) if axis == 0 else F(1, 4)),
         "normalized uniform measure")
    need(type(obj["nodes"]) is list and len(obj["nodes"]) == 33, "33 original nodes")
    lower, upper = (F(1, 2), ONE) if axis == 0 else (F(), F(1, 2))
    rows, previous = [], lower
    for ordinal, row in enumerate(obj["nodes"], 1):
        need(type(row["ordinal"]) is int and row["ordinal"] == ordinal, "ordered node ordinal")
        lo, hi = (from_qhex(x) for x in row["root"])
        wl, wh = (from_qhex(x) for x in row["weight"])
        xw, ww = hex_word(row["f64_node_hex"]), hex_word(row["f64_weight_hex"])
        x, w = bits_value(xw), bits_value(ww)
        need(previous < lo <= hi < upper and lower < x < upper and 0 < wl <= wh,
             "positive disjoint original enclosures")
        previous = hi
        rows.append((lo, hi, wl, wh, x, w, xw, ww))
    return tuple(rows)


def density(lam, h):
    return 2 * (1 - lam) + 4 * (2 * lam - 1) * h


def axis_bounds(rows, *, lam=None, actual_weights=None, universal_h=False):
    """Exact grid uses true complements. Stored RN complements are a later layer."""
    need(len(rows) == 33 and not (universal_h and lam is not None), "axis mode")
    lo_c = lo_w = ONE
    hi_c = hi_w = ONE
    for i, (lo, hi, wl, wh, x, original_w, _xw, _ww) in enumerate(rows):
        lo_c = min(lo_c, bounded(x / hi), bounded((1 - x) / (1 - lo)))
        hi_c = max(hi_c, bounded(x / lo), bounded((1 - x) / (1 - hi)))
        if universal_h:
            # Positive fractional-linear functions of lambda have endpoint extrema.
            ratios = [bounded(original_w * density(l, x) / (w * density(l, endpoint)))
                      for l in (F(1, 4), F(3, 4))
                      for endpoint in (lo, hi) for w in (wl, wh)]
            lo_w = min(lo_w, bounded(min(ratios) * (1 - U)))
            hi_w = max(hi_w, bounded(max(ratios) * (1 + U)))
        elif lam is not None:
            need(actual_weights is not None and len(actual_weights) == 33, "actual new weights")
            gl, gh = sorted((density(lam, lo), density(lam, hi)))
            need(gl > 0, "positive tilted density")
            lo_w = min(lo_w, bounded(actual_weights[i] / (wh * gh)))
            hi_w = max(hi_w, bounded(actual_weights[i] / (wl * gl)))
        else:
            lo_w = min(lo_w, bounded(original_w / wh))
            hi_w = max(hi_w, bounded(original_w / wl))
    out = dict(cl=floor_dyadic(lo_c), cu=ceil_dyadic(hi_c),
               wl=floor_dyadic(lo_w), wu=ceil_dyadic(hi_w))
    need(0 < min(out.values()) and out["cl"] <= 1 <= out["cu"] < 2 and
         out["wl"] <= 1 <= out["wu"] < 2, "outward positive factors")
    return out
