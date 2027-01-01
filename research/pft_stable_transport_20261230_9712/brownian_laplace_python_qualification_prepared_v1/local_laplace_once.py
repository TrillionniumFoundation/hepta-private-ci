"""One local bounded eight-call qualification. No automatic replay."""
import sys

_OUTER_STDERR = {"offered_bytes": 0, "returned_bytes": 0, "truncated": False, "write_failed": False}


class _BoundedStderr:
    encoding = "utf-8"
    errors = "backslashreplace"
    def write(self, text):
        raw = text.encode("utf-8", "backslashreplace")
        _OUTER_STDERR["offered_bytes"] += len(raw)
        piece = raw[:max(0, 2048-_OUTER_STDERR["returned_bytes"])]
        if len(piece) != len(raw):
            _OUTER_STDERR["truncated"] = True
        try:
            if piece:
                n = sys.__stderr__.buffer.write(piece)
                if type(n) is int and 0 <= n <= len(piece):
                    _OUTER_STDERR["returned_bytes"] += n
                    _OUTER_STDERR["truncated"] |= n != len(piece)
                else:
                    _OUTER_STDERR["write_failed"] = True
        except BaseException:
            _OUTER_STDERR["write_failed"] = True
        return len(text)
    def flush(self):
        try:
            sys.__stderr__.buffer.flush()
        except BaseException:
            _OUTER_STDERR["write_failed"] = True
    def isatty(self):
        return False
    def fileno(self):
        return sys.__stderr__.fileno()


sys.stderr = _BoundedStderr()
_OUTPUT_DIRECTORY = None
import hashlib
import json
import os
import resource
import select
import signal
import stat
import subprocess
import time
import types

CORE_PIN = (13517, "1c455927610a9c5c94ef55099e5a69d278014bbb16eb53233877793c6b663ddd")
CLEANUP_PIN = (5292, "68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2")
REQUEST_PIN = (3654, "9a9a800997f16ce7836fb1d56471e99a30825dc2be97faa20338632638be97c5")
NAMES = {"brownian_laplace_box.py", "run_laplace_qualification.py", "local_laplace_once.py",
         "wire_process_cleanup_v2.py", "REQUESTS_V1.json", "PROTOCOL_V1_ZH.md"}
CAPS = {"child.stdout": 45056, "child.stderr": 2048,
        "OUTER_INTENT.json": 1024, "OUTER_RECEIPT.json": 14336,
        "outer_stdout": 1024, "outer_stderr": 2048}
R = {"schema": "pft.brownian-laplace.local-once-receipt.v1", "status": "entered",
     "source_before": {}, "source_after": {}, "errors": [], "artifacts": {},
     "child_start_attempted": 0, "child_start_returned": 0,
     "child_terminal_received": False, "terminal_unknown": False,
     "wait4_attempted": 0, "wait4_returned": 0, "automatic_retry": False,
     "io": {"open_attempted": 0, "open_returned": 0, "read_attempted": 0, "read_returned": 0,
            "read_validated": 0, "file_bytes_returned": 0, "close_attempted": 0, "close_returned": 0,
            "write_attempted": 0, "write_returned": 0, "file_bytes_written": 0,
            "write_validated": 0, "fsync_attempted": 0, "fsync_returned": 0},
     "hashing": {"calls": 0, "bytes": 0}}


class Failure(Exception):
    pass


def need(ok, code):
    if not ok:
        raise Failure(code)


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                       allow_nan=False) + "\n").encode("ascii")


def identity(raw):
    R["hashing"]["calls"] += 1; R["hashing"]["bytes"] += len(raw)
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def error(stage, exc, **extra):
    R["errors"].append({"stage": stage, "type": type(exc).__name__,
                        "code": str(exc)[:160] if isinstance(exc, Failure) else "ORDINARY_EXCEPTION",
                        **extra})


def parse(raw):
    def pairs(items):
        value = {}
        for key, item in items:
            need(key not in value, "DUPLICATE_JSON_KEY")
            value[key] = item
        return value
    def bad(unused):
        raise Failure("NONFINITE_JSON")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)


