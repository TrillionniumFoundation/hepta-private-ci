"""Independent exact arithmetic on immutable saved conditional-cost records.

No candidate imports, model calls, sampling, solver execution, or provider calls.
Square-root interval endpoints are checked by signed rational squaring, without
replaying the scientific square-root routine or creating new risk-root outputs.
"""
from collections import Counter, defaultdict
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parent
CHECKS = []


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


def digest(value):
    return sha256(canonical(value)).hexdigest()


def q(value):
    return Q(int(value["n"]), int(value["d"]))


def check(name, condition):
    CHECKS.append({"name": name, "passed": bool(condition)})
    if not condition:
        raise AssertionError(name)


def sign(value):
    return (value > 0) - (value < 0)


def radical_sign(a, b, radicand):
    """Sign of a + b/sqrt(radicand), using only exact rational arithmetic."""
    if not a:
        return sign(b)
    if not b or sign(a) == sign(b):
        return sign(a)
    difference = a * a * radicand - b * b
    return 0 if not difference else (sign(a) if difference > 0 else sign(b))


def interval(record):
    scale = 1 << record["denominator_power_of_two"]
    return Q(int(record["lower_integer"]), scale), Q(int(record["upper_integer"]), scale)


def enclosed(name, record, a, b, radicand):
    lower, upper = interval(record)
    check(name + ":ordered", lower <= upper)
    check(name + ":lower", radical_sign(a - lower, b, radicand) >= 0)
    check(name + ":upper", radical_sign(a - upper, b, radicand) <= 0)


def mass_map(rows, field):
    out = defaultdict(Q)
    for row in rows:
        out[field(row)] += q(row["mass"])
    return dict(out)


def atoms(marginal, negate=False):
    return sorted(((-1 if negate else 1) * q(x["value"]), q(x["mass"]))
                  for x in marginal["atoms"])


def quantile_rows(spec, name):
    """Build the common quantile partition from supplied marginals, independently."""
    margins = [atoms(m) for m in spec["quality_law"]["marginals"]]
    margins.append(atoms(spec["cost_marginal"], negate=True))
    cumulative = []
    points = {Q(0), Q(1)}
    for margin in margins:
        total = Q(0)
        column = []
        for value, mass in margin:
            total += mass
            points.add(total)
            column.append((total, value))
        check(name + ":quantile:mass_one:" + str(len(cumulative)), total == 1)
        cumulative.append(column)
    points = sorted(points)
    out = []
    for left, right in zip(points, points[1:]):
        mid = (left + right) / 2
        values = [next(v for end, v in col if mid < end) for col in cumulative]
        out.append((right - left, tuple(values[:-1]), -values[-1], (left, right)))
    return out


