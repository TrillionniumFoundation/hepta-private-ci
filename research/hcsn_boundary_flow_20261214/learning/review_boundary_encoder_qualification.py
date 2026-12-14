"""Read-only qualification review with an independent scalar boundary formula."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from numpy.polynomial.chebyshev import chebder, chebval

from review_vectorized_torch_qualification import guards, comparison, finite_tree

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL_SHA = "d538047a665ec667e00539e54d194fdb81d43f06941a1cb37885483739bbea1e"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def array_sha(value):
    return hashlib.sha256(np.ascontiguousarray(value, dtype=np.float64).tobytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, default=Path(__file__).with_name("boundary_encoder_qualification_protocol_v1.json"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("fresh independent review output required")
    protocol = json.loads(args.protocol.read_text())
    result = json.loads(args.result.read_text())
    finite_tree(result)
    checks = {"protocol_identity": sha(args.protocol) == PROTOCOL_SHA,
              "official_protocol_identity": result["protocol_sha256"] == PROTOCOL_SHA,
              "source_identity": all(sha(ROOT/name) == expected for name, expected in protocol["source_sha256"].items()),
              "official_source_identity": result["source_sha256"] == protocol["source_sha256"],
              "original_complete": result["complete"], "original_pass": result["pass"],
              "no_optimizer": result["optimizer_updates"] == 0,
              "no_real_data": result["real_dataset_opened"] is False,
              "cpu_fp64_one_thread": result["runtime"]["device"] == "cpu" and result["runtime"]["dtype"] == "float64"
                 and result["runtime"]["threads"] == 1}
    review = {"schema": "hcsn-boundary-encoder-qualification-review-v1",
              "result_sha256": sha(args.result), "protocol_sha256": sha(args.protocol),
              "review_source_sha256": sha(__file__),
              "guard_helper_sha256": sha(Path(__file__).with_name("review_vectorized_torch_qualification.py")),
              "checks": checks, "torch_or_rollout_executed": False,
              "scope": "Independent NumPy Chebyshev scalar boundary and first-derivative evaluation plus recomputation of retained directional products, finite-difference arithmetic, guards, operation counts and costs. No rerun of Torch, encoder optimization or retained full primal candidate trajectories."}
    if result["complete"]:
        data = result["results"]
        table = json.loads((ROOT/"reference/liquidity_field_table_v1.json").read_text())
        beta = np.asarray(table["chebyshev_coefficients"], dtype=float)[:, 0]
        z = np.asarray(protocol["message_z"])
        tangent = np.tanh(z)
        argument = .0004*tangent/table["liquidity_half"]
        own_value = chebval(argument, beta)/.001
        own_derivative = chebval(argument, chebder(beta))*.0004/table["liquidity_half"]/.001*(1-tangent*tangent)
        gradient = np.zeros((1, len(z), 4))
        gradient[..., 2] = own_derivative
        sender = data["message"]
        message_checks = {
            "torch_value": comparison(sender["torch_message"], own_value[None], protocol["message_value_tolerance"]),
            "torch_complete_state_gradient": comparison(sender["torch_state_gradient"], gradient, protocol["message_derivative_tolerance"]),
            "retained_numpy_value": comparison(sender["numpy_message"], own_value, protocol["message_value_tolerance"]),
            "retained_numpy_z_gradient": comparison(sender["numpy_z_derivative"], own_derivative, protocol["message_derivative_tolerance"])}
        checks["independent_sender_scalar"] = all(value["pass"] for value in message_checks.values()) and sender["pass"]
        review["independent_sender"] = {"comparisons": message_checks, "own_message": own_value.tolist(),
                                         "own_z_derivative": own_derivative.tolist()}
        identity = data["initialization"]
        hashes = identity["parameter_sha256"]
        checks["initialization_record"] = (identity["pass"] and all(identity["same_parameter_values"].values())
            and all(value == 858 for value in identity["parameter_counts"].values())
            and hashes["hcsn"] == hashes["linearized_hcsn"] == hashes["lif"]
            and identity["layouts"]["hcsn"] == identity["layouts"]["linearized_hcsn"] == identity["layouts"]["lif"])
        reviews, benchmarks = {}, {}
        total_inverses = 0
        for name in ("hcsn", "linearized_hcsn"):
            row = data[name+"_directions"]
            parameter_gradient = np.asarray(row["parameter_gradient"], dtype=float)
            input_gradient = np.asarray(row["input_gradient"], dtype=float)
            if parameter_gradient.shape != (858,) or input_gradient.shape != (2, 6, 16):
                raise ValueError("full858-parameter and192-input gradient arrays required")
            local = {"baseline_guards": guards(row["baseline_diagnostics"], 96, 2, 16)["pass"],
                     "parameter_count": row["parameter_count"] == 858,
                     "input_identity": row["input_sha256"] == array_sha(protocol["features"]),
                     "no_optimizer": row["optimizer_updates"] == 0,
                     "original_pass": row["pass"]}
            total_inverses += 3*96*2*16
            comparisons = []
            expected_pairs = {(index, axis) for index in range(2) for axis in ("parameters", "inputs")}
            seen = set()
            for candidate in row["direction_checks"]:
                index, axis = candidate["direction"], candidate["axis"]
                pair = (index, axis)
                if pair in seen or pair not in expected_pairs:
                    raise ValueError("duplicate or unexpected derivative direction")
                seen.add(pair)
                vector = np.asarray(protocol["directions"][index][axis])
                if axis == "inputs":
                    vector = vector.reshape(2, 6, 16)
                actual = float(np.sum((parameter_gradient if axis == "parameters" else input_gradient)*vector))
                positive, negative = candidate["candidates"]
                signs_match = positive["sign"] == 1 and negative["sign"] == -1
                expected = (positive["loss"]-negative["loss"])/(2*protocol["finite_difference_step"])
                own = comparison(actual, expected, protocol["gradient_absolute_tolerance"], protocol["gradient_relative_tolerance"])
                candidate_checks = {"unit_direction": abs(float(np.linalg.norm(vector.ravel()))-1.) <= 5e-15,
                    "direction_identity": candidate["direction_sha256"] == array_sha(vector),
                    "dot_product_exact": actual == candidate["actual_bp_dot"],
                    "finite_difference_arithmetic_exact": expected == candidate["complete_primal_central"],
                    "original_comparison_exact": own == candidate["check"], "signs_match": signs_match,
                    "positive_guard": guards(positive["diagnostics"], 96, 2, 16)["pass"],
                    "negative_guard": guards(negative["diagnostics"], 96, 2, 16)["pass"],
                    "derivative_within_budget": own["pass"]}
                total_inverses += 2*3*96*2*16
                comparisons.append({"direction": index, "axis": axis, "comparison": own,
                                    "checks": candidate_checks, "pass": all(candidate_checks.values())})
            local["all_directions_exactly_once"] = seen == expected_pairs
            local["all_comparisons"] = all(item["pass"] for item in comparisons)
            checks[name+"_directions"] = all(local.values())
            reviews[name] = {"checks": local, "comparisons": comparisons}
            bench = data[name+"_benchmark"]
            runs, spec = bench["runs"], protocol["benchmark"]
            benchmark_guards = [guards(run["diagnostics"], 96, 32, 16) for run in runs]
            kept = [run["seconds"] for run in runs if not run["warmup"]]
            checks[name+"_benchmark"] = (bench["pass"] and bench["specification"] == spec
                and len(runs) == 3 and len(kept) == 2 and all(value > 0 for value in kept)
                and all(item["pass"] for item in benchmark_guards)
                and all(run["parameter_count"] == 858 for run in runs) and bench["optimizer_updates"] == 0)
            total_inverses += len(runs)*3*96*32*16
            benchmarks[name] = {"retained_seconds": kept, "median_seconds": float(np.median(kept)),
                "all_run_guards": benchmark_guards,
                "cumulative_peak_rss_bytes": max(run["process_peak_rss_bytes_cumulative"] for run in runs),
                "synthetic_downcrossings": [run["synthetic_downcrossings"] for run in runs]}
        review.update(directions=reviews, benchmarks=benchmarks,
                      audited_inverse_evaluations=total_inverses, audited_newton_iterations=6*total_inverses)
    review["pass"] = all(checks.values())
    with args.output.open("x") as stream:
        json.dump(review, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"output": str(args.output), "pass": review["pass"], "checks": checks}, indent=2))
    if not review["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
