"""One owned stdlib worker per fixed environment stage; no science or installation."""
import time
OWNER_ENTRY_MONOTONIC = time.monotonic()
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import platform
import resource
import selectors
import stat
import subprocess
import sys

SOURCE = Path(__file__).resolve().parent
ROOT_NAME = "pft971240-rankone-exact-env-v1"
LOG_CAP = 4 << 20
RECEIPT_CAP = 1 << 20
DISK_STOP = 4 << 30
NORMAL_SECONDS = {"acquire": 585.0, "verify": 50.0}
TOTAL_SECONDS = {"acquire": 600, "verify": 60}
CPU = {"acquire": (60, 90), "verify": (30, 45)}
REPORT = {"schema": "pft.rankone.environment-owner.v1", "completed": False, "errors": [],
          "worker_spawn_attempted": 0, "worker_spawn_returned": 0, "child_terminal_received": False,
          "terminal_unknown": False, "complete_child_cost_available": False,
          "observed_wait4_usage": None, "source_before": None, "source_after": None,
          "whole_child_tree_cpu_seconds": None, "waited_process_peak_rss_kib": None,
          "intent_written": False, "model_loads": 0, "scientific_calls": 0, "installations": 0}

class SupplyFailure(Exception):
    pass

def need(ok, code):
    if not ok:
        raise SupplyFailure(code)

def error(stage, ex):
    rec = {"stage": stage, "type": type(ex).__name__}
    if isinstance(ex, SupplyFailure):
        rec["code"] = str(ex)
    if isinstance(ex, OSError) and isinstance(ex.errno, int):
        rec["errno"] = ex.errno
    REPORT["errors"].append(rec)

def encoded(obj):
    return (json.dumps(obj, ensure_ascii=True, sort_keys=True, allow_nan=False,
                       separators=(",", ":")) + "\n").encode("ascii")

def parsed(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, "DUPLICATE_JSON_KEY")
            out[key] = value
        return out
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(SupplyFailure("NONFINITE_JSON")))

