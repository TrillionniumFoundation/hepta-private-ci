"""Read-only exact-arithmetic review of a pinned refractory qualification result."""
import argparse
from datetime import datetime, timezone
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import uuid

EXPECTED = "9c5058bb6661587c8db24341777985db5914dd22e65552c07bf277e40fa12002"

def q(value):
    return Fraction.from_float(value) if isinstance(value, float) else Fraction(Decimal(value))

def interval(text):
    lo, hi = text[1:-1].split(",")
    return q(lo.strip()), q(hi.strip())

def review(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != EXPECTED:
        raise ValueError("Input result identity differs from the frozen Colab record")
    data = json.loads(raw)
    checks, records, components, references = {}, [], 0, 0
    def visit(node, where):
        nonlocal components, references
        if isinstance(node, dict):
            if {"outputs", "enclosures", "absolute_error_upper", "active_indices"} <= node.keys():
                local = {}
                for name, value in node["outputs"].items():
                    lo, hi = interval(node["enclosures"][name])
                    center, error = q(value), q(node["absolute_error_upper"][name])
                    local[name] = lo <= hi and error >= 0 and center-error <= lo <= hi <= center+error
                    components += 1
                parameters = [q(x) for x in node["parameters"]]
                delay, final = parameters[4:]
                active = [k for k in range(31) if final-k*delay > 0]
                passed = all(local.values()) and active == node["active_indices"]
                passed = passed and len(active) == node["active_terms"] and node["omitted_tail"] == "0"
                status_expected = all(q(v) <= q(node["tolerance"]) for v in node["absolute_error_upper"].values())
                passed = passed and ((node["status"] == "accepted") == status_expected)
                passed = passed and node["outputs"]["m_T"] == node["outputs"]["j"]
                records.append({"path": where, "components": len(local), "passed": passed,
                                "status": node["status"], "active_terms": len(active)})
            if "interval" in node and "reference" in node and isinstance(node["reference"], dict):
                source = node["interval"]
                for name, value in node["reference"]["components"].items():
                    lo, hi = interval(source["enclosures"][name])
                    exact = q(value["reference"])
                    checks[where+".reference."+name] = (
                        lo <= exact <= hi and
                        abs(q(source["outputs"][name])-exact) <= q(source["absolute_error_upper"][name]))
                    references += 1
            for key, value in node.items():
                visit(value, where+"."+key)
        elif isinstance(node, list):
            for index, value in enumerate(node):
                visit(value, where+"["+str(index)+"]")
    visit(data, "result")
    center=data["cutoff_surface"]["center"]
    for name, value in data["cutoff_surface"]["center_reference"]["components"].items():
        lo,hi=interval(center["enclosures"][name]);exact=q(value["reference"])
        checks["cutoff_center.reference."+name]=(lo<=exact<=hi and
            abs(q(center["outputs"][name])-exact)<=q(center["absolute_error_upper"][name]))
        references += 1
    checks["all_stored_enclosures_and_activation"] = all(r["passed"] for r in records)
    checks["reference_component_count"] = references == 98
    checks["original_all_thirteen_checks"] = len(data["checks"]) == 13 and all(data["checks"].values())
    checks["original_exact_counts"] = data["counts"] == {
        "interval_terms":134,"reference_terms":1729,"quadrature_nodes":8496}
    checks["rejected_coarse_precision_retained"] = data["negative_controls"]["coarse_cdf"]["result"]["status"] == "precision_not_met"
    checks["invalid_inputs_have_zero_interval_terms"] = (
        len(data["invalid_inputs"]["rows"]) == 29 and
        all(r["rejected"] for r in data["invalid_inputs"]["rows"]) and
        data["invalid_inputs"]["new_interval_terms"] == 0)
    age=data["initial_age_control"]
    delta=abs(q(age["conditional_residual_cdf"])-q(age["wrong_fresh_cdf"]))
    checks["age_counterexample_exceeds_one_thousandth"] = delta > Fraction(1,1000)
    return {
        "schema":"hepta.hcsn.refractory.root-arithmetic-review.v1",
        "review_execution_id":str(uuid.uuid4()),
        "review_started_at_utc":datetime.now(timezone.utc).isoformat(),
        "source_execution_id":data["execution_id"],"source_sha256":EXPECTED,
        "source_commit":data["source_commit"],"publication_commit":"fbe765ee4e4d900b3f1d6660da056ce5e22ed1a1",
        "checks":checks,"passed":all(checks.values()),
        "stored_result_occurrences":records,"component_occurrences":components,
        "reference_components":references,
        "new_financial_calls":0,"new_first_passage_calls":0,"new_quadrature_nodes":0,
        "scope":"Exact arithmetic on saved decimal enclosures and returned binary64 values; repeated stored records are not additional scientific calls. Does not independently derive the interval algorithm or recreate high-precision references."
    }

if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--input",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists():
        raise FileExistsError("Use a new review output path")
    result=review(args.input)
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps({"passed":result["passed"],"checks":len(result["checks"]),
                      "stored_result_occurrences":len(result["stored_result_occurrences"]),
                      "component_occurrences":result["component_occurrences"],
                      "reference_components":result["reference_components"],
                      "review_execution_id":result["review_execution_id"]}))
    raise SystemExit(0 if result["passed"] else 2)
