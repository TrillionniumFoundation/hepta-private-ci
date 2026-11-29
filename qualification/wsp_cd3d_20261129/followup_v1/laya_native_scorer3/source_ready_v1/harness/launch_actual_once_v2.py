"""One outer launch and complete terminal accounting for the fixed Laya suffix run."""
import argparse
import ctypes
import errno
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import time

ROOT = Path("/home/qq/.local/share/hepta-research/laya-s3-fixed-prefix-qualification-20261129-v2")
RUN_ID = "laya-scorer3-split-fixed-5b426868-once-v1"
PYTHON = "/usr/bin/python3.14"
PYTHON_SHA = "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"
RUNNER_SHA = "60e2f7a124a4cd437b674e71d2d00fa49e802d4c2703a39cd77c423f6d0f4ff4"
RUNNER_BYTES = 31754
WALL = 90
CPU = 30
AS_SOFT = 536870912
AS_HARD = 17179869184
RSS = 268435456
AGGREGATE_CPU = 65
AGGREGATE_MAXRSS = 2147483648
FILE_LIMIT = 2097152
FD_LIMIT = 256
GRACE = 5


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique(pairs):
    out = {}
    for key, value in pairs:
        require(key not in out, "duplicate JSON key")
        out[key] = value
    return out


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def identity(meta):
    return (meta.st_dev, meta.st_ino, meta.st_nlink, meta.st_size,
            meta.st_mtime_ns, meta.st_ctime_ns)


def capture(path, cap, expected=None, size=None):
    path = Path(path)
    require(path.is_absolute() and path.resolve() == path, "canonical captured file")
    before = path.stat(follow_symlinks=False)
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= cap,
            "bounded regular single-link file")
    if size is not None:
        require(before.st_size == size, "fixed captured bytes")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        opened = os.fstat(fd)
        chunks, count = [], 0
        while value := os.read(fd, min(1048576, cap + 1 - count)):
            count += len(value)
            require(count <= cap, "capture extent")
            chunks.append(value)
        require(identity(before) == identity(opened) == identity(os.fstat(fd)) ==
                identity(path.stat(follow_symlinks=False)), "capture changed")
        raw = b"".join(chunks)
    finally:
        os.close(fd)
    actual = sha(raw)
    require(expected is None or actual == expected, "captured full SHA")
    return {"path": str(path), "bytes": len(raw), "sha256": actual,
            "identity": list(identity(before))}, raw


def ordinary_python():
    require(Path(sys.executable).resolve() == Path(PYTHON), "actual outer interpreter")
    pin, _raw = capture(PYTHON, 16000000, PYTHON_SHA, 7477160)
    before = Path(PYTHON).stat(follow_symlinks=False)
    require(tuple(pin["identity"]) == identity(before), "interpreter changed after SHA")
    require(before.st_mode & (stat.S_ISUID | stat.S_ISGID) == 0, "set-ID interpreter")
    try:
        os.getxattr(PYTHON, "security.capability", follow_symlinks=False)
    except OSError as error:
        require(error.errno == errno.ENODATA, "interpreter capability state unavailable")
    else:
        raise ValueError("file-capability interpreter")
    after = Path(PYTHON).stat(follow_symlinks=False)
    require(identity(before) == identity(after) and before.st_mode == after.st_mode,
            "interpreter privilege state changed")
    return {**pin, "mode": before.st_mode, "set_id_absent": True, "security_capability_absent": True}


