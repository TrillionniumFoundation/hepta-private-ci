"""Bounded standalone Linux runtime; source-only until root-controlled local admission.

No network, subprocess, H or cloud API. This process only consumes already-admitted saved arithmetic.
External local exec/poll exit and full logs remain an independent root admission gate.
"""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
from ce_local_origin import KEY, capture_self, verify_capture, same

FILE_CAP = 32 << 20
TOTAL_CAP = 128 << 20
MANIFEST_SCHEMA = "ndu.q4.candidate-source.v1r1"


def need(ok, text):
    if ok is not True:
        raise ValueError(text)


def encoded(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def parsed(raw):
    def pairs(items):
        obj = {}
        for key, value in items:
            need(type(key) is str and key not in obj, "Unique JSON keys")
            obj[key] = value
        return obj
    def reject(_):
        raise ValueError("Metadata floats/nonfinite constants forbidden")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                      parse_float=reject, parse_constant=reject)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def token(s):
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_nlink]


def read_file(path, cap=FILE_CAP):
    fd = os.open(str(path), os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and 0 <= before.st_size <= cap,
             "Single-link bounded regular original")
        chunks, total = [], 0
        while True:
            block = os.read(fd, 65536)
            if not block:
                break
            total += len(block)
            need(total <= cap, "Complete original exceeds cap")
            chunks.append(block)
        raw = b"".join(chunks)
        need(token(before) == token(os.fstat(fd)) and len(raw) == before.st_size, "Stable full original and EOF")
        return raw, token(before)
    finally:
        os.close(fd)


class Clock:
    def __init__(self):
        self.started = time.monotonic()
        self.close_state = None
        self.started_observation_ns = time.monotonic_ns()
        self.started_cpu_ns = time.process_time_ns()
        self.work_phase = "initialization"
        self.first_work_alarm = None
        signal.signal(signal.SIGALRM, self.work_alarm)
        signal.signal(signal.SIGXCPU, self.work_alarm)
        signal.signal(signal.SIGXFSZ, self.work_alarm)
        signal.setitimer(signal.ITIMER_REAL, 120.0)
        resource.setrlimit(resource.RLIMIT_CPU, (90, 120))
        resource.setrlimit(resource.RLIMIT_AS, (768 << 20, 768 << 20))
        resource.setrlimit(resource.RLIMIT_FSIZE, (40 << 20, 40 << 20))
        resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
        affinity = os.sched_getaffinity(0)
        need(bool(affinity), "One available CPU")
        os.sched_setaffinity(0, {min(affinity)})
        if os.getpriority(os.PRIO_PROCESS, 0) < 15:
            os.setpriority(os.PRIO_PROCESS, 0, 15)

    def hard_close(self, _signum, _frame):
        os._exit(124)

    def begin_close(self):
        candidate = min(self.started + 180.0, time.monotonic() + 60.0)
        if self.close_state is None:
            self.close_state = (candidate,)
        else:
            self.close_state = (min(candidate, self.close_state[0]),)
        for number in (signal.SIGALRM, signal.SIGXCPU, signal.SIGXFSZ):
            signal.signal(number, self.hard_close)
        remaining = self.close_state[0] - time.monotonic()
        if remaining <= 0:
            os._exit(124)
        signal.setitimer(signal.ITIMER_REAL, remaining)

    def work_alarm(self, _signum, _frame):
        phase = self.work_phase
        self.begin_close()
        if self.first_work_alarm is None:
            self.first_work_alarm = (int(_signum), time.monotonic_ns(), phase)
        raise TimeoutError("Absolute work deadline; hard close already armed")

    def diagnostic(self):
        """Best-effort observations after hard close is armed; no new workload."""
        try:
            now = time.monotonic_ns()
            cpu = time.process_time_ns()
            result = {"available": True, "observed_monotonic_ns": now,
                      "started_observation_ns": self.started_observation_ns,
                      "elapsed_ns": now - self.started_observation_ns,
                      "process_cpu_ns": cpu, "runtime_cpu_ns": cpu - self.started_cpu_ns,
                      "work_phase": self.work_phase, "first_work_alarm": self.first_work_alarm,
                      "signal_scope": "Recorded callback only; no inference from the exception text"}
        except Exception as exc:
            return {"available": False, "error_type": type(exc).__name__}
        try:
            usage = resource.getrusage(resource.RUSAGE_SELF)
            result["rusage"] = {"available": True, "user_seconds_f64_hex": float(usage.ru_utime).hex(),
                                "system_seconds_f64_hex": float(usage.ru_stime).hex(),
                                "maxrss_linux_kib": int(usage.ru_maxrss)}
        except Exception as exc:
            result["rusage"] = {"available": False, "error_type": type(exc).__name__}
        return result

    def work(self):
        if self.close_state is not None or time.monotonic() >= self.started + 120.0:
            self.begin_close()
            raise TimeoutError("No new math after the work deadline")


