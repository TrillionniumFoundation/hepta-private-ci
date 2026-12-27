"""Read-only environment observation on the newly owned Colab T4.

Only the task's report is written. No models, datasets, targets, credentials,
package installation, GPU computations, or other sessions are accessed.
"""
import base64
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import subprocess
import sys
import time

resource.setrlimit(resource.RLIMIT_CPU, (15, 20))
resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
started = time.monotonic()
report = {
    "schema": "ndu.prospective-colab.environment-observation.v1",
    "owner": "future_prospective_encoder_and_expanded_experiment_29c21622",
    "provision_key": "ndu-prospective-encoder-29c21622-v1",
    "observed_unix_seconds": time.time(),
    "python": {"version": sys.version, "executable": sys.executable},
    "platform": {"system": platform.system(), "release": platform.release(), "machine": platform.machine()},
    "cpu": {"count": os.cpu_count(), "affinity": sorted(os.sched_getaffinity(0))},
    "package_versions": {},
    "scope": {"scientific_executions": 0, "model_loads": 0, "dataset_reads": 0,
        "target_reads": 0, "credential_raw_reads": 0, "gpu_compute_calls": 0,
        "package_installs": 0, "network_calls_from_probe": 0},
    "errors": [],
}
binary = Path(sys.executable).resolve()
hasher = hashlib.sha256()
size = 0
with binary.open("rb") as handle:
    while chunk := handle.read(1 << 20):
        size += len(chunk)
        if size > 64 << 20:
            raise ValueError("Bounded Python executable identity")
        hasher.update(chunk)
report["python"]["resolved_binary"] = {"path": str(binary), "bytes": size, "sha256": hasher.hexdigest()}
for name in ("numpy", "torch", "torchvision", "transformers", "av", "safetensors", "accelerate", "Pillow"):
    try:
        report["package_versions"][name] = importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        report["package_versions"][name] = None
mem = {}
with open("/proc/meminfo", encoding="ascii") as handle:
    for line in handle:
        key, value = line.split(":", 1)
        if key in {"MemTotal", "MemAvailable", "SwapTotal", "SwapFree"}:
            mem[key] = value.strip()
report["memory"] = mem
disk = shutil.disk_usage(Path.cwd())
report["owned_work_filesystem"] = {"total_bytes": disk.total, "free_bytes": disk.free}
nvidia = shutil.which("nvidia-smi")
report["gpu_query"] = {"executable": nvidia, "returned": False}
if nvidia is not None:
    argv = [nvidia, "--query-gpu=name,uuid,driver_version,memory.total", "--format=csv,noheader,nounits"]
    query_start = time.monotonic()
    try:
        result = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, timeout=15, check=False)
        report["gpu_query"].update({"argv": argv, "returned": True,
            "returncode": result.returncode,
            "stdout_base64": base64.b64encode(result.stdout).decode("ascii"),
            "stderr_base64": base64.b64encode(result.stderr).decode("ascii"),
            "stdout_text": result.stdout.decode("utf-8", errors="replace"),
            "stderr_text": result.stderr.decode("utf-8", errors="replace"),
            "wall_seconds": time.monotonic() - query_start})
    except BaseException as exc:
        report["errors"].append({"stage": "gpu_metadata_query", "type": type(exc).__name__, "message": str(exc)})
else:
    report["errors"].append({"stage": "gpu_metadata_query", "type": "MissingNvidiaSmi"})
query = report["gpu_query"]
rows = query.get("stdout_text", "").strip().splitlines()
report["checks"] = {"gpu_metadata_returned_zero": query.get("returncode") == 0,
    "exactly_one_T4_reported": len(rows) == 1 and "T4" in rows[0].split(",")[0],
    "python_and_selected_package_metadata_observed": True,
    "no_model_or_data_work": True}
report["passed"] = all(report["checks"].values()) and not report["errors"]
report["wall_seconds"] = time.monotonic() - started
raw = (json.dumps(report, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
with open("ENVIRONMENT.json", "xb") as handle:
    handle.write(raw)
    handle.flush()
    os.fsync(handle.fileno())
if Path("ENVIRONMENT.json").read_bytes() != raw:
    raise OSError("Own environment report readback mismatch")
print(raw.decode(), end="", flush=True)
raise SystemExit(0 if report["passed"] else 1)
