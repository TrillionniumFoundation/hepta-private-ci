"""Read-only desktop observations for a new, still-unadmitted full-model task."""
import base64
import hashlib
import importlib.metadata as metadata
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import resource
import shutil
import signal
import subprocess
import sys
import time

PYTHON = "/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv/bin/python"
TASK_PARENT = "/home/qian-qi/HeptaRuntimeTasks"
REQUIRED = ("torch", "torchvision", "transformers", "numpy", "pillow", "av",
            "huggingface-hub", "tokenizers", "safetensors")
START = time.monotonic()
DEADLINE = START + 45
R = {"schema": "hepta.desktop.full-model.readonly-preflight.v1",
     "started_unix_ns": time.time_ns(), "observation_complete": False,
     "model_input_admitted": False, "model_loaded": False, "encoder_accepted": False,
     "network_requests": 0, "files_written_by_observer": 0,
     "resource_limits_modified": False, "errors": []}


def check():
    if time.monotonic() >= DEADLINE:
        raise TimeoutError("45-second observation checkpoint deadline")


def read(path, cap=4096):
    check()
    row = {"path": str(path)}
    try:
        with open(path, "rb") as stream:
            data = stream.read(cap + 1)
        row["complete"] = len(data) <= cap
        kept = data[:cap]
        row.update(bytes_retained=len(kept), sha256=hashlib.sha256(kept).hexdigest(),
                   text=kept.decode("utf-8", errors="strict"))
        if not row["complete"]:
            row["identity_scope"] = "retained prefix only; not complete file"
    except (OSError, UnicodeError) as exc:
        row.update(complete=False, error=repr(exc))
    return row


def cgroups():
    membership = read("/proc/self/cgroup")
    mountinfo = read("/proc/self/mountinfo", 131072)
    R["cgroup"] = {"membership_before": membership, "version": None, "mounts": [],
                   "effective_full_host_limits_proven": False,
                   "scope": "visible membership and visible ancestors only; no resource reservation"}
    out = R["cgroup"]
    if not membership.get("complete") or not mountinfo.get("complete"):
        out["error"] = "complete membership or mountinfo unavailable"
        return
    unified = [line[3:] for line in membership["text"].splitlines() if line.startswith("0::")]
    if len(unified) != 1:
        out["error"] = "no unique cgroup v2 membership; v1 limits not inferred"
        return
    current = PurePosixPath(unified[0])
    if not current.is_absolute() or ".." in current.parts:
        out["error"] = "noncanonical cgroup membership"
        return
    out.update(version=2, mountinfo_sha256=mountinfo["sha256"])
    unescape = lambda value: re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), value)
    files = ("memory.max", "memory.current", "memory.high", "memory.swap.max", "memory.swap.current",
             "cpu.max", "cpuset.cpus.effective", "pids.max", "pids.current", "cgroup.events")
    for line in mountinfo["text"].splitlines():
        left, separator, right = line.partition(" - ")
        if not separator or right.split()[0] != "cgroup2":
            continue
        fields = left.split()
        root, mount = PurePosixPath(unescape(fields[3])), Path(unescape(fields[4]))
        row = {"mountinfo_original_line": line, "root": str(root), "mount": str(mount), "ancestors": []}
        out["mounts"].append(row)
        if len(out["mounts"]) > 4 or not mount.is_absolute() or ".." in mount.parts:
            raise ValueError("cgroup mount observation bound")
        if not current.is_relative_to(root):
            row["error"] = "namespace mapping not established; no guessed fallback"
            continue
        here = mount.joinpath(*current.relative_to(root).parts)
        for depth in range(32):
            check()
            row["ancestors"].append({"path": str(here), "files": {name: read(here / name, 1024) for name in files}})
            if here == mount:
                row["visible_mount_boundary_reached"] = True
                break
            here = here.parent
        else:
            row["visible_mount_boundary_reached"] = False
            row["error"] = "ancestor observation bound"
    after = read("/proc/self/cgroup")
    out["membership_after"] = after
    out["membership_stable"] = after.get("complete") is True and after.get("text") == membership["text"]


def packages():
    rows = {}
    for index, dist in enumerate(metadata.distributions()):
        check()
        if index >= 512:
            raise ValueError("distribution inventory bound")
        name, version = dist.metadata.get("Name"), dist.version
        if not name:
            continue
        name = re.sub(r"[-_.]+", "-", name).lower()
        if len(name) > 200 or len(version) > 200:
            raise ValueError("distribution field bound")
        rows.setdefault(name, []).append(version)
    R["packages"] = {"observed": dict(sorted(rows.items())), "inventory_complete": True,
                     "duplicate_names": sorted(name for name, values in rows.items() if len(values) != 1),
                     "required_present": {name: name in rows for name in REQUIRED},
                     "metadata_is_not_abi_or_model_support_verification": True}


def group_absent(pgid):
    try:
        os.killpg(pgid, 0)
        return False
    except ProcessLookupError:
        return True