class Runtime:
    def __init__(self, mode, out, manifest_sha, review_path, review_sha, inputs, clock=None):
        need(type(clock) is Clock, "Dispatch retains the one original lifetime clock")
        self.clock, self.mode = clock, mode
        self.write_admitted = False
        self.source = Path(__file__).resolve().parent
        self.out = Path(out)
        need(mode == "candidate_record" and self.out.is_absolute() and
             str(self.out) == str(self.out.resolve()) and
             self.source != self.out and self.source not in self.out.parents and
             self.out not in self.source.parents, "Canonical fresh candidate namespace")
        self.source_sha = manifest_sha
        input_path = Path(inputs)
        need(input_path.is_absolute() and str(input_path) == str(input_path.resolve()) and
             input_path != self.out and self.out not in input_path.parents and
             input_path != self.source and self.source not in input_path.parents,
             "Canonical external parent-path binding")
        binding_raw, binding_token = read_file(input_path, 65536)
        self.binding = parsed(binding_raw)
        self.binding_pin = pin(binding_raw)
        self.binding_path, self.binding_token = str(input_path), binding_token
        from ce_origin import ADMISSIONS, INPUT_SHA, validate_parent_paths
        validate_parent_paths(self.binding, self.source, self.out)
        review_path = Path(review_path)
        need(review_path.is_absolute() and str(review_path) == str(review_path.resolve()) and
             review_path != self.out and self.out not in review_path.parents and
             review_path != self.source and self.source not in review_path.parents,
             "Canonical external root review")
        review_raw, _ = read_file(review_path, 65536)
        need(pin(review_raw)["sha256"] == review_sha, "Root review exact bytes")
        review = parsed(review_raw)
        need(type(review) is dict and set(review) == {
            "schema", "mode", "approved", "source_manifest_sha256", "fixed_input_sha256",
            "input_binding_pin", "parent_admissions"
        } and review["schema"] == "ndu.q4.candidate-root-review.v1" and
            review["mode"] == mode and review["approved"] is True and
            review["source_manifest_sha256"] == manifest_sha and
            review["fixed_input_sha256"] == INPUT_SHA and
            same(review["input_binding_pin"], self.binding_pin) and
            same(review["parent_admissions"], ADMISSIONS),
            "Explicit root source/paths/exact-parent admission; no author approval")
        self.review = review
        self.before, originals = self.source_snapshot()
        self.local_before = capture_self()
        verify_capture(self.local_before)
        # All schema, path, review, binding-pin and exact source checks precede writes.
        # A pre-admission exception only uses the existing clock and external stderr.
        self.written, self.total = {}, 0
        self.reserved = (0, frozenset())
        os.mkdir(self.out, 0o700)
        self.write_admitted = True
        self.emit("LOCAL_BEFORE.original.json", encoded(self.local_before))
        self.emit("INPUT_BINDING.original.json", binding_raw)
        self.request = {
            "schema": "ndu.q4.candidate-local-request.v1", "mode": mode,
            "operation_key": KEY, "output": str(self.out), "source": str(self.source),
            "source_manifest_sha256": manifest_sha, "input_binding": str(input_path),
            "input_binding_pin": self.binding_pin, "root_review": str(review_path),
            "root_review_sha256": review_sha, "local_identity": self.local_before["identity"],
            "local_before": self.written["LOCAL_BEFORE.original.json"],
            "argv": self.local_before["argv"], "cwd": self.local_before["cwd"],
            "interpreter": self.local_before["interpreter"], "new_parent_forward": False
        }
        self.emit("REQUEST.json", encoded(self.request))
        self.emit("ROOT_REVIEW.original.json", review_raw)
        self.emit("SOURCE_BEFORE.json", encoded(self.before))
        os.mkdir(self.out / "source_originals", 0o700)
        for name, raw in originals.items():
            self.emit("source_originals/" + name, raw)

    read_file = staticmethod(read_file)
    pin = staticmethod(pin)
    parsed = staticmethod(parsed)
    FILE_CAP = FILE_CAP



    def emit(self, name, raw):
        need(self.write_admitted is True and type(name) is str and name not in self.reserved[1] and
             all(x not in ("", ".", "..") for x in name.split("/")) and
             len(name.split("/")) <= 2 and type(raw) is bytes and len(raw) <= FILE_CAP,
             "Create-only complete named artifact")
        reserved_bytes, reserved_names = self.reserved
        need(reserved_bytes + len(raw) <= TOTAL_CAP and len(reserved_names) < 256,
             "Nonrefundable complete output reservation cap")
        self.reserved = (reserved_bytes + len(raw), reserved_names | {name})
        path = self.out / name
        fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            position = 0
            while position < len(raw):
                position += os.write(fd, raw[position:position + 65536])
            os.fsync(fd)
        finally:
            os.close(fd)
        check, _ = read_file(path)
        need(check == raw, "Complete durable artifact readback")
        self.written[name] = pin(raw)
        self.total += len(raw)
        return self.written[name]

    def source_snapshot(self):
        manifest_raw, manifest_token = read_file(self.source / "SOURCE_MANIFEST.json", 65536)
        need(pin(manifest_raw)["sha256"] == self.source_sha, "Exact externally pinned source manifest")
        manifest = parsed(manifest_raw)
        need(type(manifest) is dict and set(manifest) == {"schema", "files", "actual", "author_approved"} and
             manifest["schema"] == MANIFEST_SCHEMA and manifest["actual"] is None and
             manifest["author_approved"] is False and type(manifest["files"]) is dict,
             "Source-only immutable manifest")
        names = set(manifest["files"]) | {"SOURCE_MANIFEST.json"}
        need(set(os.listdir(self.source)) == names and 1 <= len(names) <= 64, "Exact source namespace")
        records = {"SOURCE_MANIFEST.json": {"pin": pin(manifest_raw), "token": manifest_token}}
        originals = {"SOURCE_MANIFEST.json": manifest_raw}
        for name in sorted(manifest["files"]):
            need(type(name) is str and "/" not in name and name not in ("", ".", ".."), "Flat source names")
            raw, state = read_file(self.source / name)
            need(same(pin(raw), manifest["files"][name]), "Every original source byte and exact pin types")
            records[name] = {"pin": pin(raw), "token": state}
            originals[name] = raw
        return records, originals

    def finish(self, summary):
        self.clock.begin_close()
        self.clock.work_phase = "close"
        after, _ = self.source_snapshot()
        need(same(after, self.before), "All source bytes and identity unchanged")
        self.emit("SOURCE_AFTER.json", encoded(after))
        local_after = capture_self()
        need(verify_capture(local_after) == self.local_before["identity"], "Same local process before/after")
        self.emit("LOCAL_AFTER.original.json", encoded(local_after))
        self.emit("RESULT.json", encoded(summary))
        process = {"schema": "ndu.q4.candidate-local-process.v1", "mode": self.mode,
                   "status": "COMPLETE", "source_manifest_sha256": self.source_sha,
                   "elapsed_ns": int((time.monotonic() - self.clock.started) * 1000000000),
                   "preservation_errors": [], "new_parent_actual_inherited": False,
                   "local_identity": self.local_before["identity"],
                   "local_before": self.written["LOCAL_BEFORE.original.json"],
                   "local_after": self.written["LOCAL_AFTER.original.json"]}
        self.emit("PROCESS.json", encoded(process))
        need(self.reserved == (self.total, frozenset(self.written)),
             "Successful close has no unreported partial artifact reservation")
        manifest = {"schema": "ndu.q4.candidate-local-outputs.v1",
                    "files": dict(self.written), "total_bytes": self.total}
        manifest_pin = self.emit("OUTPUT_MANIFEST.json", encoded(manifest))
        receipt = {"schema": "ndu.q4.candidate-local-receipt.v1", "mode": self.mode,
                   "passed": True, "source_manifest_sha256": self.source_sha,
                   "output_manifest": manifest_pin, "process": self.written["PROCESS.json"],
                   "result": self.written["RESULT.json"], "external_exit_and_full_logs_required": True}
        self.emit("RECEIPT.json", encoded(receipt))
        print(json.dumps(receipt, sort_keys=True, separators=(",", ":")), flush=True)
        return 0

    def fail(self, exc):
        self.clock.begin_close()
        need(self.write_admitted is True, "Failure files only in this admitted owned output")
        failures = []
        try:
            self.emit("ERROR.original.txt", (type(exc).__name__ + ": " + str(exc) + "\n").encode("utf-8"))
        except Exception as error:
            failures.append(type(error).__name__ + ": " + str(error))
        try:
            observation = self.clock.diagnostic()
            failure = {"mode": self.mode, "status": "FAILED", "source_manifest_sha256": self.source_sha,
                       "actual_admission": None, "diagnostic": observation,
                       "accounting_before_this_record": {
                           "reserved_bytes": self.reserved[0], "reserved_names": sorted(self.reserved[1]),
                           "completed_bytes": self.total, "completed_names": list(self.written),
                           "last_completed_artifact": next(reversed(self.written), None)}}
            self.emit("FAILURE_PROCESS.json", encoded(failure))
        except Exception as error:
            failures.append(type(error).__name__ + ": " + str(error))
        print(json.dumps({"passed": False, "error": type(exc).__name__, "preservation_errors": failures}),
              file=sys.stderr, flush=True)
        return 1


def dispatch(mode, args, body):
    runtime = None
    clock = Clock.__new__(Clock)
    try:
        Clock.__init__(clock)
        runtime = Runtime.__new__(Runtime)
        Runtime.__init__(runtime, mode, args.out, args.source_sha, args.review, args.review_sha,
                         args.inputs, clock=clock)
        result = body(runtime)
        return runtime.finish(result)
    except Exception as exc:
        if (runtime is not None and getattr(runtime, "write_admitted", False) is True and
            all(hasattr(runtime, key) for key in
            ("clock", "out", "written", "total", "reserved", "source_sha"))):
            return runtime.fail(exc)
        if not hasattr(clock, "started") or not hasattr(clock, "close_state"):
            os._exit(124)
        clock.begin_close()
        print(type(exc).__name__ + ": " + str(exc), file=sys.stderr, flush=True)
        return 1


