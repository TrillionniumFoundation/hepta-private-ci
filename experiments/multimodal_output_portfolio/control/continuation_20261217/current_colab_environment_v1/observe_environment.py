"""Observe the current managed Colab environment; no scientific imports or downloads."""
import importlib.metadata
import json
import os
import platform
import resource
import sys
import time
from pathlib import Path

started = time.monotonic()
output = Path("ndu_cloud_environment.json")
if output.exists() or output.is_symlink():
    raise RuntimeError("FRESH_OUTPUT_REQUIRED")

def bounded_text(path, limit=65536):
    try:
        with open(path, "rb") as stream:
            raw = stream.read(limit + 1)
        if len(raw) > limit:
            return {"available": False, "error": "READ_BOUND_EXCEEDED"}
        return {"available": True, "text": raw.decode("utf-8", "strict")}
    except (OSError, UnicodeError) as exc:
        return {"available": False, "error": type(exc).__name__}

limits = {}
for name in ("RLIMIT_AS", "RLIMIT_CPU", "RLIMIT_FSIZE", "RLIMIT_NOFILE", "RLIMIT_NPROC", "RLIMIT_CORE"):
    key = getattr(resource, name, None)
    if key is not None:
        values = resource.getrlimit(key)
        limits[name] = [{"unlimited": x == resource.RLIM_INFINITY, "value": None if x == resource.RLIM_INFINITY else x} for x in values]
packages = {}
for name in ("torch", "torchvision", "transformers", "numpy", "av", "Pillow", "safetensors", "tokenizers", "huggingface-hub", "pip"):
    try:
        packages[name] = {"installed_metadata_version": importlib.metadata.version(name)}
    except importlib.metadata.PackageNotFoundError:
        packages[name] = {"installed_metadata_version": None}
volume = os.statvfs(".")
soft_fsize = resource.getrlimit(resource.RLIMIT_FSIZE)[0]
requirements = {
    "encoder_largest_whole_weight_bytes": 1488915288,
    "fixed_media_objects_total_bytes": 1956384776,
    "encoder_model_assets_total_bytes": 1525810627,
    "E_proposed_memory_bytes": 12884901888,
    "E_outer_seconds": 600,
}
record = {
    "schema": "hepta.ndu.current-colab-environment-observation.v1",
    "observation_kind": "metadata_only_no_model_import_no_scientific_execution",
    "python": {"version": platform.python_version(), "implementation": platform.python_implementation(), "machine": platform.machine(), "executable": sys.executable},
    "rlimits": limits,
    "cgroup_membership": bounded_text("/proc/self/cgroup"),
    "cgroup_mount_memory_max": bounded_text("/sys/fs/cgroup/memory.max"),
    "cgroup_mount_memory_current": bounded_text("/sys/fs/cgroup/memory.current"),
    "cgroup_mount_cpu_max": bounded_text("/sys/fs/cgroup/cpu.max"),
    "cgroup_mount_pids_max": bounded_text("/sys/fs/cgroup/pids.max"),
    "nvidia_driver_metadata": bounded_text("/proc/driver/nvidia/version", 4096),
    "installed_metadata": packages,
    "filesystem_available_bytes": volume.f_bavail * volume.f_frsize,
    "fixed_stage_requirements": requirements,
    "whole_weight_fsize_admitted_by_observed_soft_limit": soft_fsize == resource.RLIM_INFINITY or soft_fsize >= requirements["encoder_largest_whole_weight_bytes"],
    "full_E_admission": False,
    "gpu_execution_verified": False,
    "package_ABI_verified": False,
    "limits_changed": False,
    "network_requests_by_source": 0,
    "model_imported": False,
    "model_downloaded": False,
    "science_executed": False,
    "elapsed_seconds_before_publication": time.monotonic() - started,
}
raw = (json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
if len(raw) > 65536:
    raise RuntimeError("OUTPUT_BOUND")
with output.open("xb") as stream:
    if stream.write(raw) != len(raw):
        raise RuntimeError("SHORT_WRITE")
    stream.flush()
    os.fsync(stream.fileno())
print(raw.decode(), end="")
