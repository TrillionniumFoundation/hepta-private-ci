"""Explicit serialization-only recovery of the original saved-data verification."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time
import traceback
import argparse

START_WALL, START_CPU = time.perf_counter(), time.process_time()


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


class BoolDumpProxy:
    """Only the frozen verifier's module-local json.dump is adapted."""
    def __init__(self, original):
        self.original = original
        self.conversions = []

    def __getattr__(self, name):
        return getattr(self.original, name)

    def encode_default(self, value):
        import numpy as np
        if isinstance(value, np.bool_):
            result = bool(value)
            self.conversions.append({"from_type": type(value).__module__ + "." + type(value).__name__,
                                     "python_bool": result})
            return result
        raise TypeError("Unsupported JSON value remains rejected: " + type(value).__name__)

    def dump(self, value, handle, *args, **kwargs):
        require("default" not in kwargs, "UNEXPECTED_EXISTING_JSON_DEFAULT")
        return self.original.dump(value, handle, *args, default=self.encode_default, **kwargs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recovery-freeze", required=True)
    parser.add_argument("--recovery-commit", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    protocol = json.loads((root / "RECOVERY_PROTOCOL.json").read_text())
    freeze = json.loads(Path(args.recovery_freeze).read_text())
    require(freeze.get("schema") == "pft.hia.closed-loop-q32.recovery-freeze.v1", "RECOVERY_FREEZE_SCHEMA")
    require(freeze.get("git_commit") == args.recovery_commit and len(args.recovery_commit) == 40, "RECOVERY_GO")
    require(set(freeze.get("files", {})) == set(protocol["source_files"]), "RECOVERY_SOURCE_SET")
    for name in protocol["source_files"]:
        require(sha(root / name) == freeze["files"][name], "RECOVERY_SOURCE:" + name)
    original = Path(protocol["original_root"]).resolve()
    pins = {
        "FROZEN.json": protocol["original_frozen_sha256"],
        "source/verify_closedloop.py": protocol["original_verifier_sha256"],
        "results_v1/run/MANIFEST.json": protocol["original_run_manifest_sha256"],
        "results_v1/EXECUTION.json": protocol["original_execution_sha256"],
        "results_v1/INDEPENDENT.json": protocol["original_failed_report_sha256"],
        "results_v1/verify.stderr": protocol["original_verify_stderr_sha256"]}
    before = {}
    for relative, expected in pins.items():
        path = original / relative
        require(sha(path) == expected, "ORIGINAL_PIN:" + relative)
        before[str(path)] = expected
    old_freeze = json.loads((original / "FROZEN.json").read_text())
    require(old_freeze["git_commit"] == protocol["original_science_commit"], "ORIGINAL_COMMIT")
    for name, expected in old_freeze["files"].items():
        path = original / "source" / name
        require(sha(path) == expected, "ORIGINAL_SOURCE:" + name)
        before[str(path)] = expected
    references = json.loads((original / "source/REFERENCES.json").read_text())
    for directory, entries in ((original / "inputs", references["inputs"]),
                               (original / "owner_source", references["owner_sources"])):
        for item in entries:
            path = directory / item["name"]
            require(sha(path) == item["sha256"], "ORIGINAL_INPUT:" + item["name"])
            before[str(path)] = item["sha256"]
    native_path = Path(references["native"]["rog_path"])
    require(sha(native_path) == references["native"]["sha256"], "ORIGINAL_NATIVE_BYTES")
    before[str(native_path)] = references["native"]["sha256"]
    raw_manifest = json.loads((original / "results_v1/run/MANIFEST.json").read_text())
    for name, item in raw_manifest.items():
        path = original / "results_v1/run" / name
        require(sha(path) == item["sha256"], "ORIGINAL_RAW:" + name)
        before[str(path)] = item["sha256"]
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    old_source = original / "source/verify_closedloop.py"
    argv = [str(old_source), "--inputs", str(original / "inputs"),
            "--owner-source", str(original / "owner_source"),
            "--native", str(native_path), "--freeze", str(original / "FROZEN.json"),
            "--go-commit", protocol["original_science_commit"],
            "--run", str(original / "results_v1/run"),
            "--out", str(out / "INDEPENDENT_RECOVERED.json")]
    old_argv = sys.argv[:]
    proxy = BoolDumpProxy(json)
    exit_code, failure, report = 1, None, None
    tick, cpu = time.perf_counter(), time.process_time()
    try:
        sys.path.insert(0, str(original / "source"))
        spec = importlib.util.spec_from_file_location("frozen_closedloop_verifier", old_source)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        module.json = proxy
        sys.argv = argv
        exit_code = int(module.main())
        report = json.loads((out / "INDEPENDENT_RECOVERED.json").read_text())
        require(report["freeze_commit"] == protocol["original_science_commit"], "RECOVERED_SCIENCE_IDENTITY")
        require(report["verification_computation"]["native_execution_calls"] == 0, "UNEXPECTED_NATIVE_CALL")
    except BaseException as exc:
        failure = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
        exit_code = 1
    finally:
        sys.argv = old_argv
    verifier_wall, verifier_cpu = time.perf_counter() - tick, time.process_time() - cpu
    changed = [path for path, expected in before.items() if sha(path) != expected]
    if changed:
        failure = {"type": "OriginalArtifactChanged", "paths": changed, "prior_failure": failure}
        exit_code = 1
    summary = {
        "schema": "pft.hia.closed-loop-q32.serialization-recovery-result.v1",
        "recovery_commit": args.recovery_commit, "recovery_source_sha256": freeze["files"],
        "original_science_commit": protocol["original_science_commit"],
        "original_wrapper_state": "failed", "original_wrapper_exit_code": 1,
        "original_failed_report_preserved_sha256": protocol["original_failed_report_sha256"],
        "original_files_unchanged": not changed, "original_file_digest_count": len(before),
        "recovery_attempts": 1, "original_frozen_verifier_invocations": 1,
        "serialization_change_only": "numpy.bool_ -> Python bool in module-local json.dump default; all other unsupported values rejected",
        "bool_conversions": proxy.conversions, "failure": failure,
        "recovered_all_gates_passed": bool(report and report["all_gates_passed"] and exit_code == 0),
        "recovery_exit_code": exit_code, "argv": argv,
        "additional_verification_computation": report["verification_computation"] if report else None,
        "new_native_calls": 0, "new_owner_processes": 0, "new_optimization_trajectories": 0,
        "verification_replay_wall_including_import_and_serialization": verifier_wall,
        "verification_replay_cpu_including_import_and_serialization": verifier_cpu,
        "wrapper_wall_through_original_integrity_recheck": time.perf_counter() - START_WALL,
        "wrapper_cpu_through_original_integrity_recheck": time.process_time() - START_CPU,
        "cost_scope": "This is a real additional saved-data gradient verification; charge it in addition to the failed verification. Process startup/final receipt write/control-plane/transfer costs need outer receipts."}
    with (out / "RECOVERY.json").open("x") as handle:
        json.dump(summary, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"recovered_all_gates_passed": summary["recovered_all_gates_passed"],
                      "original_wrapper_exit_code": 1, "recovery_exit_code": exit_code,
                      "bool_conversions": len(proxy.conversions)}))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
