"""Frozen synthetic qualification entry point. No benchmark path is accepted."""
import argparse
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback
import numpy as np
import mpmath
from PIL import __version__ as pillow_version

import all_boundary_study as study
from base_dependencies import adam, fixture
import qualification_checks as checks
import qualification_execution as execution
import qualification_training as training
from train_all_boundary_study import ensure_threads


def main():
    ensure_threads()
    parser = argparse.ArgumentParser()
    parser.add_argument("--teacher", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    for name in ("execution", "resume", "candidate_union"):
        (args.output/name).mkdir()
    started, sources = time.perf_counter(), study.source_identity()
    result = {"schema": "hepta.all-boundary-qvi.synthetic-qualification.v1", "status": "running",
              "benchmark_rows_read": 0, "source_sha256": sources, "teacher_sha256": adam.sha(args.teacher),
              "environment": {"python": sys.version, "numpy": np.__version__, "mpmath": mpmath.__version__,
                              "pillow": pillow_version, "platform": platform.platform(),
                              "threads": {k: os.environ.get(k) for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}}}
    phase = "fixture"
    try:
        p, observed, labels, targets, mean = fixture.fixture(args.teacher)
        np.savez_compressed(args.output/"synthetic_fixture.npz", **p, observed=observed,
                            labels=labels, targets=targets, mean=mean)
        phase = "complete_derivatives"
        result[phase] = checks.complete_derivatives(p, observed, labels, targets, mean)
        print(json.dumps({"completed": phase, "central_comparisons": 172}), flush=True)
        phase = "omitted_paths"
        result[phase] = checks.omitted_paths(p, observed, labels, targets, mean)
        phase = "saturated_encoder"
        result[phase] = checks.saturated_encoder_checks(p["body"])
        phase = "lazy_execution"
        result[phase] = execution.execute_cases(p, observed, mean, args.output/"execution")
        print(json.dumps({"completed": phase, "cases": 20, "rejections": 8}), flush=True)
        phase = "parameter_mapping"
        mapped, result[phase] = training.map_qualification(p, observed, mean)
        phase = "full_resume"
        _, result[phase] = training.resume_qualification(p, observed, labels, targets, mean, args.output/"resume")
        print(json.dumps({"completed": phase, "updates_per_run": 240}), flush=True)
        phase = "candidate_union"
        batch = {"observed": observed[:1], "labels": labels[:1], "targets": targets[:1],
                 "mean": mean, "indices": np.array([0])}
        result[phase] = training.candidate_union(p, mapped, batch, args.output/"candidate_union")
        if study.source_identity() != sources:
            raise AssertionError("scientific source changed during qualification")
        result["status"] = "passed"
    except Exception as error:
        result.update(status="failed", phase=phase, error=repr(error), traceback=traceback.format_exc())
        raise
    finally:
        result["wall_seconds"] = time.perf_counter()-started
        result["artifacts"] = {str(p.relative_to(args.output)): adam.sha(p)
                               for p in sorted(args.output.rglob("*")) if p.is_file()}
        (args.output/"qualification.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
        print(json.dumps({k: result[k] for k in ("schema", "status", "benchmark_rows_read", "wall_seconds")}), flush=True)


if __name__ == "__main__":
    main()
