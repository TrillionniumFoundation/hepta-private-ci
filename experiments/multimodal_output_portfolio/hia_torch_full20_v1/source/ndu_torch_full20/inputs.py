"""Pinned saved inputs; no model, optimizer, root or interval evaluation."""
import json
import math
from pathlib import Path

IDS = ("M0_asymmetric_initial", "M1_four_targets_binding",
       "M2_overshoot_stop", "M3_distinct_D_L")
EVENTS = ("D1", "D2", "D3", "D4", "L1", "L2", "L3", "L4")
INPUT_BYTES = 1728338
BIT_CAP = 4096


def strict_json(raw):
    def unique(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError("duplicate JSON key")
            out[key] = value
        return out
    def invalid(value):
        raise ValueError("nonfinite JSON token: "+value)
    return json.loads(raw.decode("utf-8", "strict"), object_pairs_hook=unique,
                      parse_constant=invalid)


def finite(value):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("finite real JSON scalar required")
    return float(value)


def vector(value, count):
    if type(value) is not list or len(value) != count:
        raise ValueError("exact saved vector shape")
    return [finite(x) for x in value]


def matrix(value, rows, columns):
    if type(value) is not list or len(value) != rows:
        raise ValueError("exact saved matrix shape")
    return [vector(row, columns) for row in value]


def bit_bound(*values):
    if any(type(x) is not int or abs(x).bit_length() > BIT_CAP for x in values):
        raise ValueError("fixed exact-admission integer bit cap")


def dyadic_sum(values):
    ratios = [finite(x).as_integer_ratio() for x in values]
    den = max((d for _, d in ratios), default=1)
    bit_bound(den)
    num = 0
    for n, d in ratios:
        if den % d:
            raise ValueError("binary64 dyadic denominator required")
        term = n*(den//d)
        bit_bound(term, num+term)
        num += term
    return num, den


def exact_admission(profile, q):
    if any(x < 0 for row in q for x in row):
        raise ValueError("saved q nonnegative domain")
    for row in q[1:]:
        num, den = dyadic_sum(q[0]+row)
        if num > den:
            raise ValueError("saved exact early+branch budget exceeded")
    for i in range(4):
        z, length, alpha = (profile[n][i] for n in ("initial", "length", "alpha"))
        if not 1 <= length <= 4 or z < 0 or alpha <= 0:
            raise ValueError("original state/length/curvature domain")
        num, den = dyadic_sum([z, 1.0, -length])
        if num > 0:
            raise ValueError("original initial state reserve")
        for row in [None]+q[1:]:
            terms = [z, q[0][i], -length]+([] if row is None else [row[i]])
            num, den = dyadic_sum(terms)
            if num > 0:
                raise ValueError("exact saved absolute state exceeded L")


def admit_candidate(name, candidate, physical):
    if (type(candidate) is not dict or candidate.get("complete") is not True
            or candidate.get("first_error") is not None):
        raise ValueError("complete original saved candidate required")
    p, final = candidate["profile"], candidate["final"]
    if (tuple(p["event_order"]) != EVENTS
            or p["law_fee_clock_target_control_dependent"] is not False
            or p["initial_state_cost"] != "initialization is outside this normalized remaining-budget model"):
        raise ValueError("same original public event/initial-cost scope required")
    q = matrix(final["policy"], 5, 4)
    profile = {k: vector(p[k], 4) for k in ("alpha", "length", "initial", "price")}
    for k in ("deadline_targets", "late_targets"):
        profile[k] = matrix(p[k], 4, 4)
        if any(not 0 <= x <= 1 for row in profile[k] for x in row):
            raise ValueError("original target domain")
    for k in ("dt", "discount", "utility_curvature", "risk_weight"):
        profile[k] = finite(p[k])
    if (profile["dt"] != 0.5 or profile["discount"] != 0.4
            or profile["utility_curvature"] != 0.15 or profile["risk_weight"] != 0.3
            or any(not 0 <= x <= 8 for x in profile["price"])):
        raise ValueError("frozen four-case clock/risk/fee profile")
    weights = p["event_weights"]
    if (type(weights) is not list or len(weights) != 8
            or any(type(w) is not int or w <= 0 for w in weights)
            or sum(weights) != 16):
        raise ValueError("fixed positive eight-event integer law")
    probability = vector(p["probability_f64"], 8)
    for w, value in zip(weights, probability):
        n, d = value.as_integer_ratio()
        if n*16 != w*d:
            raise ValueError("original exact dyadic law changed")
    if vector(final["event_probabilities"], 8) != probability:
        raise ValueError("saved forward law/profile mismatch")
    profile.update(probability=probability, event_weights=list(weights), event_order=list(EVENTS))
    exact_admission(profile, q)
    saved = {"value": finite(final["value"]), "late": vector(final["late"], 4),
             "deadline": vector(final["deadline"], 4),
             "q_gradient": matrix(final["gradient"], 5, 4),
             "z_gradient": vector(final["initial_gradient"], 4)}
    # The fixed source SHA, not this range scan alone, admits the original data.
    if any(not -2.0 <= x <= 0.0 for x in saved["deadline"]+saved["late"]):
        raise ValueError("frozen B=2 saved terminal/root scope")
    return {"id": name, "profile": profile, "original_profile": p,
            "q": q, "saved": saved, "physical": physical,
            "original_final_fields_retained": {
                key: final[key] for key in ("first_state", "last_state", "late_rhs",
                    "root_rhs", "outer_slope", "late_slopes", "mean", "variance",
                    "risk_scale", "risk_partials", "first_curve_values_slopes",
                    "last_curve_values_slopes", "initial_partial_scope")}}


def load(evidence, root, port, budget, report):
    """Read exactly four existing controls and one deployed prior RESULT."""
    if tuple(port["ids"]) != IDS or len(port["candidates"]) != 4:
        raise ValueError("frozen four ordered inputs")
    report.update(before=[], after=[], parse_precharge=0, completed_candidates=[])
    cases = []
    for name, expected in zip(IDS, port["candidates"]):
        evidence.check()
        if Path(expected["path"]).name != name+".candidate.json":
            raise ValueError("named saved candidate path")
        raw, actual = evidence.read(expected["path"], expected, maximum=1048576)
        report["before"].append(actual)
        budget.charge(len(raw))
        report["parse_precharge"] += len(raw)
        value = strict_json(raw)
        cases.append(admit_candidate(name, value, actual))
        report["completed_candidates"].append(name)
    expected = port["parent_p160_result"]
    raw, actual = evidence.read(Path(root)/expected["filename"], expected, maximum=262144)
    report["before"].append(actual)
    budget.charge(len(raw))
    report["parse_precharge"] += len(raw)
    parent = strict_json(raw)
    if (parent.get("complete") is not True or parent.get("passed") is not True
            or parent.get("first_error") is not None or parent.get("cleanup_errors")
            or tuple(x["name"] for x in parent["cases"]) != IDS
            or report["parse_precharge"] != INPUT_BYTES):
        raise ValueError("whole successful fixed P160 parent result required")
    source_pins = {x["path"]: x for x in parent["input_binding"]["files"]}
    for index, (case, original) in enumerate(zip(cases, parent["cases"])):
        if (original.get("complete") is not True or original.get("passed") is not True
                or original.get("first_error") is not None
                or len(original["forward"]["root_records"]) != 5):
            raise ValueError("complete prior five-root case required")
        pin = source_pins["inputs/"+case["id"]+".candidate.json"]
        if any(pin[k] != case["physical"][k] for k in ("bytes", "sha256")):
            raise ValueError("parent P160/candidate original identity mismatch")
        case["p160"] = original["forward"]
        case["p160_case_index"] = index
        case["p160_result_identity"] = actual
    report["complete"] = True
    return cases


def after(evidence, report):
    for before in report.get("before", []):
        _, observed = evidence.read(before["path"], before, maximum=1048576)
        report["after"].append(observed)
    if report.get("before") != report.get("after"):
        raise ValueError("saved scientific inputs changed")
