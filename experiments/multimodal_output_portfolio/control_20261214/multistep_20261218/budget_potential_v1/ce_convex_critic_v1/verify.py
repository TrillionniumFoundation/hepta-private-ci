"""Once-only four-profile experiment; its external wrapper owns resource limits."""

import argparse
from datetime import datetime, timezone
import hashlib
import importlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
import traceback

HERE = Path(__file__).resolve().parent


def admission(binding_file, source_commit):
    protocol_raw = (HERE / "PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_raw)
    binding = json.loads(Path(binding_file).read_bytes())
    if binding["source_commit"] != source_commit or len(source_commit) != 40:
        raise ValueError("Frozen scientific commit binding required")
    if hashlib.sha256(protocol_raw).hexdigest() != binding["protocol_sha256"]:
        raise ValueError("Protocol identity differs from execution binding")
    if platform.python_version() != protocol["runtime"]["python"]:
        raise ValueError("Prospective exact Python contract differs")
    if binding["python"] != platform.python_version():
        raise ValueError("Execution Python identity differs")
    for name, expected in protocol["source_files"].items():
        raw = (HERE / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected["sha256"]:
            raise ValueError("Frozen source differs: " + name)
    for name in (
        "OMP_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "MKL_NUM_THREADS",
        "VECLIB_MAXIMUM_THREADS",
        "NUMEXPR_NUM_THREADS",
    ):
        if os.environ.get(name) != "1":
            raise ValueError("Single-thread environment required: " + name)
    limits = {
        "cpu": resource.getrlimit(resource.RLIMIT_CPU),
        "address_space": resource.getrlimit(resource.RLIMIT_AS),
    }
    if limits["cpu"] != (60, 60) or limits["address_space"] != (536870912, 536870912):
        raise ValueError("Frozen external resource limits required")
    return protocol, binding, limits


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--execution-binding", required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    protocol, binding, limits = admission(args.execution_binding, args.source_commit)
    sys.path.insert(0, str(HERE))
    root = Path(args.output)
    root.mkdir(parents=True, exist_ok=False)
    from runtime_info import collect

    environment = collect(protocol["runtime"])
    with (root / "EXECUTION_ENVIRONMENT.json").open("x", encoding="utf-8") as handle:
        json.dump(environment, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    if not environment["compatible"]:
        raise ValueError(
            "Installed environment does not satisfy the frozen compatibility contract"
        )
    import numpy as np
    import mpmath as mp

    modules = {}
    for name in protocol["source_files"]:
        if name.endswith(".py") and name != "verify.py":
            module = importlib.import_module(name[:-3])
            if Path(module.__file__).resolve() != HERE / name:
                raise ValueError("Unexpected scientific module origin: " + name)
            modules[name] = str(Path(module.__file__).resolve())
    from records import Recorder, append, write_json
    from verify_components import verify_components
    from verify_fit import verify_fit
    from verify_policy import verify_policy

    mp.mp.dps = 70
    write_json(
        root / "ATTEMPT.json",
        {
            "started_utc": datetime.now(timezone.utc).isoformat(),
            "source_commit": args.source_commit,
            "execution_binding": binding,
            "python": platform.python_version(),
            "numpy": np.__version__,
            "mpmath": mp.__version__,
            "limits": limits,
            "module_origins": modules,
            "prospective_profiles": protocol["profiles"],
            "scientific_reruns": 0,
        },
    )
    recorder = Recorder(root / "CASES.jsonl")
    (root / "TRACE.jsonl").open("x", encoding="utf-8").close()
    fits, policies, exceptions = [], [], []
    try:
        verify_components(recorder)
        for profile in protocol["profiles"]:
            try:
                fit = verify_fit(
                    profile["kind"], profile["ridge"], profile["key"], root, recorder
                )
                fits.append(fit)
                policies.append(verify_policy(fit, root, recorder))
            except Exception:
                failure = {"fit": profile["key"], "traceback": traceback.format_exc()}
                append(root / "FAILURES.jsonl", failure)
                exceptions.append(failure)
    except Exception:
        failure = {"stage": "components_or_driver", "traceback": traceback.format_exc()}
        append(root / "FAILURES.jsonl", failure)
        exceptions.append(failure)
    observed = {
        "cases": recorder.cases,
        "numerical": recorder.numerical,
        "boolean": recorder.boolean,
        "kinds": recorder.kinds,
    }
    complete = observed == protocol["expected"]
    result = {
        "passed": complete and recorder.failed == 0 and not exceptions,
        "observed": observed,
        "expected": protocol["expected"],
        "failed_comparison_records": recorder.failed,
        "exceptions": exceptions,
        "completed_fits": fits,
        "policy_summaries": [
            {
                "fit": item["fit"],
                "maximum_grid_prediction_error": item["maximum_grid_prediction_error"],
                "maximum_actual_grid_regret": item["maximum_actual_grid_regret"],
                "whole_risk_bounds": item["whole_risk_bounds"],
            }
            for item in policies
        ],
        "maximum_absolute_comparison_error": mp.nstr(
            recorder.maximum_absolute_error, 75
        ),
        "finished_utc": datetime.now(timezone.utc).isoformat(),
        "model_forward_calls": 0,
        "new_content_seen": False,
        "sample_training": False,
        "backbone_weight_optimization": False,
    }
    write_json(root / "RESULT.json", result)
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
