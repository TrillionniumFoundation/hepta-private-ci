"""One-shot Linux supervisor; reuse the pinned, already reviewed group core."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import time
import types

ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/pft-ce-ray-53fa14228509-20261219")
BUNDLE = ROOT / "frozen_j_correction_bundle_v1"
SOURCE = BUNDLE / "full_parameter_inverse/frozen_j_correction"
OUTPUT = ROOT / "frozen_j_correction_run_v1"
SUPERVISION = ROOT / "frozen_j_correction_supervision_v1"
REFERENCE = ROOT / "full_parameter_inverse_run_v1"
MODEL = "/home/qian-qi/models/116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1__model.safetensors"
CONFIG = "/home/qian-qi/HeptaRuntimeTasks/pft-original-core-recovery-20261214-065e51657624/run02/core_extracted/models/pythia-14m/config.json"
INPUTS = "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-preparation-v1/inputs"
OWNED_CORE_SHA = "cfe9ab2665204ff7854792c924442dd70e2f9d724e31838f9129ab23f2e60f27"
REFERENCE_SHA = "ad2d6ba62ba031f6e453c173a59c5c66a91a7ee8adf5100bcb343652cbfb831d"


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
    core = checked_module("frozen_j_owned_group_core",
        SOURCE.parent / "deployment/supervise_full_parameter.py", OWNED_CORE_SHA)
    core.require(Path(__file__).resolve() == SOURCE / "deployment/supervise_frozen_j_correction.py",
                 "registered outer location required")
    core.require(core.safe_path(ROOT).is_dir() and not core.safe_path(OUTPUT).exists(),
                 "existing root and unused scientific output required")
    core.safe_path(SUPERVISION).mkdir(mode=0o700, exist_ok=False)
    report = {"schema": "pft.frozen-j-correction.outer-supervision.v1", "complete": False,
        "source_manifest_sha256": args.source_manifest_sha256, "owned_group_core_sha256": OWNED_CORE_SHA,
        "supervisor_sha256": core.digest(core.read_regular(Path(__file__).resolve())),
        "output": str(OUTPUT), "reference_run": str(REFERENCE), "automatic_retry": False,
        "limits": {"cpu_affinity_count": 4, "wall_seconds_including_preflight": 900,
                   "address_space_bytes_per_process": 8 * 1024**3,
                   "sampled_group_rss_bytes": 8 * 1024**3, "sample_seconds": 0.1,
                   "cpu_seconds_per_process": 3600, "cleanup_grace_seconds_per_signal": 2.0,
                   "aggregate_hard_memory_cap": False}}
    core.write_new(SUPERVISION / "STARTED.json", report)
    try:
        raw = core.read_regular(SOURCE / "SOURCE_FREEZE.json")
        core.require(core.digest(raw) == args.source_manifest_sha256, "new source manifest SHA mismatch")
        manifest = json.loads(raw)
        launcher = checked_module("frozen_j_outer_admission", SOURCE / "launch_correction.py",
                                  manifest["files"]["launch_correction.py"])
        admission = launcher.verify_bundle(SOURCE, args.source_manifest_sha256)
        environment = core.qualified_environment(ROOT / "CPU_ENVIRONMENT_QUALIFIED.json")
        original = core.read_regular(REFERENCE / "FULL_PARAMETER_INVERSE_RESULT.json", 8 * 1024**2)
        core.require(core.digest(original) == REFERENCE_SHA, "original experiment result differs")
        cpus = sorted(os.sched_getaffinity(0))[:4]
        core.require(len(cpus) == 4 and shutil.disk_usage(ROOT).free >= 512 * 1024**2,
                     "four CPUs and 512 MiB free output space required")
        core.require(int(Path("/proc/self").resolve().name) == os.getpid(), "matching proc PID namespace required")
        os.sched_setaffinity(0, cpus)
        python = ROOT / "forward_venv/bin/python"
        core.require(python.is_file() and os.access(python, os.X_OK), "qualified interpreter unavailable")
        command = [str(python), "-I", "-B", "-X", "pycache_prefix=/dev/null", str(SOURCE / "launch_correction.py"),
                   "--source-manifest-sha256", args.source_manifest_sha256, "--model", MODEL,
                   "--config", CONFIG, "--inputs", INPUTS, "--reference-run", str(REFERENCE),
                   "--out", str(OUTPUT)]
        report.update(command=command, source_admission=admission, environment=environment,
                      original_result_sha256=REFERENCE_SHA, cpu_affinity=cpus, source_checked_before_ml_launch=True)
        core.write_new(SUPERVISION / "ADMISSION.json", report)
        remaining = 900 - (time.monotonic() - wall)
        core.require(remaining > 0, "preflight exhausted registered wall budget")
        report["execution"] = core.supervise(command, BUNDLE, SUPERVISION, cpus, stop_signal,
                                             wall_seconds=remaining)
        core.require(launcher.verify_bundle(SOURCE, args.source_manifest_sha256) == admission,
                     "source changed during correction")
        result_path = OUTPUT / "FROZEN_J_CORRECTION_RESULT.json"
        if result_path.is_file():
            result_raw = core.read_regular(result_path, 16 * 1024**2)
            result = json.loads(result_raw)
            report.update(result_sha256=core.digest(result_raw), result_bytes=len(result_raw),
                          protocol_completed=result["protocol_completed"],
                          all_targets_solved=result["all_targets_solved"],
                          parent_restored=result["parent_parameters_and_buffers_restored"])
            report["complete"] = (report["execution"]["state"] == "succeeded" and
                result["complete"] is True and result["initial_parent_state_verified"] is True and
                result["parent_parameters_and_buffers_restored"] is True and
                result["source_manifest_sha256"] == args.source_manifest_sha256 and
                result["reference_result_sha256"] == REFERENCE_SHA)
    except BaseException as error:
        report["error"] = {"type": type(error).__name__, "message": str(error)}
    report.update(wall_seconds=time.monotonic() - wall, supervisor_cpu_seconds=time.process_time() - cpu,
                  signal_received=stop_signal["number"], partial_outputs_preserved=True)
    core.write_new(SUPERVISION / "RESULT.json", report)
    print(json.dumps({"complete": report["complete"], "output": str(OUTPUT),
                      "supervision": str(SUPERVISION), "automatic_retry": False}, sort_keys=True), flush=True)
    return 0 if report["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
