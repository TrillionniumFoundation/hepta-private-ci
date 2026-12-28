"""Bound and record the first execution of the frozen calibration forward."""

import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import time


ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/pft-ce-ray-53fa14228509-20261219")
SOURCE = ROOT / "calibration_forward_v1"
FREEZE_SHA = "65381d1db50aa5512a346908f8d8c197dda63110f135e529730c7e02d7fdec0d"
RAY_SHA = "d9973491917be4c25519be0db87f7565db82ec373d47eaf7153183e5ee638a57"
OUT = ROOT / "calibration_forward_run_v1"


def digest(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected regular file: " + str(path))
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_new(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def main():
    started = time.monotonic()
    freeze = SOURCE / "SOURCE_FREEZE.json"
    if digest(freeze) != FREEZE_SHA:
        raise ValueError("Source freeze identity differs")
    for name, expected in json.loads(freeze.read_text())["files"].items():
        if digest(SOURCE / name) != expected:
            raise ValueError("Scientific source differs before import: " + name)
    environment = ROOT / "CPU_ENVIRONMENT_QUALIFIED.json"
    recovered = json.loads(environment.read_text())
    if not recovered["complete"] or recovered["runtime"]["torch"] != "2.13.0+cpu":
        raise ValueError("Dedicated CPU environment is not qualified")
    if recovered["runtime"]["transformers"] != "4.57.3":
        raise ValueError("Transformers differs from preregistration")
    if OUT.exists():
        raise FileExistsError("The first-execution output already exists")
    cpus = sorted(os.sched_getaffinity(0))[:4]
    command = [
        str(ROOT / "forward_venv/bin/python"), "-B", str(SOURCE / "calibration_forward.py"),
        "--model", "/home/qian-qi/models/116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1__model.safetensors",
        "--config", "/home/qian-qi/HeptaRuntimeTasks/pft-original-core-recovery-20261214-065e51657624/run02/core_extracted/models/pythia-14m/config.json",
        "--inputs", "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-preparation-v1/inputs",
        "--source-manifest", str(freeze), "--source-manifest-sha256", FREEZE_SHA,
        "--ray-result", str(ROOT / "cache_run_v3_f16/RESULT.json"),
        "--ray-result-sha256", RAY_SHA, "--out", str(OUT),
    ]
    receipt = {
        "schema": "pft.registered-calibration-forward.execution.v1", "complete": False,
        "command": command, "source_freeze_sha256": FREEZE_SHA,
        "environment_receipt_sha256": digest(environment), "source_checked_before_import": True,
        "cpu_affinity": cpus, "address_space_limit_bytes": 8 * 1024**3,
        "wall_timeout_seconds": 900, "cpu_limit_seconds": 3600,
        "launch_transport": "existing operator-owned PTY; first scientific execution",
    }
    write_new(ROOT / "CALIBRATION_FORWARD_EXECUTION_STARTED.json", receipt)

    def limits():
        os.sched_setaffinity(0, cpus)
        os.nice(10)
        resource.setrlimit(resource.RLIMIT_AS, (8 * 1024**3, 8 * 1024**3))
        resource.setrlimit(resource.RLIMIT_CPU, (3600, 3600))

    env = dict(os.environ, OMP_NUM_THREADS="4", MKL_NUM_THREADS="4", OPENBLAS_NUM_THREADS="4",
               HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", PYTHONDONTWRITEBYTECODE="1")
    env.pop("PYTHONPATH", None)
    try:
        with (ROOT / "CALIBRATION_FORWARD.stdout").open("xb") as stdout, (ROOT / "CALIBRATION_FORWARD.stderr").open("xb") as stderr:
            child = subprocess.run(command, stdout=stdout, stderr=stderr, env=env, preexec_fn=limits,
                                   timeout=900, check=False)
        receipt["returncode"] = child.returncode
        final = OUT / "CALIBRATION_FORWARD_RESULT.json"
        if child.returncode == 0 and final.is_file():
            result = json.loads(final.read_text())
            receipt["complete"] = result["complete"] and result["parent_restored"]
            receipt["result_sha256"] = digest(final)
    except Exception as exc:
        receipt["error"] = {"type": type(exc).__name__, "message": str(exc)}
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt.update(wall_seconds=time.monotonic() - started,
                   child_cpu_seconds=usage.ru_utime + usage.ru_stime,
                   child_peak_rss_bytes=usage.ru_maxrss * 1024)
    write_new(ROOT / "CALIBRATION_FORWARD_EXECUTION.json", receipt)
    print(json.dumps(receipt, sort_keys=True), flush=True)
    return 0 if receipt["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
