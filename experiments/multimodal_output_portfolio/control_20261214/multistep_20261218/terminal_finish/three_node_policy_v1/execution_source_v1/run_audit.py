"""Standalone high-precision audit; never import a producer target or execute a fit."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal, localcontext
import hashlib
import json
import os
from pathlib import Path
import platform
import signal
import sys
import traceback

import numpy as np
import audit_data
import audit_training
import audit_replay


def write(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def execute(output):
    here, core = Path(__file__).resolve().parent, Path(__file__).resolve().parent.parent
    config = json.loads((here / "EXECUTION_PROTOCOL.json").read_text())
    output = Path(output).resolve()
    result = {"schema": "hepta.three-node-independent-decimal-audit.v1",
              "complete": False, "fatal": None, "failures": [], "counts": {},
              "started_utc": datetime.now(timezone.utc).isoformat(),
              "source_commit": config["core_source_commit"], "model_calls": 0,
              "fit_calls": 0, "producer_imported": False, "decimal_precision": 70}
    counts, errors = Counter(), []
    log = (output / "AUDIT_CASES.jsonl").open("x")
    def check(kind, passed, evidence):
        row = {"kind": kind, "passed": bool(passed), **evidence}
        counts[kind] += 1
        if not passed:
            result["failures"].append(row)
        for key, value in evidence.items():
            if key.endswith("error") and isinstance(value, (int, float)):
                errors.append(abs(value))
        log.write(json.dumps(row, allow_nan=False) + "\n")
        log.flush()
        os.fsync(log.fileno())
    def alarm(signum, frame):
        raise TimeoutError("Frozen independent-audit wall budget exceeded")
    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(config["runtime"]["audit_wall_seconds"])
    try:
        if platform.python_version() != "3.12.16" or np.__version__ != "2.3.5":
            raise AssertionError("Exact registered Python and NumPy are required")
        forbidden = {"torch", "fit_heads", "policy", "policy_math", "observables",
                     "development_data", "development_quality", "development_evaluation", "replay"}
        if forbidden.intersection(sys.modules):
            raise AssertionError("An independent reader must not import producer modules")
        for name, digest in config["core_sha256"].items():
            if sha(core / name) != digest:
                raise AssertionError("Frozen core identity differs")
        for name, digest in config["execution_sha256"].items():
            if sha(here / name) != digest:
                raise AssertionError("Frozen execution identity differs")
        training = json.loads((output / "TRAINING_RESULT.json").read_text())
        if not training["complete"] or training["fatal"]:
            raise AssertionError("A completed immutable training result is required")
        with localcontext() as context:
            context.prec = 70
            observations, qualities, spec = audit_data.read(core)
            detail = audit_training.inspect(output, observations, qualities, check,
                                            Decimal(str(config["scalar_tolerance"])))
            policy = detail.pop("policy")
            result["training_audit"] = detail
            result["replay_audit"] = audit_replay.inspect(
                output, observations, qualities, policy, check,
                Decimal(str(config["scalar_tolerance"])))
        with np.load(output / "FIT_ARRAYS.npz", allow_pickle=False) as arrays:
            head0, head1 = arrays["head0"], arrays["head1"]
            arrays_equal = head0.tolist() == policy["head0"] and head1.tolist() == policy["head1"]
            coefficient_sha = hashlib.sha256(head0.tobytes()+head1.tobytes()).hexdigest()
        sources_equal = all(sha(core/name)==digest for name,digest in config["core_sha256"].items())
        execution_equal = all(sha(here/name)==digest for name,digest in config["execution_sha256"].items())
        inputs_equal = all(sha(Path(row["path"]))==row["sha256"] for row in spec["files"].values())
        check("source_binding", sources_equal and execution_equal and inputs_equal and arrays_equal
              and coefficient_sha == policy["coefficient_sha256"] == training["coefficient_sha256"],
              {"coefficient_sha256": coefficient_sha, "core_unchanged": sources_equal,
               "execution_unchanged": execution_equal, "old_inputs_unchanged": inputs_equal})
        if dict(counts) != config["expected_audit_counts"]:
            raise AssertionError("Predeclared independent audit counts differ")
        result["complete"] = not result["failures"]
    except BaseException:
        result["fatal"] = traceback.format_exc()
    finally:
        signal.alarm(0)
        log.close()
        result["counts"] = dict(counts)
        result["checks"] = sum(counts.values())
        result["max_scalar_error"] = max(errors, default=0)
        result["completed_utc"] = datetime.now(timezone.utc).isoformat()
        result["cases_sha256"] = sha(output / "AUDIT_CASES.jsonl")
        write(output / "AUDIT_RESULT.json", result)
    print(json.dumps({"complete": result["complete"], "checks": result["checks"],
                      "failures": len(result["failures"]), "fatal": result["fatal"],
                      "max_scalar_error": result["max_scalar_error"]}), flush=True)
    return 0 if result["complete"] else 4


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    raise SystemExit(execute(parser.parse_args().output))
