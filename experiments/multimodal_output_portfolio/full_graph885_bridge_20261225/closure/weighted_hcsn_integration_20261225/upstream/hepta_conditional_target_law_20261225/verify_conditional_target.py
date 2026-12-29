"""First, bounded synthetic qualification; no benchmark or realized target input."""
import argparse
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback

if any(os.environ.get(k) != "1" for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")):
    raise ValueError("thread settings must equal 1 before numerical imports")

import numpy as np
from conditional_dependencies import fixture, sha, source_identity
from conditional_qualification_support import generic_law
import qualification_terminal
import qualification_full
import qualification_laws


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--teacher", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started, sources = time.perf_counter(), source_identity()
    result = {"schema": "hepta.conditional-target.innovation-ndu.synthetic-qualification.v1",
        "status": "running", "source_sha256": sources, "teacher_sha256": sha(args.teacher),
        "benchmark_rows_read": 0, "private_media_read": False, "optimizer_updates": 0,
        "environment": {"python": sys.version, "numpy": np.__version__, "platform": platform.platform()}}
    phase = "declared_law_fixture"
    try:
        parameters, observed, labels, target, mean = fixture.fixture(args.teacher)
        law = generic_law(observed)
        np.savez_compressed(args.output/"synthetic_fixture.npz", **parameters, observed=observed,
            public_regression_labels=labels, public_regression_target=target, mean=mean,
            declared_target_probabilities=law.probabilities, declared_target_labels=law.labels,
            declared_target_images=law.images)
        phase = "singleton_regression"
        result[phase] = qualification_full.singleton(parameters, observed, mean, labels, target)
        phase = "local_terminal"
        result[phase] = qualification_terminal.local_checks(observed)
        phase = "analytic_examples"
        result[phase] = qualification_terminal.examples()
        phase = "complete_physical_and_law_vjp"
        tree, objective, gradient, input_bar, law_bar, report = qualification_full.complete(
            parameters, observed, mean, law, args.output)
        result[phase] = report
        print(json.dumps({"completed": phase, "state_nodes": 21, "full_parameter_input_checks": 36,
                          "full_law_checks": 8}), flush=True)
        phase = "negative_controls"
        result[phase] = qualification_laws.negatives(tree, objective, gradient, input_bar, mean)
        phase = "frozen_map_total_input"
        map_tree, map_value, map_bars, map_partial, report = qualification_laws.total_map(
            parameters, observed, mean, args.output)
        result[phase] = report
        phase = "information_and_transfer"
        result[phase] = qualification_laws.information_and_transfer(tree, objective, gradient,
            input_bar, mean, map_tree, map_bars, map_partial)
        if source_identity() != sources:
            raise AssertionError("scientific sources changed during qualification")
        result.update(status="passed", local_central_comparisons=58,
            full_parameter_and_fixed_input_comparisons=36, full_law_comparisons=8,
            negative_control_comparisons=4, frozen_law_map_input_comparisons=6,
            fixed_total_central_comparisons=112, synthetic_contexts=3,
            realized_unknown_target_rows_consumed=0, declared_law_is_learned_real_posterior=False,
            continuous_limit_claim=False, benchmark_training_or_generalization_claim=False,
            global_optimality_claim=False)
    except Exception as error:
        result.update(status="failed", failed_phase=phase, error=repr(error), traceback=traceback.format_exc())
        raise
    finally:
        result["wall_seconds"] = time.perf_counter()-started
        result["artifacts"] = {str(p.relative_to(args.output)): sha(p)
                               for p in sorted(args.output.rglob("*")) if p.is_file()}
        (args.output/"qualification.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
        print(json.dumps({k: result[k] for k in ("schema", "status", "benchmark_rows_read", "wall_seconds")}), flush=True)


if __name__ == "__main__":
    main()