def gpu():
    # Only a one-shot NVIDIA management query; no CUDA/model/library import or settings.
    executable = shutil.which("nvidia-smi", path="/usr/bin:/bin:/usr/local/bin")
    row = {"executable": executable, "executed": False, "compute_access_proven": False,
           "gpu_reserved": False, "query_output_observation_limit_bytes": 16384}
    R["gpu_query"] = row
    if executable is None:
        row["status"] = "normal binary lookup found no nvidia-smi; GPU metadata remains unknown"
        return
    argv = [executable, "--query-gpu=index,name,uuid,driver_version,memory.total,memory.used,memory.free,utilization.gpu,compute_mode",
            "--format=csv,noheader,nounits"]
    row.update(argv=argv, resolved_executable=os.path.realpath(executable))
    check()
    process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, start_new_session=True)
    row.update(executed=True, owned_process_group=process.pid, started_unix_ns=time.time_ns())
    stdout, stderr = b"", b""
    try:
        stdout, stderr = process.communicate(timeout=min(8, max(0.01, DEADLINE - time.monotonic())))
        row.update(exit_code=process.returncode, streams_complete=True)
    except subprocess.TimeoutExpired as exc:
        stdout, stderr = exc.output or b"", exc.stderr or b""
        row.update(timed_out=True, streams_complete=False, error=repr(exc))
    finally:
        end = time.monotonic() + 2
        try:
            for sig, allowance in ((signal.SIGTERM, 0.5), (signal.SIGKILL, 1.5)):
                if group_absent(process.pid):
                    break
                try:
                    os.killpg(process.pid, sig)
                except ProcessLookupError:
                    break
                until = min(end, time.monotonic() + allowance)
                while time.monotonic() < until and not group_absent(process.pid):
                    process.poll()
                    time.sleep(0.02)
            process.poll()
            row.update(exit_code=process.returncode, group_absent=group_absent(process.pid))
        except OSError as exc:
            row.update(group_absent=None, cleanup_error=repr(exc))
        process.stdout.close()
        process.stderr.close()
        for name, data in (("stdout", stdout), ("stderr", stderr)):
            row[name] = {"bytes_observed": len(data), "sha256_observed": hashlib.sha256(data).hexdigest(),
                         "base64": base64.b64encode(data[:16384]).decode(),
                         "retained_complete_observed_bytes": len(data) <= 16384}
        row["output_bound_is_post_communicate_observation"] = True
    if row.get("group_absent") is not True:
        raise RuntimeError("owned GPU-query group cleanup unconfirmed")
    if row.get("timed_out") or row.get("exit_code") != 0:
        row["status"] = "query failed or timed out; no retry and no GPU admission"
    elif len(stdout) > 16384 or len(stderr) > 16384:
        row["status"] = "query output bound exceeded; prefixes only, not complete metadata"
    else:
        row["status"] = "query completed; raw metadata only, no allocation or inference"


def main():
    try:
        if sys.platform != "linux" or not sys.flags.isolated or not sys.dont_write_bytecode:
            raise RuntimeError("Linux isolated no-bytecode Python required")
        if sys.executable != PYTHON:
            raise RuntimeError("different interpreter path")
        model_names = {"torch", "transformers", "numpy", "PIL", "av", "torchvision"}
        R["model_modules_before"] = sorted(model_names.intersection(sys.modules))
        R["python"] = {"executable": sys.executable, "realpath": os.path.realpath(sys.executable),
                       "version": sys.version, "version_info": list(sys.version_info),
                       "prefix": sys.prefix, "base_prefix": sys.base_prefix,
                       "implementation": platform.python_implementation(), "machine": platform.machine()}
        R["rlimits"] = {name: list(resource.getrlimit(getattr(resource, name))) for name in
                       ("RLIMIT_CPU", "RLIMIT_FSIZE", "RLIMIT_AS", "RLIMIT_DATA", "RLIMIT_STACK",
                        "RLIMIT_NOFILE", "RLIMIT_NPROC", "RLIMIT_MEMLOCK")}
        R["cpu"] = {"logical_count": os.cpu_count(), "affinity": sorted(os.sched_getaffinity(0))}
        R["proc"] = {name: read("/proc/" + name, 16384) for name in ("meminfo", "self/limits", "self/status")}
        stat, fs = os.stat(TASK_PARENT), os.statvfs(TASK_PARENT)
        R["disk"] = {"path": TASK_PARENT, "device": stat.st_dev, "free_for_user_bytes": fs.f_bavail * fs.f_frsize,
                     "free_blocks_bytes": fs.f_bfree * fs.f_frsize, "total_bytes": fs.f_blocks * fs.f_frsize,
                     "flags": fs.f_flag, "observed_readonly": bool(fs.f_flag & os.ST_RDONLY),
                     "space_reserved": False, "writability_test_performed": False}
        cgroups()
        packages()
        gpu()
        R["model_modules_after"] = sorted(model_names.intersection(sys.modules))
        if R["model_modules_before"] or R["model_modules_after"]:
            raise RuntimeError("model module already present or unexpectedly loaded; no clean metadata-only observation")
        check()
        R["observation_complete"] = True
    except Exception as exc:
        R["errors"].append(repr(exc))
    R["elapsed_seconds"] = time.monotonic() - START
    R["usage"] = {name: {"user_cpu_seconds": r.ru_utime, "system_cpu_seconds": r.ru_stime,
                          "linux_peak_rss_bytes": r.ru_maxrss * 1024}
                  for name, r in (("self", resource.getrusage(resource.RUSAGE_SELF)),
                                  ("reaped_children", resource.getrusage(resource.RUSAGE_CHILDREN)))}
    R["peak_rss_values_not_additive"] = True
    raw = (json.dumps(R, sort_keys=True, allow_nan=False) + "\n").encode()
    if len(raw) > 262144:
        raw = (json.dumps({"schema": R["schema"], "observation_complete": False, "model_input_admitted": False,
                           "error": "complete report exceeds 262144 bytes; no passing observation",
                           "oversize_report_bytes": len(raw), "oversize_report_sha256": hashlib.sha256(raw).hexdigest()}) + "\n").encode()
        R["observation_complete"] = False
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()
    return 0 if R["observation_complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
