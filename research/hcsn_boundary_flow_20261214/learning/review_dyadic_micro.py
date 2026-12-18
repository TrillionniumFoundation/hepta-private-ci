"""Independent integer/record checks of the retained four polynomial paths.

No ODE or series residual is recomputed. The accompanying source review checks
the interval arithmetic and real Taylor remainder argument analytically.
"""

import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fraction(row):
    return F(int(row["numerator"]), int(row["denominator"]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    directory = ROOT/"theory/dyadic_taylor_micro_v1"
    summary_path = directory/"summary.json"
    summary = json.loads(summary_path.read_text())
    protocol_path = ROOT/"theory/dyadic_taylor_micro_protocol_v1.json"
    protocol = json.loads(protocol_path.read_text())
    checks = {"protocol_identity": sha(protocol_path) == summary["protocol_sha256"],
              "source_identities": all(sha(ROOT/name) == expected for name, expected in summary["source_sha256"].items()),
              "qualified_complete_four_cases": summary["complete"] and summary["backend_qualification_pass"] and len(summary["records"]) == 4,
              "qualification_identity": sha(directory/"backend_qualification.json") == summary["backend_qualification_sha256"],
              "scope_markers": not summary["training_executed"] and not summary["periodic_orbit_existence_proven"]}
    weights = [F(1), F(7, 100), F(2), F(1)]
    step, target = F(protocol["step_rational"]), F(protocol["pure_branch_defect_target_rational"])
    cases = []
    for entry in summary["records"]:
        path = directory/entry["path"]
        case = json.loads(path.read_text())
        grid = 1 << case["coefficient_grid_bits"]
        integers = [[int(value) for value in row] for row in case["exact_coefficient_integer_rows"]]
        bounds = case["bounds"]
        exact_intervals = []
        for row in integers:
            lo = hi = 0
            for coefficient in reversed(row):
                lo, hi = min(0, lo, hi)+coefficient, max(0, lo, hi)+coefficient
            exact_intervals.append((F(lo, grid), F(hi, grid)))
        stored_intervals = [tuple(map(fraction, pair)) for pair in bounds["state_enclosures"]]
        weighted = []
        sums_agree = True
        for index, component in enumerate(bounds["components"]):
            low_sum = sum(map(fraction, component["finite_coefficient_absolute_bounds"]), F(0))
            total = low_sum+fraction(component["whole_interval_order_p_remainder"])
            sums_agree &= (low_sum == fraction(component["finite_coefficient_sum"])
                          and total == fraction(component["uniform_physical_defect_bound"])
                          and total/weights[index] == fraction(component["weighted_bound"]))
            weighted.append(total/weights[index])
        maximum = max(weighted)
        own = {"artifact_identity": sha(path) == entry["sha256"],
               "original_case_pass": case["complete"] and case["pass"] and all(case["checks"].values()),
               "exact_endpoint_sums": [sum(row) for row in integers] == list(map(int, case["exact_endpoint_grid_integers"])),
               "independent_integer_horner_domains": exact_intervals == stored_intervals,
               "rational_residual_sums": sums_agree and maximum == fraction(bounds["uniform_weighted_physical_defect_bound"]),
               "frozen_defect_target": maximum <= target,
               "exact_local_error_amplification": maximum*step/(1-F(5, 8)*step) == fraction(bounds["short_step_weighted_endpoint_error_bound"])}
        cases.append({"name": entry["name"], "checks": own, "pass": all(own.values())})
    result = {"schema": "hcsn-dyadic-micro-independent-integer-record-review-v1",
              "pass": all(checks.values()) and all(row["pass"] for row in cases),
              "checks": checks, "cases": cases, "summary_sha256": sha(summary_path),
              "review_source_sha256": sha(__file__),
              "scope": "Independent record identities, exact coefficient endpoint sums, whole-path Horner domain enclosures and rational bound assembly. Analytic arithmetic/series proof read separately; no full residual recomputation, no new trajectory or periodic-orbit proof."}
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"pass": result["pass"], "checks": checks, "cases": cases}, indent=2))
    if not result["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
