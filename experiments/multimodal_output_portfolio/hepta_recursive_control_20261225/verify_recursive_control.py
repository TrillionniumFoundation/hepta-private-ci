"""First frozen synthetic qualification only; no benchmark argument exists."""
import argparse
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback
import numpy as np
from dependencies import fixture, sha, source_identity
import qualification_gradients as checks
import qualification_math as finite


def main():
    if any(os.environ.get(k) != "1" for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")):
        raise ValueError("frozen thread settings must equal1 before NumPy import")
    parser = argparse.ArgumentParser()
    parser.add_argument("--teacher", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started, sources = time.perf_counter(), source_identity()
    result = {"schema": "hepta.recursive-qvi.synthetic-qualification.v1", "status": "running",
              "source_sha256": sources, "teacher_sha256": sha(args.teacher),
              "benchmark_rows_read": 0, "optimizer_updates": 0,
              "environment": {"python": sys.version, "numpy": np.__version__, "platform": platform.platform()}}
    phase = "fixture"
    try:
        p, observed, labels, targets, mean = fixture.fixture(args.teacher)
        np.savez_compressed(args.output/"synthetic_fixture.npz", **p, observed=observed,
                            labels=labels, targets=targets, mean=mean)
        phase = "finite_recursive_examples"
        result[phase] = finite.verify()
        phase = "uniform_recovery_and_directions"
        result[phase] = checks.complete(p, observed, labels, targets, mean, args.output)
        print(json.dumps({"completed": phase, "central_comparisons": 28}), flush=True)
        phase = "omitted_chains"
        result[phase] = checks.omitted_paths(p, observed, labels, targets, mean)
        phase = "target_separation"
        result[phase] = checks.target_separation(p, observed, labels, targets, mean)
        if source_identity() != sources:
            raise AssertionError("scientific source changed during qualification")
        result.update(status="passed", central_comparisons=36,
                      global_optimality_claim=False, continuous_fbsde_equivalence_claim=False)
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
