"""Run the fixed synthetic qualification once, only after source publication."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import sys
import time
import traceback


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--published-source-ref", required=True)
    parser.add_argument("--reference-root", type=Path)
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{40}", args.published_source_ref):
        raise ValueError("An exact published Git source identity is required")
    if args.reference_root is not None:
        os.environ["HEPTA_SOLVER_REFERENCE_ROOT"] = str(args.reference_root.resolve())
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[name] = "1"
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    report = {"schema": "hepta.finite-terminal.synthetic-qualification.v1", "status": "running",
              "published_source_ref": args.published_source_ref,
              "started_utc": datetime.now(timezone.utc).isoformat(),
              "benchmark_rows_read": 0, "private_media_read": 0, "confirmation_rows_read": 0,
              "realized_unknown_target_rows_consumed": 0, "model_parameter_optimizer_updates": 0,
              "actual_QVI_state_evolution_executed": False, "actual_codecs_executed": 0,
              "declared_law_fitted_to_observations": False,
              "environment": {"python": sys.version, "platform": platform.platform(),
                              "thread_limits": {name: os.environ[name] for name in
                                                ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}}}
    def persist():
        report["wall_seconds"] = time.perf_counter()-started
        (args.output/"qualification.json").write_text(json.dumps(report, ensure_ascii=False,
                                                                indent=2, allow_nan=False)+"\n")
    try:
        import numpy as np
        import solver_reference as reference
        import solver_kernel as kernel
        from finite_qualification_gradients import run_checks as gradients
        from finite_qualification_bridge import run_checks as bridge
        from finite_qualification_contracts import run_checks as contracts
        from finite_qualification_admission import run_checks as admission
        report["environment"]["numpy"] = np.__version__
        identities = reference.source_identity()
        report["source_sha256"] = identities
        report["source_manifest_sha256"] = reference.sha(reference.HERE/"SOURCE_MANIFEST.json")
        snapshot_root = args.output/"source_snapshots"
        for name, (path, _) in reference.source_paths().items():
            if not name.startswith("../"):
                relative = Path("finite_terminal_solver_20261225")/name
            else:
                relative = Path(path).resolve().relative_to(reference.REFERENCE_PARENT)
            destination = snapshot_root/relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, destination)
        own_manifest = snapshot_root/"finite_terminal_solver_20261225/SOURCE_MANIFEST.json"
        shutil.copyfile(reference.HERE/"SOURCE_MANIFEST.json", own_manifest)
        counts = {"moment_evaluation_attempts": 0, "moment_evaluations_completed": 0,
                  "moment_support_visits_attempted": 0, "moment_support_visits_completed": 0,
                  "reverse_kernel_calls_completed": 0, "reverse_support_visits_completed": 0}
        original_evaluate, original_pullback = kernel.evaluate, kernel.pullback
        def counted_evaluate(problem, point):
            n, c, k, _ = problem.shape
            counts["moment_evaluation_attempts"] += 1
            counts["moment_support_visits_attempted"] += n*c*k
            value = original_evaluate(problem, point)
            counts["moment_evaluations_completed"] += 1
            counts["moment_support_visits_completed"] += n*c*k
            return value
        def counted_pullback(cache, value_bar, mean_bar):
            value = original_pullback(cache, value_bar, mean_bar)
            n, c, k, _ = cache.problem.shape
            counts["reverse_kernel_calls_completed"] += 1
            counts["reverse_support_visits_completed"] += n*c*k
            return value
        kernel.evaluate, kernel.pullback = counted_evaluate, counted_pullback
        report["measured_kernel_work"] = counts
        try:
            report["gradients"], result, bars = gradients()
            arrays = {"probabilities": result.problem.probabilities, "support": result.problem.support,
                      "coefficients": result.problem.coefficients, "weights": result.problem.weights,
                      "point_trace": np.stack([x.point for x in result.evaluations]),
                      "posterior_trace": np.stack([x.posterior for x in result.evaluations]),
                      "target_mean_trace": np.stack([x.target_mean for x in result.evaluations]),
                      "value_trace": np.stack([x.value for x in result.evaluations]),
                      "selected": result.selected, "selection_gap": result.selection_gap,
                      "residual_squared": result.residual_squared, "units": result.units, "fee": result.fee,
                      "initial_bar": bars.initial, "law_logits_bar": bars.law_logits,
                      "support_bar": bars.support, "coefficients_bar": bars.coefficients}
            np.savez_compressed(args.output/"finite_trace_and_gradient.npz", **arrays)
            persist()
            report["joint_law_bridge"], bridge_arrays = bridge()
            np.savez_compressed(args.output/"joint_law_bridge.npz", **bridge_arrays)
            persist()
            report["contracts"], wide = contracts()
            persist()
            report["admission"] = admission(wide)
            persist()
        finally:
            kernel.evaluate, kernel.pullback = original_evaluate, original_pullback
        comparison_rows = report["gradients"]["comparisons"]+report["joint_law_bridge"]["comparisons"]
        if len(comparison_rows) != 92:
            raise AssertionError("The frozen total of 92 central comparisons changed")
        if reference.source_identity() != identities:
            raise AssertionError("Source changed during the first qualification")
        report.update({"status": "passed", "fixed_central_comparisons": len(comparison_rows),
                       "maximum_scaled_direction_error": max(row["scaled_error"] for row in comparison_rows),
                       "pre_kernel_rejections": report["admission"]["pre_kernel_rejections"],
                       "numeric_rejections": len(report["admission"]["numeric_rejections"]),
                       "pinned_terminal_parity_calls": 1, "pinned_nonlinear_parent_calls": 2,
                       "exact_real_proof_is_not_a_complete_IEEE_certificate": True,
                       "finite_free_terminal_class_is_not_the_frozen_Hepta_head_class": True,
                       "no_benchmark_training_or_generalization_claim": True,
                       "no_continuation_advantage_claim": True})
        report["artifacts"] = {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                               for path in sorted(args.output.glob("*.npz"))}
        persist()
        print(json.dumps({"status": report["status"], "central_comparisons": 92,
                          "max_scaled_error": report["maximum_scaled_direction_error"],
                          "wall_seconds": report["wall_seconds"]}))
    except BaseException as exc:
        report["status"] = "failed"
        report["error"] = {"type": type(exc).__name__, "message": str(exc)}
        (args.output/"failure_traceback.txt").write_text(traceback.format_exc())
        persist()
        raise


if __name__ == "__main__":
    main()
