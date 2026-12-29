"""Single first synthetic qualification of the frozen real-QVI innovation graph."""
import argparse
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback
import numpy as np
import innovation_core as core
from innovation_dependencies import fixture, sha, source_identity
import qualification_math
import qualification_gradients


def main():
    if any(os.environ.get(k) != "1" for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")):
        raise ValueError("thread settings must equal 1 before numerical imports")
    parser = argparse.ArgumentParser()
    parser.add_argument("--teacher", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started, sources = time.perf_counter(), source_identity()
    result = {"schema": "hepta.public-goal.innovation-ndu.synthetic-qualification.v1",
        "status": "running", "source_sha256": sources, "teacher_sha256": sha(args.teacher),
        "benchmark_rows_read": 0, "private_media_read": False, "optimizer_updates": 0,
        "environment": {"python": sys.version, "numpy": np.__version__, "platform": platform.platform()}}
    phase = "public_synthetic_fixture"
    try:
        parameters, observed, labels, original_target, mean = fixture.fixture(args.teacher)
        public_image = original_target.copy()
        # Ex ante fixed visible-goal mismatch makes the direct copy VJP nonzero.
        public_image[:, core.VISIBLE] = .2+.6*(1-original_target[:, core.VISIBLE])
        goal = core.PublicGoal(labels, public_image)
        np.savez_compressed(args.output/"synthetic_fixture.npz", **parameters, observed=observed,
                            public_labels=labels, public_image=public_image, mean=mean)
        phase = "local_math"
        result[phase] = qualification_math.verify()
        phase = "full_physics_and_directions"
        tree, objective, gradient, input_bar, report = qualification_gradients.complete(
            parameters, observed, mean, goal, args.output)
        result[phase] = report
        print(json.dumps({"completed": phase, "state_nodes": 21, "full_central_comparisons": 36}), flush=True)
        phase = "omissions"
        result[phase] = qualification_gradients.omissions(tree, objective, gradient, input_bar, mean)
        phase = "information_and_identity"
        result[phase] = qualification_gradients.information_and_identity(tree, objective, mean)
        if source_identity() != sources:
            raise AssertionError("scientific sources changed during qualification")
        result.update(status="passed", local_central_comparisons=98, full_central_comparisons=48,
                      fixed_total_central_comparisons=146, public_goal_rows=3,
                      unknown_target_online_utility_claim=False, continuous_limit_claim=False,
                      benchmark_training_or_generalization_claim=False, global_optimality_claim=False)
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
