"""Actual process-group termination, EOF and sampled resource accounting."""
import hashlib
import json
import os
from pathlib import Path
import resource
import selectors
import signal
import stat
import subprocess
import time

HARD_BYTES = 8 * 1024**3
STOP_BYTES = 6 * 1024**3
LOG_BYTES = 64 * 1024**2
FILE_COUNT_LIMIT = 88000


def write_json(path, value):
    data = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    with path.open("xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    return dict(path=str(path), bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def identity(path):
    total, digest = 0, hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            block = handle.read(1048576)
            if not block:
                break
            total += len(block)
            digest.update(block)
    return dict(path=str(path), bytes=total, sha256=digest.hexdigest())


class Guard:
    def __init__(self, root, wall_seconds):
        self.root, self.wall = root, wall_seconds
        self.start, self.cpu = time.monotonic(), time.process_time()
        self.last_scan = self.start
        self.max_scan_gap = self.maximum_bytes = self.scans = 0
        self.latest = dict(bytes=0, files=0, directories=0)

    def check(self):
        if time.monotonic()-self.start >= self.wall:
            raise RuntimeError("PROGRAM_WALL_LIMIT")

    def scan(self):
        self.check()
        total, files, directories = 0, 0, 0
        for directory, children, names in os.walk(self.root, followlinks=False):
            directories += 1
            if directories > 50000:
                raise RuntimeError("DIRECTORY_COUNT_LIMIT")
            for name in children + names:
                try:
                    item = os.lstat(Path(directory) / name)
                except FileNotFoundError:
                    continue
                if not stat.S_ISDIR(item.st_mode):
                    files += 1
                    total += item.st_size
            if files > FILE_COUNT_LIMIT:
                raise RuntimeError("FILE_COUNT_LIMIT")
        now = time.monotonic()
        self.max_scan_gap = max(self.max_scan_gap, now-self.last_scan)
        self.last_scan, self.scans = now, self.scans+1
        self.maximum_bytes = max(self.maximum_bytes, total)
        self.latest = dict(bytes=total, files=files, directories=directories)
        if total >= STOP_BYTES:
            raise RuntimeError("SAMPLED_STORAGE_STOP")
        return self.latest

    def snapshot(self):
        own, children = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
        return dict(wall_seconds=time.monotonic()-self.start, parent_cpu_seconds=time.process_time()-self.cpu,
            child_user_seconds=children.ru_utime, child_system_seconds=children.ru_stime,
            parent_peak_rss_kib=own.ru_maxrss, cumulative_children_peak_rss_kib=children.ru_maxrss,
            maximum_sampled_bytes=self.maximum_bytes, latest_scan=self.latest,
            storage_samples=self.scans, maximum_completed_sample_gap_seconds=self.max_scan_gap,
            storage_guard="sampled apparent bytes, 6 GiB stop / 8 GiB final admission; not a filesystem project quota")


def final_command_check(started, seconds, guard):
    guard_error = None
    try:
        guard.check()
    except Exception as error:
        guard_error = dict(type=type(error).__name__, message=str(error))
    checked = time.monotonic()
    command_ok = checked-started < seconds
    program_ok = checked-guard.start < guard.wall
    reason = None if command_ok and program_ok and guard_error is None else (
        "COMMAND_WALL_LIMIT" if not command_ok else
        "PROGRAM_WALL_LIMIT" if not program_ok else "FINAL_PROGRAM_GUARD_FAILED")
    return dict(schema="hepta.native-command.final-postcondition.v1",
        started_monotonic=started, checked_monotonic=checked,
        command_deadline_monotonic=started+seconds, program_deadline_monotonic=guard.start+guard.wall,
        elapsed_seconds=checked-started, command_seconds=seconds, program_seconds=guard.wall,
        command_deadline_satisfied=command_ok, program_deadline_satisfied=program_ok,
        guard_error=guard_error, stop_reason=reason, timed_out=not command_ok or not program_ok,
        passed=reason is None)


def command(logdir, name, argv, cwd, overrides, seconds, guard):
    guard.scan()
    outpath, errpath = logdir/(name+".stdout"), logdir/(name+".stderr")
    before = guard.snapshot()
    write_json(logdir/(name+".RESERVATION.json"), dict(argv=argv, cwd=str(cwd),
        environment_overrides=overrides, command_wall_seconds=seconds, usage_before=before))
    env = dict(os.environ)
    env.update(overrides)
    started, reason, terminated = time.monotonic(), None, None
    process, launch_error = None, None
    counts = {key: dict(seen=0, stored=0, eof=False) for key in ("stdout", "stderr")}
    handles = {"stdout": outpath.open("xb"), "stderr": errpath.open("xb")}
    selector = selectors.DefaultSelector()
    try:
        with open("/dev/null", "rb", buffering=0) as null_input:
            process = subprocess.Popen(argv, cwd=cwd, env=env, stdin=null_input,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
        for key, stream in (("stdout", process.stdout), ("stderr", process.stderr)):
            os.set_blocking(stream.fileno(), False)
            selector.register(stream, selectors.EVENT_READ, key)
        while selector.get_map():
            now = time.monotonic()
            if reason is None:
                try:
                    guard.check()
                    if now-started >= seconds:
                        raise RuntimeError("COMMAND_WALL_LIMIT")
                    if now-guard.last_scan >= 0.5:
                        guard.scan()
                except Exception as error:
                    reason = str(error)
            if reason is not None and terminated is None:
                terminated = time.monotonic()
                try:
                    os.killpg(process.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
            if terminated is not None:
                if time.monotonic()-terminated >= 2:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                if time.monotonic()-terminated >= 5:
                    break
            for item, _ in selector.select(timeout=0.1):
                block = os.read(item.fileobj.fileno(), 65536)
                if not block:
                    counts[item.data]["eof"] = True
                    selector.unregister(item.fileobj)
                    item.fileobj.close()
                    continue
                row = counts[item.data]
                row["seen"] += len(block)
                available = max(0, LOG_BYTES-sum(x["stored"] for x in counts.values()))
                prefix = block[:available]
                handles[item.data].write(prefix)
                row["stored"] += len(prefix)
                if len(prefix) != len(block) and reason is None:
                    reason = "COMBINED_OUTPUT_CAP"
        if process.poll() is None:
            try:
                process.wait(timeout=max(0.01, min(2, seconds-(time.monotonic()-started))))
            except subprocess.TimeoutExpired:
                reason = reason or "PROCESS_NOT_EXITED_AFTER_EOF"
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
        process.wait(timeout=2)
    except Exception as error:
        launch_error = dict(type=type(error).__name__, message=str(error))
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait(timeout=2)
    finally:
        for item in list(selector.get_map().values()):
            item.fileobj.close()
        selector.close()
        for handle in handles.values():
            handle.flush()
            os.fsync(handle.fileno())
            handle.close()
    for key, path in (("stdout", outpath), ("stderr", errpath)):
        counts[key].update(identity(path))
        counts[key]["truncated"] = counts[key]["seen"] != counts[key]["stored"]
    code = None if process is None else process.returncode
    complete = all(row["eof"] and not row["truncated"] for row in counts.values())
    final = final_command_check(started, seconds, guard)
    reason = reason or final["stop_reason"]
    result = dict(name=name, argv=argv, cwd=str(cwd), environment_overrides=overrides,
        returncode=code, launch_error=launch_error, stop_reason=reason, streams=counts,
        complete_double_eof=complete, elapsed_seconds=final["elapsed_seconds"],
        final_postcondition=final,
        timed_out=final["timed_out"] or reason in (
            "COMMAND_WALL_LIMIT", "PROGRAM_WALL_LIMIT", "PROCESS_NOT_EXITED_AFTER_EOF"),
        succeeded=code == 0 and launch_error is None and reason is None and complete and final["passed"],
        usage_before=before, usage_after=guard.snapshot())
    write_json(logdir/(name+".RESULT.json"), result)
    return result
