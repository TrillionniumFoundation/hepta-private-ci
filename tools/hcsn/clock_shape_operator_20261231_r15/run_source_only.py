"""R15 source-only supervisor: one worker, a fixed 70-second outer alarm."""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import time
import zipfile

REQUEST = "hcsn-clock-shape-r15-20261231-v1"
WORK_NAME = "hcsn_clock_shape_r15_37790bba_v1"
ARTIFACT = "CLOCK_SHAPE_R15_RESULTS.zip"
QUALIFIER_SHA = "127e28cbb0f3e33309d5bf108d197528c0f785ea0a85e7429af917827f7d1072"
MAX_ARCHIVE = 8 << 20
MAX_FILES = 128

def require(ok, text):
    if not ok:
        raise ValueError(text)

def identity(path):
    st = path.lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1, "Unaliased regular artifact")
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def fs_type(path):
    matches = []
    for line in Path("/proc/self/mountinfo").read_text().splitlines():
        before, after = line.split(" - ", 1)
        mount = Path(before.split()[4].replace("\\040", " ").replace("\\134", "\\"))
        if path == mount or mount in path.parents:
            matches.append((len(str(mount)), str(mount), after.split()[0]))
    require(bool(matches), "Known backing filesystem")
    _, mount, kind = max(matches)
    require(kind not in ("tmpfs", "ramfs", "proc", "sysfs", "devtmpfs"), "Disk filesystem required")
    return {"mount": mount, "type": kind}

def atomic_json(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
    require(len(raw) <= 1 << 20, "Bounded supervisor JSON")
    tmp = path.with_name(path.name + ".partial")
    with tmp.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp, path)
    require(path.read_bytes() == raw, "Supervisor readback")
    return identity(path)

def start_ticks(pid):
    text = Path("/proc/%d/stat" % pid).read_text()
    return int(text.rsplit(")", 1)[1].split()[19])

def source_snapshot(source, manifest):
    expected = set(manifest["sources"])
    require({p.name for p in source.iterdir()} == expected | {"EXECUTION_MANIFEST.json"},
            "Exact source directory membership")
    result = {}
    for name, wanted in manifest["sources"].items():
        require("/" not in name and name not in (".", ".."), "Flat source name")
        result[name] = identity(source / name)
        require(result[name] == wanted, "Frozen source differs: " + name)
    return result