def read_bound(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        st = os.fstat(fd)
        need(stat.S_ISREG(st.st_mode) and st.st_size <= cap, "FILE_TYPE_SIZE")
        pieces, total = [], 0
        while True:
            data = os.read(fd, min(65536, cap - total + 1))
            REPORT["read_bytes_returned"] = REPORT.get("read_bytes_returned", 0) + len(data)
            if not data:
                break
            total += len(data)
            need(total <= cap, "FILE_CAP")
            pieces.append(data)
        after = os.fstat(fd)
        need((st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns) ==
             (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns) and total == st.st_size,
             "FILE_CHANGED")
        return b"".join(pieces)
    finally:
        os.close(fd)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def write_new(path, raw, cap):
    need(len(raw) <= cap, "WRITE_CAP")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        pos = 0
        while pos < len(raw):
            n = os.write(fd, memoryview(raw)[pos:pos+65536])
            need(n > 0, "WRITE_SHORT")
            pos += n
        os.fsync(fd)
    finally:
        os.close(fd)
    d = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(d)
    finally:
        os.close(d)
    return pin(raw)

def source_identity(freeze):
    need(freeze["schema"] == "pft.rankone.environment-ab-source-freeze.v1", "FREEZE_SCHEMA")
    files = freeze["files"]
    need(isinstance(files, dict) and 3 <= len(files) <= 16, "SOURCE_ROSTER")
    actual_python = {p.name for p in SOURCE.iterdir() if p.name.endswith(".py")}
    need(actual_python == {"env_supply_owner.py", "env_supply_worker.py",
                           "wire_process_cleanup_v2.py"}, "PYTHON_SOURCE_ROSTER")
    out = {}
    for name, expected in sorted(files.items()):
        need("/" not in name and "\\" not in name and name not in ("", ".", ".."), "SOURCE_PATH")
        raw = read_bound(SOURCE / name, 262144)
        out[name] = pin(raw)
        need(out[name] == expected, "SOURCE_PIN")
    return out

def disk_size(root):
    total = count = 0
    for current, dirs, files in os.walk(root, followlinks=False):
        for name in dirs + files:
            count += 1
            try:
                st = os.lstat(Path(current) / name)
            except FileNotFoundError:
                REPORT["disk_monitor_disappeared_entries"] = REPORT.get("disk_monitor_disappeared_entries", 0) + 1
                continue
            need(count <= 100000 and not stat.S_ISLNK(st.st_mode), "DISK_SCAN_ROSTER")
            need(stat.S_ISREG(st.st_mode) or stat.S_ISDIR(st.st_mode), "DISK_SCAN_TYPE")
            if stat.S_ISREG(st.st_mode):
                total += st.st_size
                need(total <= DISK_STOP, "DISK_MONITOR_THRESHOLD")
    REPORT["disk_observed_bytes_max"] = max(REPORT.get("disk_observed_bytes_max", 0), total)
    REPORT["disk_monitor_completed"] = REPORT.get("disk_monitor_completed", 0) + 1

def child_limits(stage):
    resource.setrlimit(resource.RLIMIT_CPU, CPU[stage])
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    cap = (200 << 20) if stage == "acquire" else (1 << 30)
    resource.setrlimit(resource.RLIMIT_FSIZE, (cap, cap))

def drain(selector, streams, buffers):
    for key, _ in selector.select(0.05):
        stream = key.data
        try:
            data = os.read(key.fd, 65536)
        except BlockingIOError:
            continue
        info = REPORT["logs"][stream]
        info["bytes_returned"] += len(data)
        if not data:
            selector.unregister(key.fd)
            streams[stream]["pipe"].close()
            info["eof"] = True
            continue
        keep = data[:max(0, LOG_CAP - info["bytes_stored"])]
        done = 0
        while done < len(keep):
            n = os.write(streams[stream]["fd"], memoryview(keep)[done:])
            need(n > 0, "LOG_SHORT_WRITE")
            buffers[stream].extend(keep[done:done+n])
            done += n
            info["bytes_stored"] += n
        if len(keep) != len(data):
            info["truncated"] = True
            raise SupplyFailure("LOG_CAP_" + stream.upper())

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=("acquire", "verify"), required=True)
    parser.add_argument("--task-root", required=True)
    parser.add_argument("--freeze-sha", required=True)
    args = parser.parse_args()
    stage, root = args.stage, Path(args.task_root)
    begin = OWNER_ENTRY_MONOTONIC
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    process = None
    selector = selectors.DefaultSelector()
    streams = {}
    buffers = {"stdout": bytearray(), "stderr": bytearray()}
    cleanup = None
    freeze = None
    child_started = None
    REPORT.update(stage=stage, runtime={"python": platform.python_version(),
                  "executable": sys.executable, "machine": platform.machine(),
                  "isolated": sys.flags.isolated, "no_site": sys.flags.no_site,
                  "dont_write_bytecode": sys.dont_write_bytecode})
    REPORT["logs"] = {k: {"bytes_returned": 0, "bytes_stored": 0, "eof": False, "truncated": False}
                      for k in buffers}
    try:
        need(sys.platform == "linux" and platform.python_version() == "3.14.4" and
             platform.machine() == "x86_64" and sys.flags.isolated == 1 and
             sys.flags.no_site == 1 and sys.dont_write_bytecode, "SUPPLY_HOST_RUNTIME")
        resource.setrlimit(resource.RLIMIT_CPU, CPU[stage])
        resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
        size_limit = (200 << 20) if stage == "acquire" else (1 << 30)
        resource.setrlimit(resource.RLIMIT_FSIZE, (size_limit, size_limit))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        affinity = sorted(os.sched_getaffinity(0))
        need(bool(affinity), "AFFINITY_EMPTY")
        os.sched_setaffinity(0, {affinity[0]})
        nice = os.getpriority(os.PRIO_PROCESS, 0)
        if nice < 15:
            os.nice(15 - nice)
        REPORT["observed_limits"] = {"affinity": sorted(os.sched_getaffinity(0)),
            "nice": os.getpriority(os.PRIO_PROCESS, 0),
            "cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
            "as": list(resource.getrlimit(resource.RLIMIT_AS)),
            "fsize": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            "core": list(resource.getrlimit(resource.RLIMIT_CORE))}
        raw_freeze = read_bound(SOURCE / "SOURCE_FREEZE_AB_V1.json", 65536)
        need(hashlib.sha256(raw_freeze).hexdigest() == args.freeze_sha, "FREEZE_PIN")
        freeze = parsed(raw_freeze)
        REPORT["freeze_identity"] = pin(raw_freeze)
        REPORT["source_before"] = source_identity(freeze)
        sys.path.insert(0, str(SOURCE))
        cleanup = importlib.import_module("wire_process_cleanup_v2")
        need(Path(cleanup.__file__).resolve() == SOURCE / "wire_process_cleanup_v2.py",
             "CLEANUP_MODULE_ORIGIN")
        need(root.is_absolute() and root.name == ROOT_NAME and not root.is_symlink(), "TASK_ROOT")
        if stage == "acquire":
            fs = os.statvfs(root.parent)
            need(fs.f_bavail * fs.f_frsize >= 6 << 30, "MINIMUM_FREE_SPACE")
            REPORT["filesystem_before_available_bytes"] = fs.f_bavail * fs.f_frsize
            root.mkdir(mode=0o700, exist_ok=False)
            parent_fd = os.open(root.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                os.fsync(parent_fd)
            finally:
                os.close(parent_fd)
        else:
            st = os.lstat(root)
            need(stat.S_ISDIR(st.st_mode) and st.st_uid == os.getuid() and
                 stat.S_IMODE(st.st_mode) == 0o700, "TASK_ROOT_OWNERSHIP")
            prior_raw = read_bound(root / "OWNER_ACQUIRE.json", RECEIPT_CAP)
            prior = parsed(prior_raw)
            need(prior["completed"] is True and prior["stage"] == "acquire" and
                 prior["child_exit_code"] == 0 and prior["child_terminal_received"] is True and
                 prior["source_before"] == prior["source_after"] == REPORT["source_before"] and
                 prior["worker_result"]["completed"] is True, "ACQUIRE_TERMINAL_GATE")
            REPORT["prior_owner_identity"] = pin(prior_raw)
        deadline = begin + NORMAL_SECONDS[stage]
        need(time.monotonic() < deadline, "DEADLINE_BEFORE_SPAWN")
        lock_pin = freeze["files"]["ENVIRONMENT_SUPPLY_LOCK_V1.json"]
        argv = [sys.executable, "-I", "-B", "-S", str(SOURCE / "env_supply_worker.py"),
                "--stage", stage, "--task-root", str(root), "--deadline", repr(deadline),
                "--lock-sha", lock_pin["sha256"], "--lock-bytes", str(lock_pin["bytes"])]
        if stage == "verify":
            acquired = prior["worker_result"]["acquisition_manifest"]
            argv += ["--acquired-bytes", str(acquired["bytes"]), "--acquired-sha", acquired["sha256"]]
        REPORT["worker_argv"] = argv
        intent = {"schema": "pft.rankone.environment-intent.v1", "stage": stage,
                  "argv": argv, "source_before": REPORT["source_before"],
                  "freeze_identity": REPORT["freeze_identity"],
                  "normal_deadline_seconds_from_owner_entry": NORMAL_SECONDS[stage],
                  "whole_stage_seconds": TOTAL_SECONDS[stage], "automatic_retry": False}
        REPORT["intent_identity"] = write_new(root / ("INTENT_" + stage.upper() + ".json"),
                                              encoded(intent), RECEIPT_CAP)
        REPORT["intent_written"] = True
        for stream in buffers:
            path = root / (stage + "." + stream)
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            streams[stream] = {"fd": fd, "path": path}
        env = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8"}
        REPORT["worker_spawn_attempted"] = 1
        child_started = time.monotonic()
        process = subprocess.Popen(argv, cwd=SOURCE, stdin=subprocess.DEVNULL,
                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env,
                   start_new_session=True, preexec_fn=lambda: child_limits(stage), close_fds=True)
        REPORT["worker_spawn_returned"] = 1
        for name in buffers:
            pipe = getattr(process, name)
            os.set_blocking(pipe.fileno(), False)
            streams[name]["pipe"] = pipe
            selector.register(pipe.fileno(), selectors.EVENT_READ, name)
        REPORT["wait4_attempted"] = REPORT["wait4_returned"] = 0
        next_disk = time.monotonic()
        while not (REPORT["child_terminal_received"] and not selector.get_map()):
            need(time.monotonic() < deadline, "NORMAL_DEADLINE")
            if not REPORT["child_terminal_received"]:
                REPORT["wait4_attempted"] += 1
                need(REPORT["wait4_attempted"] <= 12000, "WAIT4_POLL_CAP")
                waited = os.wait4(process.pid, os.WNOHANG)
                REPORT["wait4_returned"] += 1
                cleanup.observe_terminal(process, REPORT, waited, "normal_poll")
                need(time.monotonic() < deadline, "LATE_TERMINAL")
            drain(selector, streams, buffers)
            if time.monotonic() >= next_disk:
                disk_size(root)
                next_disk = time.monotonic() + 1
        disk_size(root)
        need(time.monotonic() < deadline, "DEADLINE_AFTER_FINAL_DISK")
        need(REPORT["child_exit_code"] == 0, "WORKER_EXIT")
        REPORT["worker_result"] = parsed(bytes(buffers["stdout"]))
        need(REPORT["worker_result"]["schema"] == "pft.rankone.environment-worker.v1" and
             REPORT["worker_result"]["stage"] == stage and
             REPORT["worker_result"]["completed"] is True and
             REPORT["worker_result"]["errors"] == [] and
             REPORT["worker_result"]["cleanup_errors"] == [], "WORKER_RESULT")
        need(not buffers["stderr"], "WORKER_STDERR_NONEMPTY")
    except BaseException as ex:
        error("run", ex)
    finally:
        if cleanup is not None:
            try:
                cleanup.cleanup_child(process, REPORT)
            except BaseException as ex:
                error("cleanup", ex)
        if process is not None:
            until = min(begin + TOTAL_SECONDS[stage] - 2, time.monotonic() + 1)
            while selector.get_map() and time.monotonic() < until:
                try:
                    drain(selector, streams, buffers)
                except BaseException as ex:
                    error("final_drain", ex)
                    break
        for name, info in streams.items():
            try:
                if "pipe" in info and not info["pipe"].closed:
                    info["pipe"].close()
                os.fsync(info["fd"])
                os.close(info["fd"])
                REPORT["logs"][name]["fsynced"] = True
                REPORT["logs"][name]["sha256"] = hashlib.sha256(buffers[name]).hexdigest()
            except BaseException as ex:
                error("log_close_" + name, ex)
        selector.close()
        if freeze is not None:
            try:
                REPORT["source_after"] = source_identity(freeze)
                need(REPORT["source_before"] == REPORT["source_after"], "SOURCE_AFTER")
            except BaseException as ex:
                error("source_after", ex)
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        if cleanup is not None:
            try:
                cleanup.finalize_cost(process, REPORT, before, after,
                    time.monotonic() - (child_started if child_started is not None else begin))
            except BaseException as ex:
                error("cost_finalize", ex)
                REPORT.update(complete_child_cost_available=False,
                              whole_child_tree_cpu_seconds=None, waited_process_peak_rss_kib=None)
        if process is None and REPORT["worker_spawn_attempted"]:
            REPORT.update(terminal_unknown=True, complete_child_cost_available=False,
                          whole_child_tree_cpu_seconds=None, waited_process_peak_rss_kib=None,
                          no_handle_scope="Popen attempted without returned handle; unknown partial child work")
        elif process is None:
            REPORT.update(terminal_unknown=False, complete_child_cost_available=True,
                          whole_child_tree_cpu_seconds=0.0, waited_process_peak_rss_kib=None)
        if "worker_result" not in REPORT and buffers["stdout"] and REPORT["logs"]["stdout"]["eof"]:
            try:
                REPORT["worker_result"] = parsed(bytes(buffers["stdout"]))
            except BaseException as ex:
                error("partial_worker_parse", ex)
        REPORT["complete_logs"] = all(x["eof"] and not x["truncated"] and x.get("fsynced", False)
                                      for x in REPORT["logs"].values())
        REPORT["completed"] = (not REPORT["errors"] and not REPORT.get("cleanup_errors", []) and
            REPORT.get("child_exit_code") == 0 and REPORT["child_terminal_received"] and
            REPORT["complete_logs"] and REPORT.get("worker_result", {}).get("completed") is True and
            REPORT["source_before"] == REPORT["source_after"] and
            time.monotonic() - begin < TOTAL_SECONDS[stage])
        REPORT["parent_compute_cutoff"] = {"wall_seconds": time.monotonic() - begin,
                                            "process_cpu_seconds_since_process_start": time.process_time()}
        REPORT["cost_scope"] = "wait4 owns the one worker; parent cutoff precedes final receipt/stdout serialization; H terminal/log completeness is separately required."
    raw = encoded(REPORT)
    need(len(raw) <= RECEIPT_CAP, "RECEIPT_CAP")
    try:
        write_new(root / ("OWNER_" + stage.upper() + ".json"), raw, RECEIPT_CAP)
    except BaseException as ex:
        error("owner_receipt_write", ex)
        REPORT["completed"] = False
        raw = encoded(REPORT)
        need(len(raw) <= RECEIPT_CAP, "FINAL_RECEIPT_CAP")
    try:
        done = 0
        while done < len(raw):
            n = os.write(1, memoryview(raw)[done:])
            need(n > 0, "OWNER_STDOUT_SHORT")
            done += n
    except BaseException:
        return 1
    return 0 if REPORT["completed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
