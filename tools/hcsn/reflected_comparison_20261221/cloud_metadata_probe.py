#!/usr/bin/env python3
"""Read a new task-owned Colab environment; do not run any scientific model."""
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import signal
import subprocess
import sys
import time
import urllib.request


URL = "https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/9368807ed34da497b6a59cc4e458156ed3af9716/research/hcsn_audit_20261221/README.md"
EXPECTED_README_SHA256 = "b11b88fb026453c48fc8579116ce3cf7e366bf9cc1c63b1c640fdfc520688666"


def main():
    started = time.perf_counter()
    available = sorted(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {available[0]})
    os.nice(15)
    resource.setrlimit(resource.RLIMIT_CPU, (15, 15))
    resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (256 * 1024, 256 * 1024))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    signal.alarm(55)
    result = {
        "schema": "hcsn.reflected-comparison.cloud-metadata.v1",
        "status": "metadata_started", "scientific_model_calls": 0,
        "training_updates": 0, "python": sys.version,
        "executable": sys.executable, "machine": platform.machine(),
        "kernel": platform.release(), "libc": platform.libc_ver(),
        "affinity_before": available, "affinity_after": sorted(os.sched_getaffinity(0)),
        "process_limits": {"cpu_seconds": 15, "address_space_bytes": 1024**3,
                           "file_size_bytes": 256 * 1024, "open_files": 64},
    }
    try:
        cpuinfo = Path("/proc/cpuinfo").read_text()
        result["cpu_model"] = next((s.split(":", 1)[1].strip() for s in cpuinfo.splitlines()
                                    if s.startswith("model name")), None)
        rustc = shutil.which("rustc")
        result["rustc_path"] = rustc
        if rustc:
            command = subprocess.run([rustc, "--version"], capture_output=True,
                                     text=True, timeout=5, check=False)
            result["rustc_version"] = {"returncode": command.returncode,
                                       "stdout": command.stdout[:2048],
                                       "stderr": command.stderr[:2048]}
        with urllib.request.urlopen(URL, timeout=15) as response:
            data = response.read(65537)
            observed = {"url": response.url, "status": response.status,
                        "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        if len(data) > 65536 or observed["sha256"] != EXPECTED_README_SHA256:
            raise ValueError("Pinned public README identity mismatch")
        result["pinned_public_fetch"] = observed
        result["status"] = "metadata_completed"
    except Exception as exc:
        result["status"] = "metadata_failed"
        result["error_type"] = type(exc).__name__
    result["wall_seconds_before_write"] = time.perf_counter() - started
    Path("CLOUD_METADATA.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "metadata_completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
