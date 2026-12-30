"""Boxed count/NDU proposals from a hash-bound, already computed v1 result.

No new renewal oracle is called. Preparation reuses eight saved cumulative
F/Fa/Fb enclosures and performs one outward square root per base. The box
minimum is for the interval-midpoint linear constraint in continuous
parameters; the actual Q32 increment is independently bounded afterward.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
from pathlib import Path
from types import MappingProxyType

from ..drift_weight_program_20261230.interval import (
    Interval, new_counters as interval_counters, point, sqrt,
)


SOURCE_SHA256 = "2ad37c5dd93cb7ca0f72f87280f3ca1840a4041339cbffdc72d481a98626f057"
SOURCE_SCHEMA = "hepta.hcsn.drift-weight-program-result.v1"
SCHEMA = "hepta.hcsn.boxed-ndu-weight-program.v1"
BASES = (Fraction(0), Fraction(-1, 4))
TARGETS = {"count": (Fraction(-1, 100), Fraction(1, 100), Fraction(-1, 40), Fraction(1, 40)),
           "ndu_F": (Fraction(1, 1000), Fraction(1, 400))}
EXTRA_COUNTERS = (
    "source_load_attempts", "source_load_completed", "source_hash_attempts", "source_hash_completed",
    "source_parse_attempts", "source_parse_completed", "prepare_attempts", "prepare_completed",
    "source_terms_consumed", "program_attempts", "program_completed",
    "box_solve_attempts", "box_solve_completed", "nominal_feasible", "nominal_infeasible",
    "accepted", "rejected", "no_change", "input_rejected",
)


def new_counters():
    counts = interval_counters()
    counts.update(dict.fromkeys(EXTRA_COUNTERS, 0))
    return counts


def _enter(counters, entry):
    work = new_counters() if counters is None else counters
    if type(work) is not dict or set(work) != set(new_counters()):
        raise TypeError("counters must be a new_counters() dictionary")
    if any(type(value) is not int or value < 0 for value in work.values()):
        raise ValueError("counter values must be nonnegative integers")
    work[entry + "_attempts"] += 1
    return work


def _fraction(value):
    if type(value) is not dict or set(value) != {"numerator", "denominator"}:
        raise ValueError("invalid saved rational layout")
    if any(type(value[key]) is not str for key in value):
        raise TypeError("saved rational components must be strings")
    numerator, denominator = int(value["numerator"]), int(value["denominator"])
    if denominator <= 0:
        raise ValueError("saved rational denominator must be positive")
    result = Fraction(numerator, denominator)
    if str(result.numerator) != value["numerator"] or str(result.denominator) != value["denominator"]:
        raise ValueError("saved rational is not canonical")
    return result


def _interval(value):
    low, high = _fraction(value["lo"]), _fraction(value["hi"])
    result = Interval(low, high)
    if result.lo != low or result.hi != high:
        raise ValueError("v1 endpoint is not on the frozen Q192 grid")
    return result


def _freeze(value):
    if isinstance(value, Mapping):
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if isinstance(value, (tuple, list)):
        return tuple(_freeze(item) for item in value)
    return value


def serial(value):
    if type(value) is Fraction:
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if isinstance(value, Interval):
        return {"lo": serial(value.lo), "hi": serial(value.hi)}
    if isinstance(value, (Source, Prepared)):
        return value.record()
    if isinstance(value, Mapping):
        return {key: serial(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [serial(item) for item in value]
    return value


@dataclass(frozen=True, slots=True)
class Source:
    source_sha256: str
    raw_bytes: bytes

    def record(self):
        return {"source_sha256": self.source_sha256, "bytes": len(self.raw_bytes),
                "schema": SOURCE_SCHEMA}


@dataclass(frozen=True, slots=True)
class Prepared:
    a: Fraction
    source_sha256: str
    readouts: Mapping
    statistics: Mapping

    def record(self):
        return {"a": serial(self.a), "source_sha256": self.source_sha256,
                "readouts": serial(self.readouts), "statistics": serial(self.statistics)}


def _bound_source(raw, work):
    if type(raw) is not bytes:
        raise TypeError("source content must be immutable bytes")
    work["source_hash_attempts"] += 1
    actual = hashlib.sha256(raw).hexdigest()
    work["source_hash_completed"] += 1
    if actual != SOURCE_SHA256:
        raise ValueError("source SHA256 differs from the frozen v1 result")
    work["source_parse_attempts"] += 1
    result = json.loads(raw)
    work["source_parse_completed"] += 1
    if (result.get("schema") != SOURCE_SCHEMA or result.get("all_passed") is not True
            or result.get("run_completed") is not True or result.get("failures") != []
            or [f["family"] for f in result["families"]] != ["neutral", "constant_negative"]):
        raise ValueError("source is not the completed frozen v1 strict result")
    return result


def load_source(path, *, counters=None):
    """Read/hash/parse the fixed v1 bytes. Does not evaluate any model."""
    work = _enter(counters, "source_load")
    try:
        if not isinstance(path, (str, Path)):
            raise TypeError("source path must be str or Path")
        raw = Path(path).read_bytes()
        _bound_source(raw, work)
    except (TypeError, ValueError):
        work["input_rejected"] += 1
        raise
    work["source_load_completed"] += 1
    return Source(SOURCE_SHA256, raw)


def _base_parameter(a):
    if type(a) is not Fraction:
        raise TypeError("a must be an exact Fraction")
    if a not in BASES:
        raise ValueError("only a=0 or -1/4 with b=0 is supported")


def prepare(a, source, *, counters=None):
    """Prepare both readouts once; one counted outward sqrt, no new oracle.

    Source bytes are rehashed/reparsed, so numeric inputs come from the bound
    artifact rather than a caller-provided interval dictionary. Prepared is
    internal frozen data, not an authentication mechanism for hostile Python.
    """
    work = _enter(counters, "prepare")
    try:
        _base_parameter(a)
        if type(source) is not Source or source.source_sha256 != SOURCE_SHA256:
            raise ValueError("prepare requires the frozen Source from load_source")
        saved = _bound_source(source.raw_bytes, work)
    except (TypeError, ValueError):
        work["input_rejected"] += 1
        raise
    family = saved["families"][BASES.index(a)]
    oracle = family["oracle"]
    if _fraction(family["a"]) != a or _fraction(oracle["a"]) != a:
        raise ArithmeticError("saved source base identity mismatch")
    if len(oracle["terms"]) != 8:
        raise ArithmeticError("exactly eight cumulative event terms are required")
    M = point(Fraction(0))
    S2 = point(Fraction(0))
    Mj = {key: point(Fraction(0)) for key in ("a", "b")}
    S2j = {key: point(Fraction(0)) for key in ("a", "b")}
    for n, term in enumerate(oracle["terms"], 1):
        if term["n"] != n:
            raise ArithmeticError("saved cumulative event order mismatch")
        F, Fa, Fb = (_interval(term[key]) for key in ("F", "Fa", "Fb"))
        M, S2 = M + F, S2 + (2 * n - 1) * F
        for key, tangent in (("a", Fa), ("b", Fb)):
            Mj[key] = Mj[key] + tangent
            S2j[key] = S2j[key] + (2 * n - 1) * tangent
        work["source_terms_consumed"] += 1
    for calculated, key in ((M, "M"), (Mj["a"], "Ma"), (Mj["b"], "Mb")):
        expected = _interval(oracle[key])
        if calculated.lo != expected.lo or calculated.hi != expected.hi:
            raise ArithmeticError("saved cumulative sum mismatch: " + key)
    m, v = M / 8, (S2 - M.square()) / 64
    mj = {key: Mj[key] / 8 for key in ("a", "b")}
    vj = {key: (S2j[key] - 2 * M * Mj[key]) / 64 for key in ("a", "b")}
    if (1 + v).lo <= 0:
        raise ArithmeticError("variance enclosure cannot support a positive denominator")
    root = sqrt(1 + v, counters=work)
    F_value = m - Fraction(1, 10) * (root - 1)
    F_gradient = {key: mj[key] - vj[key] / (20 * root) for key in ("a", "b")}
    count_curvature = _interval(oracle["curvature"])
    F_curvature = Fraction(21, 160) * count_curvature + Fraction(1, 360)
    design = {"lambda": Fraction(1, 10), "kappa": Fraction(51, 50),
              "epsilon": Fraction(1, 200), "interpretation": "exact rational design values"}
    statistics = _freeze({"base_a": a, "source_sha256": SOURCE_SHA256,
        "M": M, "S2": S2, "m": m, "v": v, "F": F_value,
        "M_gradient": Mj, "S2_gradient": S2j, "m_gradient": mj,
        "v_gradient": vj, "F_gradient": F_gradient, "sqrt_1_plus_v": root,
        "design_profile": design, "count_curvature": count_curvature,
        "ndu_F_curvature": F_curvature, "payoff": "Y=N_T/8", "event_terms": 8,
        "variance_operation": "direct outward interval expression; no clipping",
        "fixed_model": {"x": Fraction(1, 2), "sigma": Fraction(3, 4),
                        "T": Fraction(2), "r": Fraction(1, 4), "K": 8}})
    readouts = _freeze({
        "count": {"value": M, "gradient": Mj, "curvature": count_curvature,
                  "target_range": (Fraction(0), Fraction(8))},
        "ndu_F": {"value": F_value, "gradient": F_gradient, "curvature": F_curvature,
                  "target_range": (Fraction(-1, 80), Fraction(1))},
    })
    work["prepare_completed"] += 1
    return Prepared(a, SOURCE_SHA256, readouts, statistics)


def _energy(da, db):
    return 2 * da * da + 2 * da * db + Fraction(2, 3) * db * db


def _round_q32(value):
    numerator = value.numerator * (1 << 32)
    quotient, remainder = divmod(numerator, value.denominator)
    if 2 * remainder > value.denominator or (2 * remainder == value.denominator and quotient % 2):
        quotient += 1
    return quotient


def _state(qa, qb, old_a):
    a, b = Fraction(qa, 1 << 32), Fraction(qb, 1 << 32)
    if not all(-(1 << 63) <= q < (1 << 63) for q in (qa, qb)):
        raise ArithmeticError("a nominal box solution must be Q32/int64 encodable")
    words = (qa % (1 << 64), qb % (1 << 64))
    data = b"".join(word.to_bytes(8, "little") for word in words)
    return {"parameters": {"a": a, "b": b}, "delta": {"a": a - old_a, "b": b},
        "energy": _energy(a - old_a, b), "signed_q32": {"a": str(qa), "b": str(qb)},
        "u64_words_hex": [format(word, "016x") for word in words],
        "pair_hex": data.hex(), "pair_sha256": hashlib.sha256(data).hexdigest(),
        "int64_encodable": True,
        "encoding": "a then b; two little-endian two's-complement u64 words"}


def _box_solution(a, d, gradient, work):
    work["box_solve_attempts"] += 1
    ga, gb = gradient
    lower, upper = (Fraction(-1, 4) - a, Fraction(-1, 4)), (Fraction(1, 4) - a, Fraction(1, 4))
    response_low = sum((min(g * lo, g * hi) for g, lo, hi in zip(gradient, lower, upper)), Fraction(0))
    response_high = sum((max(g * lo, g * hi) for g, lo, hi in zip(gradient, lower, upper)), Fraction(0))
    info = {"scope": "continuous box optimum for the midpoint linear response; not the unknown exact gradient or Q32 lattice optimum",
            "response_range": {"lo": response_low, "hi": response_high},
            "increment_box": {"a": (lower[0], upper[0]), "b": (lower[1], upper[1])}}
    if not response_low <= d <= response_high or gradient == (Fraction(0), Fraction(0)):
        info.update(feasible=False, reason="nominal_midpoint_response_infeasible")
        work["nominal_infeasible"] += 1
        work["box_solve_completed"] += 1
        return info
    inverse_g = (2 * ga - 3 * gb, -3 * ga + 6 * gb)
    dual = ga * inverse_g[0] + gb * inverse_g[1]
    if dual <= 0:
        raise ArithmeticError("positive definite Gram produced a nonpositive dual norm")
    delta0 = tuple(d * component / dual for component in inverse_g)
    z = (-gb, ga)
    finite_intervals, coordinate_intervals = [], []
    for origin, direction, lo, hi in zip(delta0, z, lower, upper):
        if direction == 0:
            if not lo <= origin <= hi:
                raise ArithmeticError("line/box feasibility contradicts the response range")
            coordinate_intervals.append(None)
        else:
            endpoints = sorted(((lo - origin) / direction, (hi - origin) / direction))
            finite_intervals.append(endpoints)
            coordinate_intervals.append({"lo": endpoints[0], "hi": endpoints[1]})
    t_low = max(pair[0] for pair in finite_intervals)
    t_high = min(pair[1] for pair in finite_intervals)
    if t_low > t_high:
        raise ArithmeticError("line/box intersection contradicts exact feasibility")
    t_star = t_low if t_low > 0 else (t_high if t_high < 0 else Fraction(0))
    delta = (delta0[0] + t_star * z[0], delta0[1] + t_star * z[1])
    energy, h = _energy(*delta), _energy(*z)
    if ga * delta[0] + gb * delta[1] != d or energy != d * d / dual + h * t_star * t_star:
        raise ArithmeticError("boxed equality or energy decomposition failed")
    if not all(lo <= value <= hi for value, lo, hi in zip(delta, lower, upper)):
        raise ArithmeticError("nominal box solution is outside its interval")
    info.update(feasible=True, delta0={"a": delta0[0], "b": delta0[1]},
        null_direction={"a": z[0], "b": z[1]}, coordinate_t_intervals=coordinate_intervals,
        t_interval={"lo": t_low, "hi": t_high}, t_star=t_star,
        delta_box={"a": delta[0], "b": delta[1]}, dual_energy=dual,
        null_direction_energy=h, energy=energy, equality_residual=Fraction(0))
    work["nominal_feasible"] += 1
    work["box_solve_completed"] += 1
    return info


def _finish(record, work, before, status):
    record["status"] = status
    work["program_completed"] += 1
    work[status] += 1
    record["counts_this_call"] = {key: work[key] - before[key] for key in work}
    return serial(record)


def _validate_program(a, d, prepared, readout):
    _base_parameter(a)
    if type(d) is not Fraction:
        raise TypeError("d must be an exact Fraction")
    if type(readout) is not str:
        raise TypeError("readout must be a string")
    if readout not in TARGETS:
        raise ValueError("readout must be count or ndu_F")
    if d != 0 and d not in TARGETS[readout]:
        raise ValueError("target is outside the frozen readout-specific set")
    if type(prepared) is not Prepared or type(prepared.a) is not Fraction:
        raise TypeError("program requires the internal frozen Prepared object")
    if prepared.a != a or prepared.source_sha256 != SOURCE_SHA256:
        raise ValueError("prepared source/base identity does not match")
    if (not isinstance(prepared.statistics, Mapping) or not isinstance(prepared.readouts, Mapping)
            or prepared.statistics.get("base_a") != a
            or prepared.statistics.get("source_sha256") != SOURCE_SHA256):
        raise ValueError("prepared statistics identity does not match")
    item = prepared.readouts.get(readout)
    if not isinstance(item, Mapping) or set(item) != {"value", "gradient", "curvature", "target_range"}:
        raise ValueError("prepared readout layout does not match")
    if not isinstance(item["gradient"], Mapping) or set(item["gradient"]) != {"a", "b"}:
        raise ValueError("prepared gradient layout does not match")
    if not all(isinstance(value, Interval) for value in
               (item["value"], item["curvature"], item["gradient"]["a"], item["gradient"]["b"])):
        raise TypeError("prepared values/gradients/curvature must be Intervals")
    expected_range = (Fraction(0), Fraction(8)) if readout == "count" else (Fraction(-1, 80), Fraction(1))
    if item["target_range"] != expected_range or item["curvature"].hi < 0:
        raise ValueError("prepared target range or curvature is invalid")
    return item


def program(a, d, prepared, *, readout="count", counters=None):
    """Return a JSON proposal; perform no prepare/oracle/special-function call.

    Prepared must come from prepare() in the frozen calling workflow. Hashes
    bind source identity, not arbitrary caller-fabricated Python objects.
    Positive NDU gain is required only for a nonzero ndu_F target. Its zero
    control passes the inapplicable gate but is labelled no_change, gain zero.
    """
    work = _enter(counters, "program")
    before = dict(work)
    before["program_attempts"] -= 1
    try:
        item = _validate_program(a, d, prepared, readout)
    except (TypeError, ValueError):
        work["input_rejected"] += 1
        raise
    old = _state(_round_q32(a), 0, a)
    gradient = tuple((item["gradient"][key].lo + item["gradient"][key].hi) / 2 for key in ("a", "b"))
    target = (item["value"].lo + d, item["value"].hi + d)
    target_ok = item["target_range"][0] <= target[0] <= target[1] <= item["target_range"][1]
    record = {"schema": SCHEMA, "readout": readout, "d": d,
        "source_sha256": SOURCE_SHA256, "prepared_reference": {"source_sha256": SOURCE_SHA256, "a": a},
        "gradient_midpoint": dict(zip(("a", "b"), gradient)),
        "readout_value_interval": item["value"], "gradient_intervals": item["gradient"],
        "curvature_interval": item["curvature"], "target_range": item["target_range"],
        "target_interval": {"lo": target[0], "hi": target[1]},
        "target_semantics": "exact readout(base)+d", "response_tolerance": abs(d) / 4,
        "response_error_bound_scope": "candidate relative to its exact base; rejected candidates are not applied",
        "rounding": "Q32 nearest integer, ties to even; no coordinate clipping",
        "design_profile": prepared.statistics["design_profile"],
        "gain_requirement_applies": readout == "ndu_F" and d != 0,
        "old": old, "applied": old}
    if d == 0:
        zero = Fraction(0)
        checks = {"candidate_in_parameter_box": True,
            "target_interval_in_readout_range": target_ok, "response_error_within_tolerance": True}
        if readout == "ndu_F":
            checks["strict_positive_ndu_gain"] = True
        record.update(nominal={"parameters": {"a": a, "b": zero}, "delta": {"a": zero, "b": zero},
            "energy": zero, "midpoint_linear_response": zero}, candidate=old,
            nominal_box_solution={"feasible": True, "zero_target": True, "delta_box": {"a": zero, "b": zero},
                "energy": zero, "t_interval": None, "t_star": zero, "scope": "zero target; no line solve executed"},
            linear_response_residual={"lo": zero, "hi": zero}, linear_residual_bound=zero,
            curvature_remainder_bound=zero, response_error_bound=zero,
            gain_lower=zero if readout == "ndu_F" else None, checks=checks, reasons=[])
        return _finish(record, work, before, "no_change")
    solution = _box_solution(a, d, gradient, work)
    record["nominal_box_solution"] = solution
    if not solution["feasible"]:
        checks = {"candidate_in_parameter_box": False,
            "target_interval_in_readout_range": target_ok, "response_error_within_tolerance": False}
        if readout == "ndu_F":
            checks["strict_positive_ndu_gain"] = False
        record.update(nominal=None, candidate=None, linear_response_residual=None,
            linear_residual_bound=None, curvature_remainder_bound=None, response_error_bound=None,
            gain_lower=None, checks=checks, reasons=["nominal_midpoint_response_infeasible"])
        return _finish(record, work, before, "rejected")
    nominal_delta = solution["delta_box"]
    nominal_a, nominal_b = a + nominal_delta["a"], nominal_delta["b"]
    candidate = _state(_round_q32(nominal_a), _round_q32(nominal_b), a)
    da, db = candidate["delta"]["a"], candidate["delta"]["b"]
    pairs = [(component.lo * delta, component.hi * delta) for component, delta in
             ((item["gradient"]["a"], da), (item["gradient"]["b"], db))]
    residual_low = sum((min(pair) for pair in pairs), Fraction(0)) - d
    residual_high = sum((max(pair) for pair in pairs), Fraction(0)) - d
    linear_bound = max(abs(residual_low), abs(residual_high))
    remainder = item["curvature"].hi * candidate["energy"]
    bound = linear_bound + remainder
    gain_lower = Fraction(40, 41) * (d - bound) if readout == "ndu_F" else None
    checks = {"candidate_in_parameter_box": all(Fraction(-1, 4) <= candidate["parameters"][key]
                <= Fraction(1, 4) for key in ("a", "b")),
              "target_interval_in_readout_range": target_ok,
              "response_error_within_tolerance": bound <= abs(d) / 4}
    if readout == "ndu_F":
        checks["strict_positive_ndu_gain"] = gain_lower > 0
    accepted = all(checks.values())
    record.update(nominal={"parameters": {"a": nominal_a, "b": nominal_b},
        "delta": nominal_delta, "energy": solution["energy"],
        "midpoint_linear_response": gradient[0] * nominal_delta["a"] + gradient[1] * nominal_delta["b"]},
        candidate=candidate, linear_response_residual={"lo": residual_low, "hi": residual_high},
        linear_residual_bound=linear_bound, curvature_remainder_bound=remainder,
        response_error_bound=bound, gain_lower=gain_lower, checks=checks,
        reasons=[name for name, passed in checks.items() if not passed],
        applied=candidate if accepted else old)
    return _finish(record, work, before, "accepted" if accepted else "rejected")
