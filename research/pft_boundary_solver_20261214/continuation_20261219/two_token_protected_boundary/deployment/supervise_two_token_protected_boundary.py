"""Linux-only bounded supervisor for one complete protected two-token boundary."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import time
import types

ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/pft-ce-ray-53fa14228509-20261219")
BUNDLE = ROOT / "two_token_protected_boundary_bundle_v1"
SOURCE = BUNDLE / "two_token_protected_boundary"
OUTPUT = ROOT / "two_token_protected_boundary_run_v1"
SUPERVISION = ROOT / "two_token_protected_boundary_supervision_v1"
REFERENCE = ROOT / "full_parameter_inverse_run_v1"
PREVIOUS = ROOT / "two_token_boundary_run_v1"
MODEL = "/home/qian-qi/models/116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1__model.safetensors"
CONFIG = "/home/qian-qi/HeptaRuntimeTasks/pft-original-core-recovery-20261214-065e51657624/run02/core_extracted/models/pythia-14m/config.json"
INPUTS = "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-preparation-v1/inputs"
OWNED_CORE_SHA = "cfe9ab2665204ff7854792c924442dd70e2f9d724e31838f9129ab23f2e60f27"
REFERENCE_SHA = "ad2d6ba62ba031f6e453c173a59c5c66a91a7ee8adf5100bcb343652cbfb831d"
PREVIOUS_SHA = "fd76ec1c17592e268b122d643bb0c96ee18a8dd5dd8dfb0ab873495cd7ad32e2"
TOTAL_BYTES, FILE_BYTES = 64 * 1024**2, 4 * 1024**2


def checked_module(name, path, expected):
    if not path.is_absolute() or any(item.is_symlink() for item in (path, *path.parents)):
        raise ValueError("absolute non-symlink source required")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("source SHA differs before compilation: " + name)
    module = types.ModuleType(name)
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


def tree_bytes(root):
    if not root.exists():
        return 0
    total = 0
    for path in root.rglob("*"):
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise ValueError("nonregular output entry")
        if path.is_file():
            total += path.stat().st_size
    return total


def apply_file_limit():
    _soft, hard = resource.getrlimit(resource.RLIMIT_FSIZE)
    if hard != resource.RLIM_INFINITY and hard < FILE_BYTES:
        raise ValueError("inherited file-size cap too small")
    resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_BYTES, FILE_BYTES))


def main():
    wall, cpu = time.monotonic(), time.process_time()
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--source-manifest-sha256", required=True)
    args = parser.parse_args()
    os.umask(0o077)
    stop_signal = {"number": None}
    def request_stop(number, _frame):
        if stop_signal["number"] is None:
            stop_signal["number"] = number
    for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(number, request_stop)
    core = checked_module("two_token_owned_group_core",
        SOURCE.parent / "full_parameter_inverse/deployment/supervise_full_parameter.py", OWNED_CORE_SHA)
    core.require(Path(__file__).resolve() == SOURCE / "deployment/supervise_two_token_protected_boundary.py",
                 "registered outer location required")
    core.require(core.safe_path(ROOT).is_dir() and not core.safe_path(OUTPUT).exists(),
                 "existing root and unused scientific output required")
    core.safe_path(SUPERVISION).mkdir(mode=0o700, exist_ok=False)
    original_write = core.write_new
    def bounded_receipt(path, value):
        core.require(Path(path).parent == SUPERVISION and Path(path).name in
                     {"STARTED.json", "ADMISSION.json", "CHILD_STARTED.json", "RESULT.json"},
                     "only four registered supervision receipts are allowed")
        raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
        core.require(len(raw) <= 1024**2, "supervision receipt exceeds one MiB")
        return original_write(path, value)
    core.write_new = bounded_receipt
    apply_file_limit()
    report = {"schema": "pft.two-token-protected-boundary.outer-supervision.v1", "complete": False,
        "source_manifest_sha256": args.source_manifest_sha256, "owned_group_core_sha256": OWNED_CORE_SHA,
        "supervisor_sha256": core.digest(core.read_regular(Path(__file__).resolve())),
        "output": str(OUTPUT), "reference_run": str(REFERENCE), "previous_run": str(PREVIOUS),
        "automatic_retry": False, "raw_full_parameter_or_head_arrays_saved": False,
        "limits": {"cpu_affinity_count": 4, "wall_seconds_including_preflight": 900,
            "address_space_bytes_per_process": 8 * 1024**3, "sampled_group_rss_bytes": 8 * 1024**3,
            "sample_seconds": 0.1, "cpu_seconds_per_process": 3600,
            "cleanup_grace_seconds_per_signal": 2.0, "aggregate_hard_memory_cap": False,
            "inherited_maximum_file_bytes": FILE_BYTES, "new_output_plus_supervision_bytes": TOTAL_BYTES,
            "core_budget_bytes": 48 * 1024**2, "harness_before_launch_receipt_bytes": 3 * 1024**2,
            "maximum_launch_result_bytes": 1024**2, "supervision_receipts_maximum_total_bytes": 4 * 1024**2,
            "maximum_two_log_files_total_bytes": 8 * 1024**2}}
    core.write_new(SUPERVISION / "STARTED.json", report)
    try:
        raw = core.read_regular(SOURCE / "SOURCE_FREEZE.json")
        core.require(core.digest(raw) == args.source_manifest_sha256, "new source manifest SHA mismatch")
        manifest = json.loads(raw)
        launcher = checked_module("two_token_outer_admission", SOURCE / "launch_protected.py",
                                  manifest["files"]["launch_protected.py"])
        admission = launcher.verify_bundle(SOURCE, args.source_manifest_sha256)
        environment = core.qualified_environment(ROOT / "CPU_ENVIRONMENT_QUALIFIED.json")
        core.require(core.digest(core.read_regular(REFERENCE / "FULL_PARAMETER_INVERSE_RESULT.json", 8 * 1024**2)) == REFERENCE_SHA,
                     "original parent result differs")
        core.require(core.digest(core.read_regular(PREVIOUS / "TWO_TOKEN_BOUNDARY_RESULT.json")) == PREVIOUS_SHA,
                     "completed fixed v1 predecessor result differs")
        cpus = sorted(os.sched_getaffinity(0))[:4]
        core.require(len(cpus) == 4 and shutil.disk_usage(ROOT).free >= 512 * 1024**2,
                     "four CPUs and at least 512 MiB free space required")
        core.require(int(Path("/proc/self").resolve().name) == os.getpid(), "matching proc PID namespace required")
        os.sched_setaffinity(0, cpus)
        python = ROOT / "forward_venv/bin/python"
        core.require(python.is_file() and os.access(python, os.X_OK), "qualified interpreter unavailable")
        command = [str(python), "-I", "-B", "-X", "pycache_prefix=/dev/null", str(SOURCE / "launch_protected.py"),
            "--source-manifest-sha256", args.source_manifest_sha256, "--model", MODEL,
            "--config", CONFIG, "--inputs", INPUTS, "--reference-run", str(REFERENCE),
            "--previous-run", str(PREVIOUS), "--out", str(OUTPUT)]
        report.update(command=command, source_admission=admission, environment=environment,
            original_result_sha256=REFERENCE_SHA, previous_result_sha256=PREVIOUS_SHA,
            cpu_affinity=cpus, source_checked_before_ml_launch=True)
        core.write_new(SUPERVISION / "ADMISSION.json", report)
        remaining = 900 - (time.monotonic() - wall)
        core.require(remaining > 0, "preflight exhausted registered wall budget")
        report["execution"] = core.supervise(command, BUNDLE, SUPERVISION, cpus, stop_signal,
                                             wall_seconds=remaining)
        core.require(launcher.verify_bundle(SOURCE, args.source_manifest_sha256) == admission,
                     "source changed during two-token boundary execution")
        result_path = OUTPUT / "TWO_TOKEN_PROTECTED_BOUNDARY_RESULT.json"
        if result_path.is_file():
            result_raw = core.read_regular(result_path, 1024**2)
            result = json.loads(result_raw)
            report.update(result_sha256=core.digest(result_raw), result_bytes=len(result_raw),
                protocol_completed=result["protocol_completed"], target_boundary_solved=result["target_boundary_solved"],
                protected_top1_preserved=result["protected_top1_preserved"], parent_restored=result["parent_restored"],
                protected_logit_drift_passed=result["protected_logit_drift_passed"],
                protected_nll_consistency_passed=result["protected_nll_consistency_passed"],
                protected_boundary_solved=result["protected_boundary_solved"], joint_boundary_solved=result["joint_boundary_solved"])
            report["complete"] = (report["execution"]["state"] == "succeeded" and
                result["complete"] is True and result["protocol_completed"] is True and
                result["initial_parent_state_verified"] is True and result["parent_restored"] is True and
                result["raw_full_parameter_or_head_arrays_saved"] is False and
                result["source_manifest_sha256"] == args.source_manifest_sha256 and
                result["reference_result_sha256"] == REFERENCE_SHA and
                result["predecessor_unprotected_result_sha256"] == PREVIOUS_SHA)
    except BaseException as error:
        report.update(complete=False, error={"type": type(error).__name__, "message": str(error)})
    report.update(wall_seconds=time.monotonic() - wall, supervisor_cpu_seconds=time.process_time() - cpu,
                  signal_received=stop_signal["number"], partial_outputs_preserved=True)
    scientific_bytes, supervision_bytes = tree_bytes(OUTPUT), tree_bytes(SUPERVISION)
    report["disk_usage_before_final_receipt"] = {"scientific": scientific_bytes, "supervision": supervision_bytes}
    final_raw = (json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    if scientific_bytes + supervision_bytes + len(final_raw) > TOTAL_BYTES:
        report.update(complete=False, disk_budget_exceeded=True)
    core.write_new(SUPERVISION / "RESULT.json", report)
    print(json.dumps({"complete": report["complete"], "output": str(OUTPUT), "supervision": str(SUPERVISION),
        "new_output_and_supervision_bytes": tree_bytes(OUTPUT) + tree_bytes(SUPERVISION),
        "automatic_retry": False}, sort_keys=True), flush=True)
    return 0 if report["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