def sync_root():
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_new(name, value):
    require(Path(name).name == name, "outer receipt leaf")
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    require(len(raw) <= 524288, "outer receipt bound")
    fd = os.open(ROOT / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(raw)
        while view:
            count = os.write(fd, view)
            require(count > 0, "outer receipt short write")
            view = view[count:]
        os.fsync(fd)
    finally:
        os.close(fd)
    sync_root()
    return {"path": str(ROOT / name), "bytes": len(raw), "sha256": sha(raw)}


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--plan", required=True)
    parser.add_argument("--plan-sha256", required=True)
    args = parser.parse_args()
    require(len(args.plan_sha256) == 64 and all(c in "0123456789abcdef" for c in args.plan_sha256), "external plan SHA")
    plan_pin, plan_raw = capture(args.plan, 131072, args.plan_sha256)
    plan = decode(plan_raw)
    require(plan["run_id"] == RUN_ID and plan["requires_final_root_review"] is True and
            plan["automatic_retry"] is False, "fixed reviewed intent")
    require(plan["runner"]["sha256"] == RUNNER_SHA and plan["runner"]["bytes"] == RUNNER_BYTES and
            plan["runner"]["path"] == str(ROOT / "run_actual_once_v4.py"), "final source runner")
    require(plan["launcher"]["path"] == str(Path(__file__).resolve()), "actual launcher path")
    launcher_pin, _ = capture(plan["launcher"]["path"], 65536,
                             plan["launcher"]["sha256"], plan["launcher"]["bytes"])
    runner_pin, _ = capture(plan["runner"]["path"], 65536, RUNNER_SHA, RUNNER_BYTES)
    require(not (ROOT / "actual_once_v1").exists(), "original scientific run directory already exists")
    started_mono, started_boot, started_wall = time.monotonic(), time.clock_gettime(time.CLOCK_BOOTTIME), time.time()
    result = {"schema": "hepta.laya.scorer3.outer-terminal.v1", "status": "INCOMPLETE", "passed": False,
              "run_id": RUN_ID, "plan": plan_pin, "runner": runner_pin, "launcher": launcher_pin,
              "automatic_retry": False, "scientific_work_performed_by_launcher": 0,
              "inner_program_launch_upper": 1, "inner_pid": None, "inner_reaped": False,
              "unknown_inner_termination": False, "cpu_seconds_limit": CPU,
              "inner_as_soft_bytes": AS_SOFT, "inner_as_inherited_hard_bytes": AS_HARD,
              "inner_rss_bytes_limit": RSS, "wait4_aggregate_cpu_upper_seconds": AGGREGATE_CPU,
              "wait4_aggregate_maxrss_upper_bytes": AGGREGATE_MAXRSS,
              "complete_inner_wall_limit_seconds": WALL,
              "kill_reap_grace_seconds": GRACE}
    write_new("OUTER_RUN_ONCE_CLAIM_V1.json",
              {"run_id": RUN_ID, "plan_sha256": args.plan_sha256, "runner_sha256": RUNNER_SHA,
               "launcher_sha256": plan["launcher"]["sha256"], "original_boot_start": started_boot,
               "whole_wall_seconds": WALL, "retry_allowed": False})
    proc, usage, code = None, None, None
    peak_rss, kill_reason, kill_started = 0, None, None
    child_start_mono = child_start_boot = child_start_wall = None
    exit_code = 1
    stdout, stderr = ROOT / "OUTER_INNER_STDOUT_V1.log", ROOT / "OUTER_INNER_STDERR_V1.log"

    def elapsed():
        values = (time.monotonic() - started_mono, time.clock_gettime(time.CLOCK_BOOTTIME) - started_boot,
                  time.time() - started_wall)
        require(all(math.isfinite(x) and x >= 0 for x in values), "outer original clock moved backward")
        return max(values)

    try:
        inherited = {}
        for label, kind, needed in (("address_space", resource.RLIMIT_AS, AS_HARD),
                                     ("cpu", resource.RLIMIT_CPU, CPU),
                                     ("file_bytes", resource.RLIMIT_FSIZE, FILE_LIMIT),
                                     ("open_files", resource.RLIMIT_NOFILE, FD_LIMIT)):
            soft, hard = resource.getrlimit(kind)
            require(hard == resource.RLIM_INFINITY or hard >= needed, "inherited hard limit below frozen " + label)
            inherited[label] = {"soft": soft, "hard": hard, "required_hard": needed}
        result["inherited_limits_before_child"] = inherited
        result["ordinary_python"] = ordinary_python()
        expected_parent = os.getpid()
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
        libc.prctl.restype = ctypes.c_int

        def limits():
            if os.getppid() != expected_parent:
                os._exit(125)
            if libc.prctl(1, signal.SIGKILL, 0, 0, 0) != 0:
                os._exit(126)
            if os.getppid() != expected_parent:
                os._exit(125)
            resource.setrlimit(resource.RLIMIT_CPU, (CPU, CPU))
            resource.setrlimit(resource.RLIMIT_AS, (AS_SOFT, AS_HARD))
            resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_LIMIT, FILE_LIMIT))
            resource.setrlimit(resource.RLIMIT_NOFILE, (FD_LIMIT, FD_LIMIT))
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

        argv = [PYTHON, "-I", "-B", plan["runner"]["path"], "--plan", args.plan,
                "--plan-sha256", args.plan_sha256]
        result["argv"] = argv
        require(elapsed() < WALL, "original outer window expired before launch")
        with stdout.open("xb") as out, stderr.open("xb") as err:
            child_start_mono, child_start_boot, child_start_wall = time.monotonic(), time.clock_gettime(time.CLOCK_BOOTTIME), time.time()
            proc = subprocess.Popen(argv, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                    start_new_session=True, preexec_fn=limits)
            result["inner_pid"] = proc.pid
            write_new("OUTER_INNER_START_V1.json", {"pid": proc.pid, "argv": argv, "plan_sha256": args.plan_sha256,
                      "parent_death_signal": "SIGKILL", "expected_parent_pid": expected_parent,
                      "ordinary_python": result["ordinary_python"], "child_boot_start": child_start_boot})
            while True:
                pid, status, child_usage = os.wait4(proc.pid, os.WNOHANG)
                if pid:
                    usage = child_usage
                    code = os.waitstatus_to_exitcode(status)
                    proc.returncode = code
                    break
                try:
                    for line in Path("/proc/" + str(proc.pid) + "/status").read_text().splitlines():
                        if line.startswith("VmRSS:"):
                            peak_rss = max(peak_rss, int(line.split()[1]) * 1024)
                except FileNotFoundError:
                    pass
                if kill_reason is None:
                    try:
                        require(elapsed() < WALL, "complete original outer wall")
                        require(peak_rss <= RSS, "inner supervisor RSS")
                    except ValueError as error:
                        kill_reason = str(error)
                        os.killpg(proc.pid, signal.SIGKILL)
                        kill_started = time.clock_gettime(time.CLOCK_BOOTTIME)
                if kill_started is not None and time.clock_gettime(time.CLOCK_BOOTTIME) - kill_started > GRACE:
                    break
                time.sleep(0.02)
            result["complete_inner_process_monotonic_seconds"] = time.monotonic() - child_start_mono
            result["complete_inner_process_boottime_seconds"] = time.clock_gettime(time.CLOCK_BOOTTIME) - child_start_boot
            result["complete_inner_process_realtime_seconds"] = time.time() - child_start_wall
            out.flush()
            err.flush()
            os.fsync(out.fileno())
            os.fsync(err.fileno())
        require(usage is not None and kill_reason is None and code == 0, "inner program incomplete, killed or failed")
        require(elapsed() < WALL and usage.ru_utime + usage.ru_stime <= AGGREGATE_CPU and
                usage.ru_maxrss * 1024 <= AGGREGATE_MAXRSS, "complete terminal aggregate resource gate")
        inner_pin, inner_raw = capture(ROOT / "actual_once_v1/RESULT.json", 524288)
        inner = decode(inner_raw)
        result["inner_result"] = inner_pin
        require(inner["schema"] == "hepta.laya.scorer3.actual-once.v1" and inner["plan_sha256"] == args.plan_sha256 and
                inner["run_id"] == RUN_ID and inner["passed"] is True and
                inner["status"] == "PASS_FIXED_CACHED_PREFIX_SPLIT_QUALIFICATION" and
                inner["children_started"] == ["native", "reference", "checker"] and
                inner["all_started_children_reaped"] is True, "inner complete source-bound outcome")
        require(inner["supervisor_peak_rss_bytes"] <= RSS and
                inner["supervisor_cpu_user_seconds"] + inner["supervisor_cpu_system_seconds"] <= CPU,
                "inner supervisor RUSAGE_SELF resource gate")
        result["inner_supervisor_self_peak_rss_bytes"] = inner["supervisor_peak_rss_bytes"]
        result["inner_supervisor_self_cpu_user_seconds"] = inner["supervisor_cpu_user_seconds"]
        result["inner_supervisor_self_cpu_system_seconds"] = inner["supervisor_cpu_system_seconds"]
        capture(plan["runner"]["path"], 65536, RUNNER_SHA, RUNNER_BYTES)
        ordinary_python()
        require(elapsed() < WALL, "original outer window after full result authentication")
        result["status"] = "PASS_COMPLETE_FIXED_SUFFIX_RUN_TERMINAL"
        result["passed"] = True
        exit_code = 0
    except BaseException as error:
        result["status"] = "FAIL_OR_UNKNOWN_NO_RETRY"
        result["error"] = {"type": type(error).__name__, "message": str(error)}
    finally:
        if proc is not None and usage is None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            cleanup_start = time.clock_gettime(time.CLOCK_BOOTTIME)
            while time.clock_gettime(time.CLOCK_BOOTTIME) - cleanup_start <= GRACE:
                pid, status, child_usage = os.wait4(proc.pid, os.WNOHANG)
                if pid:
                    usage = child_usage
                    code = os.waitstatus_to_exitcode(status)
                    proc.returncode = code
                    break
                time.sleep(0.02)
            kill_reason = kill_reason or "outer_exception_or_incomplete"
        result["returncode"] = code
        result["inner_reaped"] = usage is not None
        result["unknown_inner_termination"] = proc is not None and usage is None
        result["kill_reason"] = kill_reason
        result["sampled_peak_rss_bytes"] = peak_rss
        result["wait4_aggregate_cpu_user_seconds"] = None if usage is None else usage.ru_utime
        result["wait4_aggregate_cpu_system_seconds"] = None if usage is None else usage.ru_stime
        result["wait4_aggregate_maxrss_bytes"] = None if usage is None else usage.ru_maxrss * 1024
        result["wait4_accounting_scope"] = "Linux wait4 uses RUSAGE_BOTH for the selected child, including descendants that it waited for. Do not add inner child CPU to this aggregate a second time. The returned maxrss is a maximum, not the sum or simultaneous aggregate RSS."
        result["inner_budget_semantics_on_incomplete"] = "No refund or replacement. Inner science may be partial/unknown within its original two-child/four-phase/2048-row budget; read original START/CHARGE/phase records before tightening bounds."
        for label, path in (("stdout", stdout), ("stderr", stderr)):
            if path.exists():
                try:
                    result[label] = capture(path, FILE_LIMIT)[0]
                except BaseException as error:
                    result[label + "_capture_error"] = type(error).__name__ + ": " + str(error)
                    result["status"], result["passed"], exit_code = "FAIL_OR_UNKNOWN_NO_RETRY", False, 1
        try:
            require(elapsed() < WALL, "outer window through terminal capture")
        except ValueError as error:
            result["final_window_error"] = str(error)
            result["status"], result["passed"], exit_code = "FAIL_OR_UNKNOWN_NO_RETRY", False, 1
        result["outer_elapsed_before_receipt_monotonic_seconds"] = time.monotonic() - started_mono
        result["outer_elapsed_before_receipt_boottime_seconds"] = time.clock_gettime(time.CLOCK_BOOTTIME) - started_boot
        result["outer_elapsed_before_receipt_realtime_seconds"] = time.time() - started_wall
        result["timing_scope"] = "Complete inner process durations include interpreter startup, inner RESULT publication, exit and reap. Outer elapsed values end before this terminal receipt publication."
        result["wall_scope"] = "Cooperative 20ms parent BOOTTIME/wall/monotonic/RSS monitoring; kernel CPU/AS/file limits and PDEATHSIG apply separately. Unknown termination is never marked reaped."
        receipt = write_new("OUTER_TERMINAL_RESULT_V1.json", result)
        print(json.dumps({"status": result["status"], "passed": result["passed"], "receipt": receipt,
                          "inner_pid": result["inner_pid"], "inner_reaped": result["inner_reaped"],
                          "automatic_retry": False}, allow_nan=False))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
