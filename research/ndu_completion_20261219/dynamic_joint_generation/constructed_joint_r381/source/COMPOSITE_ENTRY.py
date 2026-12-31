"""Frozen joint-process entry; -I -B with site and one model-type loader."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
ORIGINAL = "research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1"
CONTENT = "research/ndu_portfolio_continuation_20261229/natural_inputs/content_ndu_gradient_v1"
INPUT_SHA = "c17e123ebb9951eeb019404fb664f20fda1a2b249a90a6d388ffe68f5b29013b"


def own_sources(expected_sha):
    raw = (HERE / "JOINT_SOURCE_FREEZE.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha:
        raise ValueError("externally frozen joint source manifest")
    freeze = json.loads(raw)
    if freeze["schema"] != "hepta.constructed-joint.source-freeze.v1":
        raise ValueError("joint freeze version")
    observed = {}
    for name, expected in freeze["files"].items():
        path = HERE / name
        if Path(name).name != name or path.is_symlink() or not path.is_file():
            raise ValueError("flat regular own source")
        data = path.read_bytes()
        actual = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        if actual != expected or not 0 < len(data) <= 262144:
            raise ValueError("frozen own source changed: " + name)
        observed[name] = actual
    if ("COMPOSITE_ENTRY.py" not in observed
            or sum(v["bytes"] for v in observed.values()) > 2 * 1024 * 1024):
        raise ValueError("complete bounded entry package")
    if {p.name for p in HERE.glob("*.py")} != {n for n in observed if n.endswith(".py")}:
        raise ValueError("unfrozen Python beside the entry")
    return observed


def main():
    parser = argparse.ArgumentParser()
    for name in ("repo", "inputs", "input-manifest-sha256", "source-freeze",
                 "freeze-sha256", "joint-freeze-sha256", "expected-torch",
                 "expected-python", "output", "joint-private-root",
                 "joint-input-manifest-sha256"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    started = time.monotonic()
    if (args.input_manifest_sha256 != INPUT_SHA or sys.flags.isolated != 1
            or sys.flags.no_site != 0 or not sys.dont_write_bytecode):
        raise ValueError("unchanged original14 and isolated Torch site contract")
    own_before = own_sources(args.joint_freeze_sha256)
    repo = Path(args.repo).resolve()
    sys.path.insert(0, str(repo / CONTENT))
    sys.path.insert(0, str(repo / ORIGINAL))
    sys.path.insert(0, str(HERE))
    from training_environment import sources, environment
    original_before = sources(repo, args.source_freeze, args.freeze_sha256)
    contract = json.loads((HERE / "JOINT_ENVIRONMENT.json").read_bytes())
    if (args.expected_python != contract["expected_python"]
            or args.expected_torch != contract["expected_torch"]):
        raise ValueError("expected versions are frozen, never filled from observations")
    observed = environment(args.expected_torch, args.expected_python)
    import numpy
    import sysconfig
    import torch
    version_raw = (Path(torch.__file__).resolve().parent / "version.py").read_bytes()
    version_pin = {"bytes": len(version_raw),
                   "sha256": hashlib.sha256(version_raw).hexdigest()}
    if (observed["torch_git"] != contract["expected_torch_git"]
            or str(numpy.__version__) != contract["numpy"]
            or sysconfig.get_config_var("SOABI") != contract["SOABI"]
            or version_pin != contract["torch_version_source"]):
        raise ValueError("exact independently frozen CPU214 runtime identity")
    observed["frozen_extra_identity"] = {
        "numpy": str(numpy.__version__), "SOABI": sysconfig.get_config_var("SOABI"),
        "torch_version_source": version_pin}
    from joint_experiment import run
    from composite_deterministic_oracle import evaluate_deterministic_oracle
    report = run(args, original_before, own_before, observed, started,
                 lambda: own_sources(args.joint_freeze_sha256),
                 evaluate_deterministic_oracle)
    if report.get("final_write_error") is not None:
        failure = {k: report.get(k) for k in ("status", "passed", "primary_error",
            "integrity_errors", "final_write_error", "contexts_started", "contexts_completed")}
        failure["schema"] = "hepta.constructed-joint.final-retention-failure.v1"
        raw = (json.dumps(failure, sort_keys=True, allow_nan=False) + "\n").encode()
        if len(raw) > 65536:
            raw = (json.dumps({"schema": failure["schema"], "passed": False,
                "primary_error": failure["primary_error"],
                "final_write_error": failure["final_write_error"],
                "full_integrity_errors_unavailable_on_stdout": True}) + "\n").encode()
        sys.stderr.buffer.write(raw)
        sys.stderr.buffer.flush()
        return 1
    result_raw = (Path(args.output) / "RESULT.json").read_bytes()
    if len(result_raw) > 1024 * 1024:
        raise ValueError("bounded complete scientific RESULT")
    receipt = {"schema": "hepta.constructed-joint.entry.v1",
        "status": report["status"], "passed": report["passed"],
        "contexts_completed": report["contexts_completed"], "parameter_updates": 0,
        "result": {"bytes": len(result_raw),
                   "sha256": hashlib.sha256(result_raw).hexdigest()}}
    print(json.dumps(receipt, sort_keys=True, allow_nan=False))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except BaseException as error:
        failure = {"schema": "hepta.constructed-joint.bootstrap-failure.v1",
            "type": type(error).__name__, "message": str(error)[:2048],
            "traceback": traceback.format_exc()[-16384:],
            "unknown_partial_science_not_inferred_zero": True}
        try:
            data = (json.dumps(failure, sort_keys=True) + "\n").encode()
            with (Path.cwd() / "JOINT_BOOTSTRAP_FAILURE.json").open("xb") as target:
                target.write(data)
                target.flush()
                os.fsync(target.fileno())
        except BaseException as keep:
            failure["failure_retention_error"] = str(keep)[:2048]
        print(json.dumps(failure, sort_keys=True), file=sys.stderr, flush=True)
        raise