def close_fd(fd):
    R["io"]["close_attempted"] += 1
    os.close(fd)
    R["io"]["close_returned"] += 1


def read_bound(path, cap, pin):
    c = R["io"]; c["open_attempted"] += 1
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    c["open_returned"] += 1
    try:
        first = os.fstat(fd)
        need(stat.S_ISREG(first.st_mode) and 0 <= first.st_size <= cap, "SOURCE_TYPE_SIZE")
        c["read_attempted"] += 1
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(cap + 1)
            c["read_returned"] += 1; c["file_bytes_returned"] += len(raw)
        last = os.fstat(fd)
        need(len(raw) == first.st_size and len(raw) <= cap and
             all(getattr(first, k) == getattr(last, k) for k in
                 ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")), "SOURCE_CHANGED_DURING_READ")
        observed = identity(raw)
        need(observed == {"bytes": pin[0], "sha256": pin[1]}, "SOURCE_IDENTITY")
    finally:
        close_fd(fd)
    c["read_validated"] += 1
    return raw, observed


def write_new(directory, name, raw):
    need(name in {"child.stdout", "child.stderr", "OUTER_INTENT.json", "OUTER_RECEIPT.json"}
         and len(raw) <= CAPS[name], "ARTIFACT_CAP")
    c = R["io"]; c["open_attempted"] += 1
    fd = os.open(os.path.join(directory, name),
                 os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    c["open_returned"] += 1
    try:
        need(stat.S_ISREG(os.fstat(fd).st_mode), "OUTPUT_NOT_REGULAR")
        offset = 0
        while offset < len(raw):
            c["write_attempted"] += 1
            n = os.write(fd, raw[offset:])
            c["write_returned"] += 1; c["file_bytes_written"] += n
            need(n > 0, "OUTPUT_NO_PROGRESS")
            offset += n
        c["fsync_attempted"] += 1; os.fsync(fd); c["fsync_returned"] += 1
        need(os.fstat(fd).st_size == len(raw), "OUTPUT_SIZE")
    finally:
        close_fd(fd)
    c["write_validated"] += 1
    return identity(raw)


def alarm_handler(unused_signum, unused_frame):
    raise Failure("OUTER_DEADLINE")


def child_limits(cpu):
    os.sched_setaffinity(0, {cpu})
    resource.setrlimit(resource.RLIMIT_CPU, (30, 35))
    resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))


def collect_pipe(fd, record, buffer, cap):
    record["read_attempted"] += 1
    try:
        raw = os.read(fd, 4096)
    except BlockingIOError:
        record["would_block"] += 1
        return
    record["read_returned"] += 1; record["bytes_returned"] += len(raw)
    if not raw:
        record["eof"] = True
        return
    keep = min(len(raw), cap - len(buffer))
    buffer.extend(raw[:keep])
    if keep != len(raw):
        record["truncated"] = True
        raise Failure("PIPE_BYTE_CAP")


def safe_clock(kind):
    try:
        return time.monotonic() if kind == "wall" else time.process_time()
    except BaseException as exc:
        error("clock_"+kind, exc)
        return None


def perform():
    global _OUTPUT_DIRECTORY
    started_wall = safe_clock("wall"); started_cpu = safe_clock("cpu")
    process = cleanup = None; pins = {}; root = out = None; freeze_pin = None
    child_start = child_terminal_time = None
    buffers = {"child.stdout": bytearray(), "child.stderr": bytearray()}
    pipes = {}; R["pipes"] = {}
    try:
        need(len(sys.argv) == 3 and len(sys.argv[2]) == 64
             and all(c in "0123456789abcdef" for c in sys.argv[2]), "ARGV")
        need(sys.platform == "linux" and (3, 11) <= sys.version_info[:2] <= (3, 14)
             and sys.flags.isolated == sys.flags.no_site == 1 and sys.dont_write_bytecode, "RUNTIME")
        signal.signal(signal.SIGALRM, alarm_handler); signal.alarm(60)
        resource.setrlimit(resource.RLIMIT_CPU, (40, 45))
        resource.setrlimit(resource.RLIMIT_AS, (805306368, 805306368))
        resource.setrlimit(resource.RLIMIT_FSIZE, (65536, 65536))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
        cpus = os.sched_getaffinity(0); need(bool(cpus), "EMPTY_AFFINITY")
        cpu = min(cpus); os.sched_setaffinity(0, {cpu})
        R["runtime"] = {"python": sys.version, "executable": sys.executable, "affinity": [cpu],
                        "outer_cpu_limits": [40, 45], "outer_address_space_bytes": 805306368,
                        "child_cpu_limits": [30, 35], "child_address_space_bytes": 536870912,
                        "child_fsize_bytes": 0, "child_wall_observation_seconds": 45,
                        "owned_cleanup_seconds": 5, "outer_alarm_seconds": 60,
                        "finally_alarm_seconds": 15, "artifact_caps": CAPS}
        root = os.path.dirname(os.path.abspath(__file__))
        freeze_path = os.path.join(root, "SOURCE_FREEZE_V1.json")
        freeze_pin = (os.stat(freeze_path, follow_symlinks=False).st_size, sys.argv[2])
        raw, R["freeze_before"] = read_bound(freeze_path, 16384, freeze_pin)
        freeze = parse(raw)
        need(freeze["schema"] == "pft.brownian-laplace.qualification-freeze.v1"
             and set(freeze["files"]) == NAMES, "SOURCE_ROSTER")
        for name, v in freeze["files"].items():
            need(set(v) == {"bytes", "sha256"} and type(v["bytes"]) is int and 0 <= v["bytes"] <= 65536
                 and type(v["sha256"]) is str and len(v["sha256"]) == 64
                 and all(c in "0123456789abcdef" for c in v["sha256"]), "SOURCE_PIN_FORMAT")
            pins[name] = (v["bytes"], v["sha256"])
        need(pins["brownian_laplace_box.py"] == CORE_PIN
             and pins["wire_process_cleanup_v2.py"] == CLEANUP_PIN
             and pins["REQUESTS_V1.json"] == REQUEST_PIN, "FROZEN_DEPENDENCIES")
        payload = {}
        for name in sorted(NAMES):
            payload[name], R["source_before"][name] = read_bound(os.path.join(root, name), 65536, pins[name])
        cleanup = types.ModuleType("_frozen_owned_cleanup")
        R["cleanup_import_attempted"] = 1
        exec(compile(payload["wire_process_cleanup_v2.py"], "wire_process_cleanup_v2.py", "exec"),
             cleanup.__dict__)
        R["cleanup_import_returned"] = 1
        out = os.path.abspath(sys.argv[1])
        need(out != root and os.path.dirname(out) == root, "OUTPUT_MUST_BE_NEW_DIRECT_CHILD")
        os.mkdir(out, 0o700); R["output_directory_created"] = True; _OUTPUT_DIRECTORY = out
        intent = encode({"schema": "pft.brownian-laplace.local-once-intent.v1",
                         "source_freeze": R["freeze_before"], "requests": R["source_before"]["REQUESTS_V1.json"],
                         "core_calls": 8, "oracle_terms_per_positive": 1024, "child_processes": 1,
                         "automatic_retry": False, "output_cap_bytes": 65536})
        R["artifacts"]["OUTER_INTENT.json"] = write_new(out, "OUTER_INTENT.json", intent)
        child_start = time.monotonic()
        R["child_start_attempted"] += 1
        process = subprocess.Popen(
            [sys.executable, "-I", "-B", "-S", os.path.join(root, "run_laplace_qualification.py"), sys.argv[2]],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            env={"LANG": "C", "LC_ALL": "C"}, cwd=root, start_new_session=True,
            preexec_fn=lambda: child_limits(cpu), bufsize=0, close_fds=True)
        R["child_start_returned"] += 1; R["child_handle_available"] = True
        for name, stream in (("child.stdout", process.stdout), ("child.stderr", process.stderr)):
            fd = stream.fileno(); pipes[fd] = (name, stream)
            R["pipes"][name] = {"read_attempted": 0, "read_returned": 0, "would_block": 0,
                                "bytes_returned": 0, "eof": False, "truncated": False, "nonblocking": False,
                                "close_attempted": 0, "close_returned": 0}
        for fd, (name, unused) in pipes.items():
            os.set_blocking(fd, False); R["pipes"][name]["nonblocking"] = True
        deadline = child_start + 45
        while True:
            need(time.monotonic() < deadline, "CHILD_WALL_DEADLINE")
            if not R["child_terminal_received"]:
                R["wait4_attempted"] += 1
                waited = os.wait4(process.pid, os.WNOHANG); R["wait4_returned"] += 1
                if cleanup.observe_terminal(process, R, waited, "normal_wait4"):
                    child_terminal_time = time.monotonic()
            active = [fd for fd, (name, unused) in pipes.items() if not R["pipes"][name]["eof"]]
            if R["child_terminal_received"] and not active:
                break
            ready, unused_w, unused_x = select.select(active, [], [], min(.05, max(0, deadline-time.monotonic())))
            for fd in ready:
                name, unused = pipes[fd]
                collect_pipe(fd, R["pipes"][name], buffers[name], CAPS[name])
        need(R["child_exit_code"] == 0, "CHILD_EXIT_NONZERO")
    except BaseException as exc:
        error("main", exc)
    finally:
        # A new bounded finally window allows the unchanged five-second cleanup.
        try:
            signal.alarm(15)
        except BaseException as exc:
            error("finally_alarm", exc)
        if cleanup is not None:
            try:
                cleanup.cleanup_child(process, R)
            except BaseException as exc:
                error("owned_cleanup", exc)
        if R["child_start_attempted"] and process is None:
            R.update(status="launch_unknown", terminal_unknown=True, child_handle_available=False)
        elif R["child_start_attempted"] and not R["child_terminal_received"]:
            R["terminal_unknown"] = True
        # Bounded, nonblocking final drain; never wait on a new or unowned process.
        for fd, (name, stream) in pipes.items():
            try:
                for unused in range(16):
                    rec = R["pipes"][name]
                    if rec["eof"] or rec["truncated"] or not rec["nonblocking"]:
                        break
                    prior = rec["bytes_returned"]
                    collect_pipe(fd, rec, buffers[name], CAPS[name])
                    if rec["bytes_returned"] == prior and not rec["eof"]:
                        break
            except BaseException as exc:
                error("final_pipe_drain", exc, channel=name)
            try:
                R["pipes"][name]["close_attempted"] += 1
                stream.close(); R["pipes"][name]["close_returned"] += 1
            except BaseException as exc:
                error("pipe_close", exc, channel=name)
        if process is not None:
            for stream in (process.stdout, process.stderr):
                if stream is not None and not stream.closed:
                    try:
                        stream.close()
                    except BaseException as exc:
                        error("unregistered_pipe_close", exc)
        for name in R["source_before"]:
            try:
                unused, R["source_after"][name] = read_bound(os.path.join(root, name), 65536, pins[name])
            except BaseException as exc:
                error("source_after", exc, name=name)
        if root is not None and freeze_pin is not None:
            try:
                unused, R["freeze_after"] = read_bound(os.path.join(root, "SOURCE_FREEZE_V1.json"), 16384, freeze_pin)
            except BaseException as exc:
                error("freeze_after", exc)
    raw_cleanup_errors = R.pop("cleanup_errors", [])
    R["cleanup_error_projection"] = {
        "total": len(raw_cleanup_errors),
        "identity": identity(encode(raw_cleanup_errors)),
        "first_eight": [{"stage": str(x.get("stage"))[:80], "type": str(x.get("error_type"))[:80]}
                        for x in raw_cleanup_errors[:8]],
        "raw_error_text_retained": False}
    known = bool(R["child_terminal_received"])
    usage = R.get("observed_wait4_usage")
    R["complete_child_cost_available"] = known or not R["child_start_attempted"]
    R["whole_child_cpu_seconds"] = (usage["cpu_user_seconds"] + usage["cpu_system_seconds"] if known else
                                   None if R["child_start_attempted"] else 0)
    R["whole_child_peak_rss_kib"] = usage["peak_rss_kib"] if known else None
    finished_wall = safe_clock("wall")
    R["child_elapsed_to_collection_seconds"] = (
        finished_wall-child_start if finished_wall is not None and child_start is not None else None)
    R["terminal_observation_elapsed_seconds"] = (
        child_terminal_time-child_start if child_terminal_time is not None and child_start is not None else None)
    R["pipes_complete"] = (len(R["pipes"]) == 2 and
                          all(v["eof"] and not v["truncated"] for v in R["pipes"].values()))
    try:
        if R.get("output_directory_created"):
            for name, buf in buffers.items():
                R["artifacts"][name] = write_new(out, name, bytes(buf))
    except BaseException as exc:
        error("preserve_child_streams", exc)
    try:
        if R["pipes_complete"] and buffers["child.stdout"]:
            result = parse(bytes(buffers["child.stdout"]))
            c = result["counts"]
            R["child_projection"] = {"schema": result["schema"], "status": result["status"], "counts": c,
                                     "case_ids": [v["id"] for v in result["cases"]],
                                     "case_statuses": [v["status"] for v in result["cases"]],
                                     "source_unchanged": result["source_before"] == result["source_after"]}
            need(result["schema"] == "pft.brownian-laplace.qualification-result.v1"
                 and result["status"] == "completed_passed" and not result["errors"]
                 and c["core_attempted"] == c["cases_validated"] == 8 and c["core_returned"] == 4
                 and c["expected_rejections"] == 4 and c["oracle_attempted"] == c["oracle_returned"] == 2
                 and c["assertions_attempted"] == c["assertions_validated"]
                 and len(result["cases"]) == 8 and all(v["status"] == "passed" for v in result["cases"])
                 and result["source_before"] == result["source_after"], "QUALIFICATION_RESULT_GATE")
        else:
            raise Failure("INCOMPLETE_CHILD_STDOUT")
    except BaseException as exc:
        error("result_gate", exc)
    need_source = (len(R["source_before"]) == len(NAMES) and
                   R["source_before"] == R["source_after"] and
                   R.get("freeze_before") == R.get("freeze_after"))
    R["source_unchanged"] = need_source
    passed = (not R["errors"] and not raw_cleanup_errors and known and R.get("child_exit_code") == 0
              and R["pipes_complete"] and need_source and R["child_start_attempted"] == R["child_start_returned"] == 1
              and len(R["artifacts"]) == 3)
    if passed:
        R["status"] = "completed_passed"
    elif R["status"] != "launch_unknown":
        R["status"] = "terminal_unknown" if R["terminal_unknown"] else "failed"
    R["scope"] = {"qualification_only": True, "new_core_calls_planned": 8,
                  "old_suites": 0, "model_calls": 0, "actual_arrays": 0,
                  "network_calls_in_reviewed_code": 0, "automatic_retry": False,
                  "child_cost_scope": "one owned whole-process wait4; no descendants in frozen child",
                  "wall_scope": "launch attempt to bounded collection, not kernel CPU time",
                  "service_and_invoker_costs": None}
    R["outer_stderr_before_final_serialization"] = dict(_OUTER_STDERR)
    if any(_OUTER_STDERR.values()):
        error("outer_stderr", Failure("OUTER_STDERR_NOT_EMPTY"))
    parent_end_cpu = safe_clock("cpu"); parent_end_wall = safe_clock("wall")
    R["outer_cost_before_final_serialization"] = {
        "cpu_seconds": parent_end_cpu-started_cpu if parent_end_cpu is not None and started_cpu is not None else None,
        "wall_seconds": parent_end_wall-started_wall if parent_end_wall is not None and started_wall is not None else None,
        "excludes": "module import, final receipt serialization/write/fsync, stdout write/flush and exit",
        "cleanup_belongs_to": "outer CPU; child CPU only in wait4"}
    if R["errors"] and R["status"] == "completed_passed":
        R["status"] = "failed"; passed = False
    receipt = encode(R)
    if len(receipt) > CAPS["OUTER_RECEIPT.json"]:
        passed = False; R["status"] = "failed"
        receipt = encode({"schema": R["schema"], "status": "failed", "reason": "RECEIPT_CAP",
                          "omitted_receipt_identity": identity(receipt),
                          "child_start_attempted": R["child_start_attempted"],
                          "child_terminal_received": known, "terminal_unknown": R["terminal_unknown"],
                          "whole_child_cpu_seconds": R["whole_child_cpu_seconds"],
                          "whole_child_peak_rss_kib": R["whole_child_peak_rss_kib"],
                          "complete_diagnostics_retained": False, "artifacts": R["artifacts"]})
    receipt_pin = None
    try:
        need(len(receipt) <= CAPS["OUTER_RECEIPT.json"], "FALLBACK_RECEIPT_CAP")
        if R.get("output_directory_created"):
            receipt_pin = write_new(out, "OUTER_RECEIPT.json", receipt)
    except BaseException:
        passed = False
    pointer = encode({"schema": "pft.brownian-laplace.local-once-pointer.v1", "status": R["status"] if passed else
                      ("launch_unknown" if R["status"] == "launch_unknown" else "failed"),
                      "receipt": receipt_pin, "external_exit_zero_required": True})
    try:
        need(len(pointer) <= CAPS["outer_stdout"], "OUTER_STDOUT_CAP")
        sys.stdout.buffer.write(pointer); sys.stdout.buffer.flush()
    except BaseException:
        return 1
    finally:
        signal.alarm(0)
    return 0 if passed and receipt_pin is not None else 1


def main():
    try:
        return perform()
    except BaseException as exc:
        known = bool(R.get("child_terminal_received"))
        attempted = bool(R.get("child_start_attempted"))
        usage = R.get("observed_wait4_usage") if known else None
        unknown_status = ("launch_unknown" if attempted and not known and not R.get("child_handle_available")
                          else "terminal_unknown" if attempted and not known else "failed")
        fallback = {"schema": R["schema"], "status": unknown_status,
                    "reason": str(exc)[:160] if isinstance(exc, Failure) else "ORDINARY_EXCEPTION",
                    "error_type": type(exc).__name__,
                    "child_start_attempted": int(attempted), "child_terminal_received": known,
                    "terminal_unknown": attempted and not known,
                    "complete_child_cost_available": known or not attempted,
                    "whole_child_cpu_seconds": usage["cpu_user_seconds"]+usage["cpu_system_seconds"]
                    if usage else None if attempted else 0,
                    "whole_child_peak_rss_kib": usage["peak_rss_kib"] if usage else None,
                    "complete_diagnostics_retained": False,
                    "io_before_fallback": dict(R["io"]), "automatic_retry": False}
        pin = None
        try:
            raw = encode(fallback)
            if _OUTPUT_DIRECTORY is not None and len(raw) <= CAPS["OUTER_RECEIPT.json"]:
                pin = write_new(_OUTPUT_DIRECTORY, "OUTER_RECEIPT.json", raw)
        except BaseException:
            pass
        try:
            pointer = encode({"schema": "pft.brownian-laplace.local-once-pointer.v1", "status": unknown_status,
                              "receipt": pin, "terminal_unknown": attempted and not known,
                              "external_exit_zero_required": True})
            if len(pointer) <= CAPS["outer_stdout"]:
                sys.stdout.buffer.write(pointer); sys.stdout.buffer.flush()
        except BaseException:
            pass
        return 1
    finally:
        try:
            signal.alarm(0)
        except BaseException:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
