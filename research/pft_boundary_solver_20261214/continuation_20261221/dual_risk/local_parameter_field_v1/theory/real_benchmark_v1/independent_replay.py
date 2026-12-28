"""Read saved coefficient results only; do not import or call a solver."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import numpy as np
from scipy.special import expit


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    assert not args.output.exists()
    folder = args.root / "theory/real_benchmark_v1"
    result_path = folder / "public_v1/PUBLIC_RESULTS.json"
    raw = result_path.read_bytes()
    assert sha(raw) == "b0b8da013662c2d9fcd636b3d477aa47c449e315e1743d484accae77f0c08a2d"
    saved = json.loads(raw)
    protocol = json.loads((folder / "PROTOCOL.json").read_bytes())
    quality = protocol["quality"]
    before = {name: sha((args.root / name).read_bytes()) for name in saved["inputs"]["frozen_sha256"]}
    assert before == saved["inputs"]["frozen_sha256"]
    with np.load(args.root / "cloud_fit_v1/run_v1/FIELD.npz", allow_pickle=False) as data:
        q, margins = data["norms2"], data["margins"]
    d = np.sqrt(q)
    for name, values in (("q", q), ("s", margins), ("d", d)):
        assert sha(values.tobytes()) == saved["inputs"]["array_sha256"][name]
    alpha = saved["inputs"]["alpha"]
    assert alpha == json.loads((args.root / "cloud_fit_v1/run_v1/RESULTS.json").read_bytes())["alpha"]
    reviewed = []
    for item in saved["methods"] + saved["historical_slsqp_cross_run_only"]:
        expected = item.get("independent_assessment", item.get("assessment"))
        b = np.array(item["scaled_coefficients_b"], dtype=np.float64)
        lam = expected["multiplier"]
        assert np.isfinite(b).all() and math.isfinite(lam) and lam >= 0
        x = margins - d * b
        loss = float(np.logaddexp(0., x).sum())
        energy = .5 * float(np.dot(b, b))
        gradient = b - lam * (d * expit(x))
        lower = energy + lam * (loss - alpha) - .5 * float(np.dot(gradient, gradient))
        gap = energy - lower
        relgap = gap / max(abs(energy), 1e-30)
        residual = float(np.max(np.abs(gradient)))
        checks = {"loss_violation_within_numerical_comparison_tolerance": loss-alpha <= quality["absolute_loss_violation_max"],
                  "coordinates_nonnegative_within_numerical_comparison_tolerance": float(b.min()) >= quality["minimum_coordinate_min"],
                  "stationarity_small": residual <= quality["stationarity_inf_max"],
                  "relative_gap_small": -1e-10 <= relgap <= quality["relative_primal_dual_gap_max"]}
        numbers = {"loss": loss, "energy": energy, "floating_dual_lower": lower,
                   "floating_primal_dual_gap": gap, "floating_relative_gap": relgap,
                   "stationarity_inf": residual, "path_probability": math.exp(-loss)}
        errors = {k: abs(v-expected[k]) for k, v in numbers.items()}
        agreement = (max(errors.values()) <= 1e-12 and checks == expected["checks"]
                     and all(checks.values()) == expected["quality_pass"]
                     and (loss <= alpha) == expected["strict_loss_feasible"])
        scalar_loss = math.fsum(t + math.log1p(math.exp(-t)) if t >= 0 else math.log1p(math.exp(t)) for t in map(float, x))
        reviewed.append({"method": item["method"], "numbers": numbers, "maximum_report_difference": max(errors.values()),
                         "checks": checks, "all_reported_gates_agree": agreement,
                         "numpy_replay_strict_feasible": loss <= alpha,
                         "original_strict_feasible": expected["strict_loss_feasible"],
                         "independent_scalar_fsum_loss": scalar_loss,
                         "scalar_fsum_loss_minus_alpha": scalar_loss-alpha,
                         "scalar_fsum_does_not_replace_frozen_numpy_gate": True})
    newton, monotone = saved["methods"]
    for item in saved["methods"]:
        assert json.loads((folder / "public_v1" / (item["method"] + ".json")).read_bytes()) == item
        assert item["attempt"] == 1 and item["joint_acceptance"] and item["completed"]
    nc, mc = newton["algorithm_counters"], monotone["algorithm_counters"]
    counter_checks = {
        "two_unique_attempted_solves": saved["attempted_coefficient_solver_calls"] == 2,
        "newton_scalar_vector_accounting": nc["inner_scalar_evaluations"] == 33 * nc["inner_vector_evaluations"],
        "newton_lambda_accounting": nc["lambda_evaluations"] == nc["outer_evaluations"] + nc["bracket_evaluations"],
        "newton_attempted_successful_lambda_accounting": nc["lambda_attempts"] == nc["lambda_evaluations"],
        "monotone_bisection_accounting": mc["local_scalar_bisection_steps"] == 33 * 80 * (mc["bracket_evaluations"] + mc["dual_evaluations"]),
        "monotone_outer_accounting": mc["dual_evaluations"] == 81,
        "no_model_or_parameter_work": all(saved[k] == 0 for k in ("backbone_evaluations", "model_parameter_writes", "new_panel_reads", "autograd_gradient_calls")),
    }
    assert all(counter_checks.values())
    assert all(sha((args.root / name).read_bytes()) == value for name, value in before.items())
    assert result_path.read_bytes() == raw
    result = {"schema": "pft.coefficient-benchmark.independent-replay.v1", "completed": True,
              "source_sha256": sha(Path(__file__).read_bytes()), "public_results_sha256": sha(raw),
              "original_inputs_unchanged": True, "all_checks_passed": all(v["all_reported_gates_agree"] for v in reviewed), "reviewed": reviewed, "counter_consistency": counter_checks,
              "counter_scope": "Saved aggregate consistency and source contract, not a new instrumentation trace.",
              "solver_calls": 0, "model_calls": 0, "new_data_reads": 0, "candidate_changes": 0,
              "scope": "Ordinary F64 diagnostics only; no interval enclosure, solver rerun or statistical speedup claim."}
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2); stream.write("\n")
    print(json.dumps({"completed": True, "all_checks_passed": result["all_checks_passed"], "methods_reviewed": len(reviewed), "sha256": sha(args.output.read_bytes()), "solver_calls": 0}))


if __name__ == "__main__":
    main()