def main():
    raw = (ROOT / "extracted/result/RESULT.json").read_bytes()
    check("original_result_pin", sha256(raw).hexdigest() ==
          "e533bdaa33039e5fdedbc6a8ad2e087dee5be6864b6267a615bc17772c53c0f8")
    data = json.loads(raw)
    owner = json.loads((ROOT / "COST_OWNER.json.original.txt").read_bytes())
    check("original_sixteen_cases", len(data["cases"]) == 16)
    check("original_114_unique_checks", len(data["checks"]) == 114 and
          len({x["name"] for x in data["checks"]}) == 114 and
          all(x["passed"] is True for x in data["checks"]))
    check("original_external_calls_zero", all(x == 0 for x in data["external_calls"].values()))
    check("owner_original_success", owner["status_before_final_stream"] == "PASS" and
          owner["child"]["returncode"] == 0 and owner["one_child_no_retry"])
    check("owner_both_streams_eof", all(v["eof"] for v in owner["child"]["streams"].values()))
    check("source_before_after_equal", data["source_before"] == data["source_after"])
    for name, pin in owner["source_before"].items():
        blob = (ROOT / "extracted/source" / name).read_bytes()
        check("source:" + name, len(blob) == pin["bytes"] and sha256(blob).hexdigest() == pin["sha256"])
    rows_checked = 0
    case_summaries = []
    for case in data["cases"]:
        name = case["id"]
        if "input" in case:
            check(name + ":input_hash", digest(case["input"]) == case["input_sha256"])
        if "assessment" not in case:
            continue
        spec, a = case["input"], case["assessment"]
        check(name + ":law_hash", digest(a["inputs"]) == a["net_law_sha256"])
        body = dict(a)
        tape_hash = body.pop("risk_tape_sha256")
        check(name + ":tape_hash", digest(body) == tape_hash)
        inp = a["inputs"]["rows"]
        rows = [(q(r["mass"]), tuple(map(q, r["quality"])), q(r["paid_cost"])) for r in inp]
        if spec["mode"] == "joint":
            expected = [(q(r["mass"]), tuple(map(q, r["quality"])), q(r["paid_cost"]))
                        for r in spec["joint_rows"]]
            check(name + ":joint_witness", rows == expected)
            check(name + ":same_context", all(r["context_sha256"] == digest(spec["context"])
                  and r["source_sha256"] == spec["provenance"]["source_sha256"] for r in spec["joint_rows"]))
        else:
            expected = quantile_rows(spec, name)
            check(name + ":quantile_witness", rows == [r[:3] for r in expected])
            check(name + ":quantile_segments", [tuple(map(q, r["segment"])) for r in inp] == [r[3] for r in expected])
        check(name + ":positive_probability", all(p > 0 for p, _, _ in rows) and sum(p for p, _, _ in rows) == 1)
        for j, margin in enumerate(spec["quality_law"]["marginals"]):
            check(name + ":quality_projection:" + str(j), mass_map(inp, lambda r: q(r["quality"][j])) == dict(atoms(margin)))
        check(name + ":cost_projection", mass_map(inp, lambda r: q(r["paid_cost"])) == dict(atoms(spec["cost_marginal"])))
        weights = list(map(q, spec["weights"]))
        check(name + ":simplex", sum(weights) == 1 and min(weights) >= 0)
        values = [(p, sum(w*x for w, x in zip(weights, xvec)), c) for p, xvec, c in rows]
        mr = sum(p*r for p, r, c in values)
        mc = sum(p*c for p, r, c in values)
        my = mr - mc
        vr = sum(p*(r-mr)**2 for p, r, c in values)
        vc = sum(p*(c-mc)**2 for p, r, c in values)
        cov = sum(p*(r-mr)*(c-mc) for p, r, c in values)
        vy = sum(p*(r-c-my)**2 for p, r, c in values)
        moments = dict(gross_mean=mr, cost_mean=mc, net_mean=my, gross_variance=vr,
                       cost_variance=vc, gross_cost_covariance=cov, net_variance=vy,
                       expanded_net_variance=vr+vc-2*cov, mean_cost_shortcut_variance_defect=vy-vr)
        for key, value in moments.items():
            check(name + ":exact_moment:" + key, q(a[key]) == value)
        beta, delta = q(spec["profile"]["beta"]), q(spec["profile"]["delta"])
        rad = 1 + vy / delta
        check(name + ":risk_radicand", q(a["risk_radicand"]) == rad)
        enclosed(name + ":sqrt", a["risk_scale"], Q(0), rad, rad)
        enclosed(name + ":score", a["rhs_score"], my+beta*delta, -beta*delta*rad, rad)
        check(name + ":row_count", len(a["rows"]) == len(values))
        for i, ((p, r, c), out) in enumerate(zip(values, a["rows"])):
            prefix = name + ":row:" + str(i)
            y = r - c
            check(prefix + ":readouts", (q(out["p"]), q(out["gross_readout"]), q(out["paid_cost"]), q(out["net_readout"])) == (p, r, c, y))
            enclosed(prefix + ":density", out["risk_density"], Q(1), -beta*(y-my), rad)
            enclosed(prefix + ":net_partial", out["rhs_partial_net_y"], p, -p*beta*(y-my), rad)
            enclosed(prefix + ":cost_partial", out["rhs_partial_paid_cost"], -p, p*beta*(y-my), rad)
            enclosed(prefix + ":law_tangent", out["rhs_law_tangent"], y, -beta*(y-my)**2/2, rad)
            check(prefix + ":quality_partial_count", len(weights) == len(out["rhs_partial_quality"]))
            for j, (w, part) in enumerate(zip(weights, out["rhs_partial_quality"])):
                enclosed(prefix + ":quality_partial:" + str(j), part, w*p, -w*p*beta*(y-my), rad)
            rows_checked += 1
        check(name + ":one_cost_charge", a["fee_charges_in_readout"] == 1 and a["post_risk_fee_charges"] == 0)
        check(name + ":scope_preserved", a["global_NDU_value"] is None and a["physical_cost_adjusted_value"] is None
              and a["physical_cost_completeness_verified"] is False and a["population_validity_verified"] is False)
        case_summaries.append({"id": name, "rows": len(rows), "moments": {k: str(v) for k, v in moments.items()},
                               "score_interval": a["rhs_score"], "all_saved_derivative_intervals_checked": True})
    unknown = next(c for c in data["cases"] if c["id"] == "UNIDENTIFIED_COST")["response"]
    check("unidentified_not_zero", unknown["rhs_score"] is None and unknown["global_NDU_value"] is None
          and unknown["assumed_zero_cost"] is False and unknown["assumed_independence"] is False)
    negatives = [c for c in data["cases"] if c["kind"] == "negative"]
    check("ten_original_rejections_preserved", len(negatives) == 10 and all(c["observed"]["type"] == "DomainError" for c in negatives))
    trace_raw = (ROOT / "extracted/result/TRACE.jsonl").read_bytes()
    check("trace_pin", sha256(trace_raw).hexdigest() == "268d3cca4372a15e623757643e178bf280950baab0ec24c658d1d98d1f63977a")
    trace = [json.loads(line) for line in trace_raw.splitlines()]
    check("125_trace_rows", len(trace) == 125)
    result = {"schema": "ndu.r376.conditional-cost.saved-independent-audit.v1", "status": "PASS",
              "original_result_sha256": sha256(raw).hexdigest(), "source_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
              "checks": CHECKS, "check_count": len(CHECKS), "positive_cases": case_summaries, "saved_rows_checked": rows_checked,
              "original_negative_observations": [{"id": c["id"], "observed": c["observed"]} for c in negatives],
              "new_provider_calls": 0, "new_science_menu_calls": 0, "new_model_calls": 0, "new_isqrt_calls": 0,
              "method": "stdlib Fraction; exact signs of a+b/sqrt(r); saved witness and marginal reconstruction",
              "limits": ["Does not establish population calibration or complete real physical cost.",
                         "Does not re-execute rejection paths or the original qualification menu.",
                         "Does not evaluate H inverse, train a model, or adopt parameters."]}
    (ROOT / "ROOT_SAVED_NUMERIC_AUDIT.json").write_bytes(canonical(result))
    print(json.dumps({"status": "PASS", "checks": len(CHECKS), "positive_cases": len(case_summaries),
                      "saved_rows_checked": rows_checked, "new_provider_calls": 0, "new_isqrt_calls": 0}))


if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        (ROOT / "ROOT_SAVED_NUMERIC_AUDIT_FAILURE.json").write_bytes(canonical({"error": repr(exc), "checks": CHECKS}))
        raise
