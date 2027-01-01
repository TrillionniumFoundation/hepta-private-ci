"""Execute exactly one frozen research study in the requested runtime unit."""
import hashlib
import json
import os
from pathlib import Path
import resource
import runpy
import sys
import time
import traceback


def exclusive_json(path, value):
    data = (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()
    with path.open("xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    return {"path": str(path), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def cgroup_observation():
    rows = Path("/proc/self/cgroup").read_text().splitlines()
    relative = next(line.split(":", 2)[2] for line in rows if line.startswith("0::"))
    path = Path("/sys/fs/cgroup") / relative.lstrip("/")
    memory = (path / "memory.max").read_text().strip()
    cpu = (path / "cpu.max").read_text().strip()
    return {"path": str(path), "memory.max": memory, "cpu.max": cpu,
            "memory.peak": (path / "memory.peak").read_text().strip(),
            "memory.events": (path / "memory.events").read_text(),
            "cpu.stat": (path / "cpu.stat").read_text()}


def main():
    started = time.perf_counter_ns()
    root = Path(sys.argv[1]).resolve()
    expected_manifest = sys.argv[2]
    raw = (root / "SOURCE_MANIFEST.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_manifest:
        raise RuntimeError("source manifest identity changed")
    manifest = json.loads(raw)
    for item in manifest["files"]:
        if Path(item["path"]).name != item["path"]:
            raise RuntimeError("unexpected source path")
        data = (root / item["path"]).read_bytes()
        if len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
            raise RuntimeError("source identity changed: " + item["path"])
    if (root / "execution001").exists():
        raise RuntimeError("original scientific execution directory already exists")
    memory_kib = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        name, value = line.split(":", 1)
        if name in ("MemTotal", "MemAvailable"):
            memory_kib[name] = int(value.strip().split()[0])
    disk = os.statvfs(root)
    free_disk = disk.f_bavail * disk.f_frsize
    if memory_kib["MemAvailable"] * 1024 < 1024 ** 3 or free_disk < 100 * 1024 ** 2:
        raise RuntimeError("resource admission failed")
    control = cgroup_observation()
    if "hepta-runtime-job-" not in control["path"]:
        raise RuntimeError("not in the expected isolated runtime job unit")
    if control["memory.max"] != str(512 * 1024 ** 2):
        raise RuntimeError("requested cgroup memory limit not installed")
    quota, period = control["cpu.max"].split()
    if quota == "max" or int(quota) > int(period):
        raise RuntimeError("requested single-CPU quota not installed")
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 ** 2, 512 * 1024 ** 2))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024 ** 2, 16 * 1024 ** 2))
    resource.setrlimit(resource.RLIMIT_CPU, (540, 550))
    affinity_before = sorted(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {affinity_before[0]})
    start = exclusive_json(root / "OUTER_START.json", {
        "schema": "hepta.physical-reset-grid.outer-start.v1",
        "unix_ns": time.time_ns(), "pid": os.getpid(),
        "boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
        "manifest_sha256": expected_manifest, "source_files": manifest["files"],
        "resource_admission": {"memory_kib": memory_kib, "free_disk_bytes": free_disk},
        "cgroup_before": control, "affinity_before": affinity_before,
        "affinity_selected": sorted(os.sched_getaffinity(0)),
        "rlimit_as": resource.getrlimit(resource.RLIMIT_AS),
        "rlimit_fsize": resource.getrlimit(resource.RLIMIT_FSIZE),
        "rlimit_cpu": resource.getrlimit(resource.RLIMIT_CPU),
        "scientific_launches": 1, "automatic_retry": False,
    })
    exit_code = 0
    error = None
    sys.path.insert(0, str(root))
    sys.argv = [str(root / "run_study.py"), str(root)]
    try:
        runpy.run_path(str(root / "run_study.py"), run_name="__main__")
    except SystemExit as exc:
        exit_code = 0 if exc.code is None else int(exc.code)
    except Exception:
        exit_code, error = 1, traceback.format_exc()
    after = []
    for item in manifest["files"]:
        data = (root / item["path"]).read_bytes()
        same = len(data) == item["bytes"] and hashlib.sha256(data).hexdigest() == item["sha256"]
        after.append({"path": item["path"], "unchanged": same})
        if not same:
            exit_code = 1
    try:
        cgroup_after = cgroup_observation()
    except Exception:
        cgroup_after = {"observation_error": traceback.format_exc()}
        exit_code = 1
    final = {
        "schema": "hepta.physical-reset-grid.outer-result.v1",
        "start": start, "exit_code": exit_code, "exception": error,
        "source_after": after, "cgroup_after": cgroup_after,
        "process_cpu_ns_observed_before_final_record": time.process_time_ns(),
        "outer_wall_ns_through_final_source_and_cgroup_reads": time.perf_counter_ns() - started,
        "max_rss_kib_self": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "automatic_retries": 0, "scientific_launches": 1,
        "scope": "one Python process and its assigned runtime cgroup; excludes remote transport and future publication",
    }
    receipt = exclusive_json(root / "OUTER_RESULT.json", final)
    print(json.dumps({"outer_result": receipt, "exit_code": exit_code}, sort_keys=True), flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
