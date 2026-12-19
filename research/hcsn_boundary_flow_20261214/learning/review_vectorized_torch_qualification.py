"""Read-only arithmetic/identity review; never executes Torch or a rollout."""
import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL_SHA = "08e887ca96e0684e237513b17e109a844ad0e381e4398adaa87deb0fc9bfa3f9"
LOW = np.array([-1., 0., -2., -2.])
HIGH = np.array([.3, 1.62, .6, .6])


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def finite_tree(value):
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("nonfinite retained numeric record")
    if isinstance(value, dict):
        for child in value.values():
            finite_tree(child)
    if isinstance(value, list):
        for child in value:
            finite_tree(child)


def comparison(actual, expected, absolute, relative=0.):
    actual, expected = np.asarray(actual, dtype=float), np.asarray(expected, dtype=float)
    if actual.shape != expected.shape or not np.isfinite(actual).all() or not np.isfinite(expected).all():
        raise ValueError("finite shape-aligned arrays required")
    difference = np.abs(actual-expected)
    budget = absolute+relative*np.abs(expected)
    return {"pass": bool(np.all(difference <= budget)),
            "max_absolute_error": float(np.max(difference)),
            "maximum_budget_fraction": float(np.max(difference/budget))}


def guards(record, steps, batch, cells):
    domain = (np.all(np.asarray(record["state_min"]) >= LOW)
              and np.all(np.asarray(record["state_max"]) <= HIGH))
    checks = {
        "recorded_qualified": record["guarded"] and record["qualified"] and all(record["checks"].values()),
        "finite": record["nonfinite"] is False,
        "state_domain": bool(domain),
        "physical_weights": record["weight_row_abs"] <= .5,
        "drive": record["drive_abs"] <= .05,
        "risk": 0 <= record["risk_min"] <= record["risk_max"] <= 1,
        "inverse": (record["inverse_t_abs"] < .99 and record["inverse_slope"] > 0
                    and -2 <= record["received_min"] <= record["received_max"] <= .6
                    and record["inverse_residual"] <= 2e-11),
        "step_count": record["ssprk_steps"] == steps,
        "rhs_count": record["rhs_batch_calls"] == 3*steps,
        "inverse_count": record["actual_inverse_evaluations"] == 3*steps*batch*cells,
        "newton_count": record["actual_newton_iterations"] == 18*steps*batch*cells,
        "stage_network_count": record["all_stage_network_vectors_checked"] == 6*steps*batch,
        "stage_cell_count": record["all_stage_cell_states_checked"] == 6*steps*batch*cells,
    }
    return {"pass": all(checks.values()), "checks": checks}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, default=Path(__file__).with_name("vectorized_torch_qualification_protocol_v1.json"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("new review artifact required")
    protocol = json.loads(args.protocol.read_text())
    result = json.loads(args.result.read_text())
    finite_tree(result)
    source_match = {name: sha(ROOT/name) == expected for name, expected in protocol["source_sha256"].items()}
    checks = {"protocol_identity": sha(args.protocol) == PROTOCOL_SHA,
              "source_identity": all(source_match.values()),
              "official_source_identity": result["source_sha256"] == protocol["source_sha256"],
              "official_protocol_identity": result["protocol_sha256"] == PROTOCOL_SHA,
              "no_optimizer": result["optimizer_updates"] == 0,
              "no_real_dataset": result["real_dataset_opened"] is False,
              "declared_runtime": result["runtime"]["device"] == "cpu" and result["runtime"]["dtype"] == "float64"
                  and result["runtime"]["threads"] == 1,
              "original_complete": result["complete"], "original_pass": result["pass"]}
    review = {"schema": "hcsn-vectorized-torch-qualification-record-review-v1",
              "result_sha256": sha(args.result), "protocol_sha256": sha(args.protocol),
              "review_source_sha256": sha(__file__), "source_match": source_match,
              "checks": checks, "training_or_rollout_executed": False,
              "scope": "Independent recomputation of retained gradient-comparison arithmetic, guards and operation counts. This script does not independently rerun Torch or rederive the retained NumPy finite differences."}
    if result["complete"]:
        data = result["results"]
        rows = []
        for fixture in protocol["cases"]:
            batch, cells = np.asarray(fixture["margin_state"]).shape[:2]
            for mode in fixture["modes"]:
                name = fixture["name"]+"_"+mode
                row = data[name]
                local = {"state": comparison(row["actual_state"], row["expected_state"], protocol["value_absolute_tolerance"]),
                         "loss": comparison(row["actual_loss"], row["expected_loss"], protocol["value_absolute_tolerance"]),
                         "guards": guards(row["diagnostics"], fixture["steps"], batch, cells)}
                for label, gradient in row["gradients"].items():
                    own = comparison(gradient["torch"], gradient["numpy_complete_primal_central"],
                                     protocol["gradient_absolute_tolerance"], protocol["gradient_relative_tolerance"])
                    official = row["checks"][label]
                    own["reported_comparison_exact"] = own == official
                    local[label] = own
                local_pass = (row["pass"] and all(item["pass"] for item in local.values())
                              and all(item.get("reported_comparison_exact", True) for item in local.values()))
                rows.append({"name": name, "pass": bool(local_pass), "comparisons": local})
        checks["all_retained_case_comparisons"] = all(row["pass"] for row in rows)
        review["cases"] = rows
        receiver = data["receiver"]
        receiver_rows = {
            "custom_plain": comparison(receiver["custom_first_gradient"], receiver["native_first_gradient"],
                                       protocol["inverse_gradient_absolute_tolerance"]),
            "custom_numpy": comparison(receiver["custom_first_gradient"], receiver["numpy_first_gradient"],
                                       protocol["inverse_gradient_absolute_tolerance"])}
        checks["receiver"] = receiver["pass"] and all(item["pass"] for item in receiver_rows.values())
        checks["first_order_only"] = receiver["higher_order_gradient_support"] is False
        review["receiver_recalculated"] = receiver_rows
        checks["anchor_edges"] = data["anchor_and_edges"]["pass"] and guards(data["anchor_and_edges"]["edge_guard"], 2, 1, 2)["pass"]
        models = {row["name"]: row for row in data["model_blocks"]}
        checks["all_models"] = set(models) == set(protocol["parameter_counts"])
        for name, count in protocol["parameter_counts"].items():
            row = models[name]
            checks["model_"+name] = row["parameters"] == count and row["expected"] == count and row["pass"] and row["optimizer_updates"] == 0
            if name in ("hcsn", "linearized_hcsn"):
                checks["model_"+name] &= guards(row["guard"], 96, 2, 8)["pass"]
        benchmarks = {}
        spec = protocol["benchmark"]
        for mode in ("financial", "linearized"):
            row = data["benchmark_"+mode]
            cost_runs = row["runs"]
            local = [guards(run["diagnostics"], spec["frames"]*spec["substeps"], spec["batch"], spec["cells"])
                     for run in cost_runs]
            kept = [run["seconds"] for run in cost_runs if not run["warmup"]]
            checks["benchmark_"+mode] = (row["pass"] and row["specification"] == spec
                and len(cost_runs) == spec["warmups"]+spec["repeats"] and len(kept) == spec["repeats"]
                and all(item["pass"] for item in local) and all(value > 0 for value in kept)
                and row["optimizer_updates"] == 0)
            benchmarks[mode] = {"retained_seconds": kept, "median_seconds": float(np.median(kept)),
                "guard_recalculation": local, "peak_rss_cumulative_bytes": max(run["process_peak_rss_bytes_cumulative"] for run in cost_runs)}
        review["benchmarks"] = benchmarks
    review["pass"] = all(checks.values())
    with args.output.open("x") as stream:
        json.dump(review, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"output": str(args.output), "pass": review["pass"], "checks": checks}, indent=2))
    if not review["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
