"""Recompute preserved edit evidence without rerunning QVI or optimization."""

import argparse
from decimal import Decimal, localcontext
import hashlib
import json
from pathlib import Path

import numpy as np


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("run_directory")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    root = Path(args.run_directory)
    checks = []

    def check(label, condition, **detail):
        checks.append({"label": label, "passed": bool(condition), **detail})

    for entry in json.loads((root / "FILES.json").read_text()):
        data = (root / entry["path"]).read_bytes()
        check("raw_identity:" + entry["path"], len(data) == entry["bytes"] and hashlib.sha256(data).hexdigest() == entry["sha256"])
    execution = json.loads((root / "EXECUTION.json").read_text())
    check("process_exit", execution["returncode"] == 0)
    check("source_unchanged", execution["source_files_unchanged_during_run"])
    cases = json.loads((root / "RAW_CASES.json").read_text())["cases"]
    for label, value in cases.items():
        results = value.get("results", [value["result"]] if "result" in value else []) if isinstance(value, dict) else []
        for index, result in enumerate(results):
            prefix = label + ":" + str(index)
            old = np.array(result["original_weights"])
            new = np.array(result["candidate_weights"])
            delta = new - old
            kept = np.array(result["keep_boundaries"])
            mask = np.array(result["editable_mask"], dtype=bool)
            check(prefix + ":delta", np.array_equal(delta, result["delta"]))
            check(prefix + ":row_budget", np.max(np.sum(np.abs(new), axis=1)) <= result["limits"]["row_sum_budget"])
            check(prefix + ":locked_bits", np.array_equal(new[~mask].view(np.uint64), old[~mask].view(np.uint64)))
            check(prefix + ":preservation_affine", np.max(np.abs(kept @ delta.T), initial=0.) <= result["limits"]["constraint_tolerance"])
            target_error = np.max(np.abs(np.array(result["after_new_prediction"]) - result["target_boundary"]))
            change = np.max(np.abs(np.array(result["after_keep_predictions"]) - result["before_keep_predictions"]), initial=0.)
            check(prefix + ":saved_target_error", target_error == result["maximum_target_prediction_error"])
            check(prefix + ":saved_retention_change", change == result["maximum_keep_prediction_change"])
            check(prefix + ":bp_count", result["bp_steps"] == 0)
            check(prefix + ":cost_scope", result["external_observation_acquisition_cost"] is None)
            if result["no_op"]:
                check(prefix + ":noop_bits", np.array_equal(new.view(np.uint64), old.view(np.uint64)))
            for row in result["rows"]:
                if "computed_dual_lower_bound" not in row:
                    continue
                # Decimal evaluation uses exactly the saved binary64 numbers.
                with localcontext() as context:
                    context.prec = 80
                    D = lambda v: Decimal.from_float(float(v))
                    w = [D(v) for v in row["original"]]
                    x = [D(v) for v in row["candidate"]]
                    E = [[D(v) for v in r] for r in row["reduced_equalities"]]
                    h = [D(v) for v in row["reduced_rhs"]]
                    lm = [D(v) for v in row["equality_multiplier"]]
                    tau, gamma = D(row["l1_multiplier"]), D(row["requested_editable_budget"])
                    v = [w[j] - sum((E[i][j] * lm[i] for i in range(len(E))), Decimal(0)) for j in range(len(w))]
                    soft = [(Decimal(1) if z >= 0 else Decimal(-1)) * max(abs(z) - tau, Decimal(0)) for z in v]
                    primal = sum(((a - b) ** 2 for a, b in zip(x, w)), Decimal(0)) / 2
                    bound = (sum((z * z for z in w), Decimal(0)) - sum((z * z for z in soft), Decimal(0))) / 2 - sum((a * b for a, b in zip(lm, h)), Decimal(0)) - tau * gamma
                    gap = primal - bound
                check(prefix + ":dual_gap:" + str(row["cell"]), abs(float(gap) - row["primal_dual_gap"]) < 5e-14,
                      decimal_gap=str(gap), stored_gap=row["primal_dual_gap"])
    counter = cases["old_budget_counterexample_closed"]["result"]
    expected = np.array([1.01 / 3., -.22 / 3., 0.])
    check("analytic_two_variable_optimum", np.max(np.abs(np.array(counter["candidate_weights"])[0] - expected)) < 2e-10)
    conflict = cases["minimum_l1_conflict"]["diagnostics"]
    check("infeasible_status_scope", conflict["rejection_code"] == "numerical_minimum_l1_exceeds_budget" and not conflict["all_feasible_edits_excluded"])
    check("exact_fixture_lower_bound", abs(conflict["rows"][0]["minimum_l1_lp"]["computed_lower_bound"] - .3) < 2e-12)
    report = {"schema": "hcsn.qvi-constrained-edit.arithmetic-review.v2",
              "scope": "Saved raw hashes, array arithmetic, known two-variable optimum and 80-digit dual-gap reevaluation. No QVI, LP, QP, SVD or training was rerun.",
              "checks": checks, "passed": all(c["passed"] for c in checks), "check_count": len(checks)}
    with Path(args.output).open("x") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"passed": report["passed"], "checks": len(checks)}))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