def child_setup(fd, parent_pid, cpu):
    libc = ctypes.CDLL(None, use_errno=True)
    require(os.getppid() == parent_pid, "Same parent before child setup")
    require(libc.prctl(1, signal.SIGKILL, 0, 0, 0) == 0, "Set PDEATHSIG")
    value = ctypes.c_int()
    require(libc.prctl(2, ctypes.byref(value), 0, 0, 0) == 0
            and value.value == signal.SIGKILL and os.getppid() == parent_pid,
            "PDEATHSIG readback and parent identity")
    os.sched_setaffinity(0, {cpu})
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (55, 59))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    row = {"pid": os.getpid(), "ppid": os.getppid(), "pgid": os.getpgrp(),
           "start_ticks": start_ticks(os.getpid()), "pdeathsig": value.value,
           "AS": list(resource.getrlimit(resource.RLIMIT_AS)),
           "CPU": list(resource.getrlimit(resource.RLIMIT_CPU)),
           "FSIZE": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
           "affinity": sorted(os.sched_getaffinity(0))}
    raw = (json.dumps(row, sort_keys=True) + "\n").encode()
    require(os.write(fd, raw) == len(raw), "Complete child handshake")
    os.close(fd)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--work", required=True)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--bootstrap-start", required=True, type=float)
    args = parser.parse_args()
    started = args.bootstrap_start
    root = Path.cwd()
    work = Path(args.work)
    require(work == root / WORK_NAME and work.is_dir() and not work.is_symlink(),
            "Exact exclusive transport work root")
    require(0 <= time.monotonic() - started < 10, "Bounded source preparation prefix")
    require(signal.getsignal(signal.SIGALRM) == signal.SIG_DFL
            and 0 < signal.getitimer(signal.ITIMER_REAL)[0] <= 70,
            "Existing unextended default 70-second bootstrap alarm")
    source = work / "source"
    out_parent = work / "outputs"
    out_parent.mkdir(exist_ok=False)
    logs = work / "logs"
    logs.mkdir(exist_ok=False)
    state_path = work / "SUPERVISOR.json"
    record = {"schema": "hepta.hcsn.r15.source-only-supervisor.v1",
              "accepted": False, "request_id": REQUEST,
              "new_worker_starts": 0, "spawn_attempted": False,
              "spawn_returned": False, "worker_execution_count": 0,
              "worker_exit": None, "worker_reaped": None,
              "group_absence_observation": None, "failures": [],
              "cleanup_errors": [], "cleanup_signals": [],
              "source_before": {}, "source_after": {},
              "runtime_adopted": False, "original_requests_replayed": 0}
    child = None
    read_fd = write_fd = None
    manifest = None
    def save():
        atomic_json(state_path, record)
    save()
    try:
        require(root == root.resolve() and source == source.resolve(), "Canonical nonsymlink roots")
        for forbidden in ("/tmp", "/dev/shm", "/run", "/proc", "/sys"):
            require(not (root == Path(forbidden) or Path(forbidden) in root.parents),
                    "Rejected temporary or pseudo root")
        actual_fs = fs_type(root)
        allowed = os.sched_getaffinity(0)
        require(bool(allowed), "CPU affinity available")
        cpu = min(allowed)
        os.sched_setaffinity(0, {cpu})
        require(resource.getrlimit(resource.RLIMIT_AS) == (128 << 20, 128 << 20),
                "Actual parent AS128 MiB")
        require(resource.getrlimit(resource.RLIMIT_CORE) == (0, 0), "No core dump")
        record["resources"] = {
            "parent_AS": list(resource.getrlimit(resource.RLIMIT_AS)),
            "parent_CPU": list(resource.getrlimit(resource.RLIMIT_CPU)),
            "parent_FSIZE": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            "affinity": sorted(os.sched_getaffinity(0)),
            "filesystem": actual_fs, "outer_alarm_seconds": 70,
            "worker_program_alarm_seconds": 60, "science_seconds": 20,
            "parent_plus_single_worker_AS_bound_bytes": 256 << 20,
            "provider_whole_runtime_memory_bound_claimed": False,
            "cloud_profile_wall_seconds_if_admitted": 600,
            "actual_provider_contract_is_external_receipt": True,
            "archive_max_bytes": MAX_ARCHIVE}
        manifest_path = source / "EXECUTION_MANIFEST.json"
        require(identity(manifest_path)["sha256"] == args.manifest_sha256, "Manifest pin")
        manifest = json.loads(manifest_path.read_text())
        record["manifest_identity"] = identity(manifest_path)
        require(manifest["qualifier_sha256"] == QUALIFIER_SHA, "Exact scientific source")
        record["source_before"] = source_snapshot(source, manifest)
        require(os.statvfs(work).f_bavail * os.statvfs(work).f_frsize >= 2 << 20,
                "At least 2 MiB free before the worker")
        argv = [sys.executable, "-I", "-B", str(source / "qualify_clock_shape.py"),
                "--output", str(out_parent / REQUEST), "--cpu", str(cpu),
                "--source-sha256", QUALIFIER_SHA]
        record["worker_argv"] = argv
        read_fd, write_fd = os.pipe2(os.O_CLOEXEC)
        parent_pid = os.getpid()
        with (logs / "worker.stdout").open("xb") as stdout, (logs / "worker.stderr").open("xb") as stderr:
            record.update(spawn_attempted=True, new_worker_starts=None, worker_execution_count=None)
            save()
            child = subprocess.Popen(argv, cwd=source, stdin=subprocess.DEVNULL,
                stdout=stdout, stderr=stderr, start_new_session=True,
                pass_fds=(write_fd,), preexec_fn=lambda: child_setup(write_fd, parent_pid, cpu))
            record.update(spawn_returned=True, new_worker_starts=1,
                          worker_execution_count=1, pid=child.pid)
            save()
            record.update(pgid=os.getpgid(child.pid), start_ticks=start_ticks(child.pid))
            save()
            os.close(write_fd)
            write_fd = None
            raw = os.read(read_fd, 4096)
            record["child_handshake"] = json.loads(raw)
            os.close(read_fd)
            read_fd = None
            handshake = record["child_handshake"]
            require(handshake == {
                "pid": child.pid, "ppid": parent_pid, "pgid": child.pid,
                "start_ticks": record["start_ticks"], "pdeathsig": signal.SIGKILL,
                "AS": [128 << 20, 128 << 20], "CPU": [55, 59],
                "FSIZE": [1 << 20, 1 << 20], "affinity": [cpu]}, "Exact worker handshake")
            require(record["pgid"] == child.pid, "Owned worker process group")
            save()
            while time.monotonic() - started < 64:
                done = os.waitid(os.P_PID, child.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
                if done is not None:
                    record["exit_observed_without_reap"] = {"code": done.si_code, "status": done.si_status}
                    break
                time.sleep(0.02)
            else:
                raise TimeoutError("Fixed outer worker supervision deadline")
    except BaseException as error:
        record["failures"].append({"type": type(error).__name__, "message": str(error)})
    finally:
        for descriptor in (read_fd, write_fd):
            if descriptor is not None:
                try:
                    os.close(descriptor)
                except BaseException as error:
                    record["cleanup_errors"].append({"phase": "close", "type": type(error).__name__, "message": str(error)})
        if child is not None:
            # WNOWAIT keeps the leader PID allocated until all group signals are sent.
            for signum in (signal.SIGTERM, signal.SIGKILL):
                try:
                    require(os.getpgid(child.pid) == child.pid
                            and start_ticks(child.pid) == record["start_ticks"], "Anchored group identity")
                    os.killpg(child.pid, signum)
                    record["cleanup_signals"].append(int(signum))
                except ProcessLookupError:
                    pass
                except BaseException as error:
                    record["cleanup_errors"].append({"phase": "signal", "type": type(error).__name__, "message": str(error)})
                if signum == signal.SIGTERM:
                    time.sleep(0.05)
            try:
                record["worker_exit"] = child.wait(timeout=2)
                record["worker_reaped"] = True
            except BaseException as error:
                record["cleanup_errors"].append({"phase": "wait", "type": type(error).__name__, "message": str(error)})
                record["worker_reaped"] = child.returncode is not None
            if record["worker_reaped"]:
                record["group_absence_observation"] = False
                for _ in range(20):
                    try:
                        os.killpg(child.pid, 0)
                    except ProcessLookupError:
                        record["group_absence_observation"] = True
                        break
                    except BaseException as error:
                        record["cleanup_errors"].append({"phase": "group_observe", "type": type(error).__name__, "message": str(error)})
                        break
                    time.sleep(0.01)
        try:
            require(manifest is not None, "Manifest was admitted")
            record["source_after"] = source_snapshot(source, manifest)
            require(record["source_after"] == record["source_before"], "Sources unchanged")
            record["manifest_after"] = identity(source / "EXECUTION_MANIFEST.json")
            require(record["manifest_after"] == record["manifest_identity"], "Manifest unchanged")
            result_path = out_parent / REQUEST / "RESULTS.json"
            result = json.loads(result_path.read_text())
            record["scientific_result"] = identity(result_path)
            record["scientific_accepted"] = result.get("accepted") is True
            record["qualified_fields"] = result.get("qualified_field_files")
            require(record["worker_exit"] == 0 and record["worker_reaped"] is True
                    and record["group_absence_observation"] is True
                    and not record["cleanup_errors"] and not record["failures"], "Confirmed worker lifecycle")
            require(record["scientific_accepted"] and record["qualified_fields"] == 18, "Actual scientific gates")
            record["accepted"] = True
        except BaseException as error:
            record["failures"].append({"phase": "postflight", "type": type(error).__name__, "message": str(error)})
            record["accepted"] = False
        record["elapsed_before_archive_seconds"] = time.monotonic() - started
        self_usage = resource.getrusage(resource.RUSAGE_SELF)
        child_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        record["rusage"] = {
            "parent_user_seconds": self_usage.ru_utime, "parent_system_seconds": self_usage.ru_stime,
            "parent_maxrss_bytes": self_usage.ru_maxrss * 1024,
            "children_user_seconds": child_usage.ru_utime, "children_system_seconds": child_usage.ru_stime,
            "children_maxrss_bytes": child_usage.ru_maxrss * 1024,
            "children_maxrss_is_not_aggregate_peak": True}
        save()
    archive = root / ARTIFACT
    collection = {"schema": "hepta.hcsn.r15.source-only-collection.v1",
                  "accepted": False, "scientific_and_lifecycle_accepted": record["accepted"],
                  "artifact": ARTIFACT, "members": [], "failures": []}
    archive_created = False
    try:
        require(not archive.exists() and not archive.is_symlink(), "Exclusive output archive")
        entries = list(work.rglob("*"))
        require(not any(p.is_symlink() for p in entries), "No archive symlinks")
        paths = sorted(p for p in entries if not p.is_dir())
        require(1 <= len(paths) <= MAX_FILES, "Fixed archive member count")
        require(sum(p.lstat().st_size for p in paths) <= MAX_ARCHIVE, "Total retained raw byte bound")
        with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            archive_created = True
            for path in paths:
                item = identity(path)
                require(item["bytes"] <= 1 << 20, "Per-member artifact bound")
                name = path.relative_to(work).as_posix()
                z.write(path, name)
                collection["members"].append(dict(path=name, **item))
        collection["archive"] = identity(archive)
        require(collection["archive"]["bytes"] <= MAX_ARCHIVE, "Archive byte bound")
        require(time.monotonic() - started < 70, "Outer wall including archive")
        collection["accepted"] = record["accepted"]
    except BaseException as error:
        collection["failures"].append({"type": type(error).__name__, "message": str(error)})
        if archive_created and archive.is_file() and not archive.is_symlink():
            collection["retained_partial_archive"] = identity(archive)
    collection["elapsed_including_archive_seconds"] = time.monotonic() - started
    collection_identity = atomic_json(work / "COLLECTION.json", collection)
    collection["durable_collection_identity"] = collection_identity
    collection["elapsed_through_collection_write_seconds"] = time.monotonic() - started
    if collection["elapsed_through_collection_write_seconds"] >= 70:
        collection["accepted"] = False
        collection["failures"].append({"type": "TimeoutError", "message": "Outer wall through collection write"})
    print(json.dumps(collection, sort_keys=True), flush=True)
    return 0 if collection["accepted"] else 1

if __name__ == "__main__":
    sys.dont_write_bytecode = True
    raise SystemExit(main())
