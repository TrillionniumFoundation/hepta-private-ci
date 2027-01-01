"""Direct005: one already-started Python process; no fork/exec/Popen.

Guarded scientific entry is invoked only by the immutable external owner.
"""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback
import types

NUMERIC_MODULES = ("bounded_stats", "case_inputs", "horizon_bounds",
                   "occupancy_bounds_adapter", "primary_controls", "run_study")
REFERENCE_NAMES = ("bernoulli-N128-p1/2", "bernoulli-N128-p1/3",
                   "bernoulli-N512-p1/2", "bernoulli-N512-p1/3",
                   "zero-radius-negative-N128-p1/2")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load_exact(source, relative, name, pins):
    if name in sys.modules:
        raise RuntimeError("preexisting scientific module name: " + name)
    path = source / relative
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 4 * 1024 * 1024:
        raise RuntimeError("missing/nonregular bounded module")
    data = path.read_bytes()
    if {"bytes": len(data), "sha256": sha(data)} != pins[relative]:
        raise RuntimeError("module bytes differ from frozen plan")
    module = types.ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    try:
        exec(compile(data, str(path), "exec"), module.__dict__)
    except BaseException:
        del sys.modules[name]
        raise
    return module


def usage():
    current = resource.getrusage(resource.RUSAGE_SELF)
    return {"user_seconds": current.ru_utime, "system_seconds": current.ru_stime,
            "peak_rss_KiB": current.ru_maxrss, "process_cpu_ns": time.process_time_ns()}


class PhaseGate:
    """Validate recorded order, not all Python execution at OS level."""
    def __init__(self, names):
        self.names = names
        self.case_index = 0
        self.phase = "idle"
        self.primary_complete = False
        self.reference_index = 0
        self.reference_phase = "idle"
        self.closed_form_complete = False
        self.final_seen = False
        self.failed = False
        self.final_entry = None
        self.event_count = 0

    def accept_recorded(self, event, entry):
        self.event_count += 1
        kind = event["kind"]
        if self.failed or self.final_seen:
            raise RuntimeError("event after failure/final result")
        if kind in ("CASE_UNEXPECTED", "CASE_CONTROL_FAILED", "REFERENCE_UNEXPECTED"):
            self.failed = True
            return
        if kind.startswith("CASE_"):
            if self.primary_complete or self.case_index >= len(self.names):
                raise RuntimeError("case event after complete primary roster")
            if event.get("name") != self.names[self.case_index]:
                raise RuntimeError("primary case identity/order mismatch")
            if kind == "CASE_INPUT" and self.phase == "idle":
                self.phase = "input"
            elif kind == "CASE_PRIMARY" and self.phase == "input":
                self.phase = "primary_saved"
            elif kind == "CASE_COMPLETE" and self.phase == "primary_saved":
                if event.get("assertions_cumulative") != self.case_index + 1:
                    raise RuntimeError("primary control assertion roster mismatch")
                self.case_index += 1
                self.phase = "idle"
            else:
                raise RuntimeError("invalid primary phase")
            return
        if kind == "ALL_PRIMARY_COMPLETE":
            summary = event.get("summary", {})
            if (self.primary_complete or self.phase != "idle" or self.case_index != len(self.names)
                    or summary.get("status") != "PRIMARY_CONTROLS_COMPLETE"
                    or summary.get("assertions_attempted") != len(self.names)
                    or [x.get("name") for x in summary.get("cases", [])] != self.names
                    or any(x.get("status") != "PASS" for x in summary.get("cases", []))):
                raise RuntimeError("incomplete primary seal")
            self.primary_complete = True
            return
        if not self.primary_complete:
            raise RuntimeError("reference/final event before durable primary seal")
        if kind in ("REFERENCE_INPUT", "REFERENCE_PRIMARY", "REFERENCE_CHECK"):
            if self.reference_index >= len(REFERENCE_NAMES):
                raise RuntimeError("extra reference event")
            record = event.get("record", event)
            if record.get("name") != REFERENCE_NAMES[self.reference_index]:
                raise RuntimeError("reference identity/order mismatch")
            if kind == "REFERENCE_INPUT" and self.reference_phase == "idle":
                self.reference_phase = "input"
            elif kind == "REFERENCE_PRIMARY" and self.reference_phase == "input":
                self.reference_phase = "primary_saved"
            elif kind == "REFERENCE_CHECK" and self.reference_phase == "primary_saved":
                if record.get("pass") is not True:
                    self.failed = True
                    raise RuntimeError("independent reference control failed")
                self.reference_index += 1
                self.reference_phase = "idle"
            else:
                raise RuntimeError("invalid reference phase")
            return
        if kind == "CLOSED_FORM_REFERENCE":
            rows = event.get("records", [])
            if (self.reference_index != 5 or self.reference_phase != "idle"
                    or self.closed_form_complete or len(rows) != 4
                    or any(x.get("pass") is not True for x in rows)):
                raise RuntimeError("incomplete closed-form reference roster")
            self.closed_form_complete = True
            return
        if kind == "FINAL_RESULT":
            result = event.get("result", {})
            if (not self.closed_form_complete or result.get("status") != "FINITE_STUDY_COMPLETE"
                    or len(result.get("bernoulli_coverage", [])) != 4
                    or any(x.get("pass") is not True for x in result.get("bernoulli_coverage", []))
                    or result.get("zero_radius_failure") != "1"
                    or len(result.get("closed_form_rate_checks", [])) != 4
                    or any(x.get("pass") is not True for x in result.get("closed_form_rate_checks", []))
                    or result.get("production_adoption") is not False
                    or any(result.get(k) != 0 for k in ("real_users", "model_runs", "native_runs"))):
                raise RuntimeError("incomplete/unqualified final study result")
            self.final_seen = True
            self.final_entry = dict(entry)
            return
        raise RuntimeError("unexpected recorded event kind: " + str(kind))

    def snapshot(self):
        return {"cases_complete": self.case_index, "primary_phase": self.phase,
                "primary_seal": self.primary_complete, "references_complete": self.reference_index,
                "reference_phase": self.reference_phase, "closed_form_complete": self.closed_form_complete,
                "final_seen": self.final_seen, "failed": self.failed, "events": self.event_count,
                "final_entry": self.final_entry}



_ENTRY_CONSUMED = False
MIB = 1024 * 1024
WALL_SECONDS = 30

class DirectBudgetSignal(BaseException):
    def __init__(self, signum):
        super().__init__("direct process signal " + str(signum))
        self.signum = int(signum)


def budget_signal(signum, frame):
    raise DirectBudgetSignal(signum)


def encode_json(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode("ascii")


class DirectWriter:
    def __init__(self, root):
        self.root = root
        self.used = 0

    def json(self, name, value):
        if "/" in name or "\\" in name or name in ("", ".", ".."):
            raise RuntimeError("invalid direct receipt name")
        data = encode_json(value)
        if len(data) > 256 * 1024 or self.used + len(data) > MIB:
            raise RuntimeError("direct receipt partition exhausted")
        self.used += len(data)
        with (self.root / name).open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        fd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        if (self.root / name).read_bytes() != data:
            raise RuntimeError("direct receipt readback mismatch")


class DirectGuard:
    """No process creation. Limits start here, after finite stdlib startup."""
    def __init__(self):
        self.install_started_ns = time.monotonic_ns()
        if (sys.platform != "linux" or not sys.flags.isolated or not sys.flags.no_site
                or not sys.flags.dont_write_bytecode or sys.flags.optimize):
            raise RuntimeError("Linux -I -B -S without optimization required")
        self.libc = ctypes.CDLL(None, use_errno=True)
        self.prctl = self.libc.prctl
        self.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong,
                              ctypes.c_ulong, ctypes.c_ulong]
        self.prctl.restype = ctypes.c_int
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        if self.prctl(4, 0, 0, 0, 0) != 0:
            number = ctypes.get_errno()
            raise OSError(number, os.strerror(number))
        if self.prctl(3, 0, 0, 0, 0) != 0:
            raise RuntimeError("PR_GET_DUMPABLE did not confirm zero")
        resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
        resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
        resource.setrlimit(resource.RLIMIT_FSIZE, (16777216, 16777216))
        if signal.getitimer(signal.ITIMER_REAL) != (0.0, 0.0):
            raise RuntimeError("unexpected preexisting wall timer")
        blocked = signal.pthread_sigmask(signal.SIG_BLOCK, [])
        if any(x in blocked for x in (signal.SIGALRM, signal.SIGTERM, signal.SIGINT, signal.SIGXCPU)):
            raise RuntimeError("required budget signals are blocked")
        signal.signal(signal.SIGALRM, signal.SIG_DFL)
        signal.signal(signal.SIGXCPU, budget_signal)
        signal.signal(signal.SIGTERM, budget_signal)
        signal.signal(signal.SIGINT, budget_signal)
        self.wall_armed_ns = time.monotonic_ns()
        self.deadline_ns = self.wall_armed_ns + WALL_SECONDS * 1_000_000_000
        signal.setitimer(signal.ITIMER_REAL, WALL_SECONDS)
        threads = list(Path("/proc/self/task").iterdir())
        if len(threads) != 1:
            raise RuntimeError("fresh observed single-threaded scientific process required")
        self.entry = self.snapshot()
        self.require_protection(self.entry)

    def snapshot(self):
        dumpable = self.prctl(3, 0, 0, 0, 0)
        if dumpable < 0:
            number = ctypes.get_errno()
            raise OSError(number, os.strerror(number))
        return {
            "pid": os.getpid(), "dumpable": dumpable,
            "core": list(resource.getrlimit(resource.RLIMIT_CORE)),
            "cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
            "address_space": list(resource.getrlimit(resource.RLIMIT_AS)),
            "single_file": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            "observed_threads": len(list(Path("/proc/self/task").iterdir())),
            "install_started_monotonic_ns": self.install_started_ns,
            "wall_armed_monotonic_ns": self.wall_armed_ns,
            "deadline_monotonic_ns": self.deadline_ns,
            "wall_remaining_seconds": signal.getitimer(signal.ITIMER_REAL)[0],
            "wall_handler_is_default": signal.getsignal(signal.SIGALRM) == signal.SIG_DFL,
        }

    def require_protection(self, value):
        expected = {"dumpable": 0, "core": [0, 0], "cpu": [20, 25],
                    "address_space": [536870912, 536870912],
                    "single_file": [16777216, 16777216], "observed_threads": 1,
                    "wall_handler_is_default": True}
        if any(value.get(k) != v for k, v in expected.items()):
            raise RuntimeError("direct resource/protection readback mismatch")
        if value["wall_remaining_seconds"] <= 0 or time.monotonic_ns() >= self.deadline_ns:
            raise RuntimeError("direct deadline expired")


def read_plan(source, expected_sha):
    path = source / "EXECUTION_PLAN.json"
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 65536:
        raise RuntimeError("bounded regular direct plan required")
    data = path.read_bytes()
    if sha(data) != expected_sha:
        raise RuntimeError("externally frozen direct plan differs")
    plan = json.loads(data)
    if (plan.get("schema") != "trajectory-confidence-direct-execution-v1"
            or plan.get("maximum_scientific_entry_calls") != 1
            or plan.get("automatic_retry") is not False
            or plan.get("process_creation_calls") != 0):
        raise RuntimeError("direct single-entry contract differs")
    if plan.get("limits") != {
        "cpu_soft_seconds": 20, "cpu_hard_seconds": 25, "core_file_bytes": 0,
        "address_space_bytes": 536870912, "single_file_bytes": 16777216,
        "aggregate_output_bytes": 33554432, "wall_seconds": 30,
        "science_partition_bytes": 31457280, "event_partition_bytes": 30408704,
        "direct_receipt_bytes": 1048576,
    }:
        raise RuntimeError("direct limits profile differs")
    required = {"DIRECT.py", "owned_io.py", "OUTER_PROTOCOL.json",
                "dependencies/core/rational_work.py", "dependencies/core/occupancy_solver.py",
                "dependencies/reference/bernoulli_reference.py",
                *("frozen_candidate002/" + name for name in (
                    "AUTHORING_RECEIPT.json", "CASE_PLAN.json", "DESIGN_ZH.md",
                    "ENDPOINT_AND_AUTHORIZATION_ZH.md", "INDEPENDENT_REFERENCE_STATIC_REVIEW_ZH.md",
                    "MANIFEST.json", "PROTOCOL.json", "source/bounded_stats.py",
                    "source/case_inputs.py", "source/horizon_bounds.py",
                    "source/occupancy_bounds_adapter.py", "source/primary_controls.py",
                    "source/run_study.py"))}
    if set(plan["source_files"]) != required:
        raise RuntimeError("complete19 direct source/control identities required")
    return plan, data


def validate_complete_study(io, output, store, gate, names):
    phase = gate.snapshot()
    if (phase["cases_complete"] != 23 or not phase["primary_seal"]
            or phase["references_complete"] != 5 or not phase["closed_form_complete"]
            or not phase["final_seen"] or phase["failed"]):
        raise RuntimeError("complete primary/reference phase roster required")
    final_entry = phase["final_entry"]
    final_bytes = io.read_regular(output / "science", final_entry["path"], 16777216)
    if sha(final_bytes) != final_entry["sha256"]:
        raise RuntimeError("saved final original differs from recorded bytes")
    final = json.loads(final_bytes)
    value = final.get("result", {})
    primary = value.get("primary", {})
    if (final.get("kind") != "FINAL_RESULT" or value.get("status") != "FINITE_STUDY_COMPLETE"
            or primary.get("assertions_attempted") != 23
            or [x.get("name") for x in primary.get("cases", [])] != names
            or any(x.get("status") != "PASS" for x in primary.get("cases", []))
            or len(value.get("bernoulli_coverage", [])) != 4
            or any(x.get("pass") is not True for x in value.get("bernoulli_coverage", []))
            or value.get("zero_radius_failure") != "1"
            or len(value.get("closed_form_rate_checks", [])) != 4
            or any(x.get("pass") is not True for x in value.get("closed_form_rate_checks", []))):
        raise RuntimeError("saved finite-study acceptance roster failed")
    files = io.directory_files(output)
    science_files = {name[len("science/"):]: pin for name, pin in files.items()
                     if name.startswith("science/")}
    manifest = store.manifest()
    entries = manifest["entries"]
    if len(entries) != len({x["path"] for x in entries}) or any(not x["complete"] for x in entries):
        raise RuntimeError("duplicate or incomplete scientific originals")
    expected = {x["path"]: {"bytes": x["bytes"], "sha256": x["sha256"]} for x in entries}
    if science_files != expected:
        raise RuntimeError("scientific files differ from durable manifest")
    allowed = {"START.json", "SCIENCE_INTENT.json"} | {"science/" + x for x in expected}
    if set(files) != allowed or sum(x["bytes"] for x in science_files.values()) > 30 * MIB:
        raise RuntimeError("output set or scientific partition differs")
    return {"final_result": final_entry, "files_before_final_receipt": files}


def main():
    global _ENTRY_CONSUMED
    if _ENTRY_CONSUMED:
        raise RuntimeError("direct entry already consumed in this process")
    _ENTRY_CONSUMED = True
    entered_ns = time.monotonic_ns()
    entry_usage = usage()
    source = Path(__file__).resolve().parent
    record = {"schema": "trajectory-confidence-direct-receipt-v1", "accepted": False,
              "scientific_entry_attempts": 0, "scientific_calls_returned": 0,
              "source_declared_fork_exec_popen_calls": 0, "automatic_retries": 0,
              "runtime": {"pid": os.getpid(), "python": sys.version, "executable": sys.executable,
                          "platform": sys.platform, "isolated": sys.flags.isolated,
                          "no_site": sys.flags.no_site, "no_bytecode": sys.flags.dont_write_bytecode},
              "usage_at_instrumented_entry": entry_usage, "production_adoption": False,
              "model_runs": 0, "native_runs": 0, "real_users": 0,
              "acceptance_provisional_until_external_exit_zero_and_readback": True}
    guard = writer = io = store = gate = work = None
    expected = plan_bytes = output = args = None
    denied = {}
    succeeded = False
    try:
        # No scientific source is loaded before this protection readback.
        guard = DirectGuard()
        record["guard_at_entry"] = guard.entry
        parser = argparse.ArgumentParser()
        parser.add_argument("--plan-sha256", required=True)
        parser.add_argument("--output", required=True)
        args = parser.parse_args()
        plan, plan_bytes = read_plan(source, args.plan_sha256)
        expected = plan["source_files"]
        io = load_exact(source, "owned_io.py", "_trajectory_direct_io", expected)
        record["source_before"] = io.inventory(source, expected)
        if record["source_before"] != expected:
            raise RuntimeError("complete fixed-source inventory mismatch")
        record["plan_sha256"] = args.plan_sha256
        output = Path(args.output).resolve()
        if output == source or source in output.parents or output in source.parents:
            raise RuntimeError("direct output and frozen source must be disjoint")
        output.mkdir(parents=False, exist_ok=False)
        writer = DirectWriter(output)
        writer.json("START.json", dict(
            record, source=str(source), output=str(output), utc_epoch_ns=time.time_ns(),
            instrumented_entry_monotonic_ns=entered_ns, limits=plan["limits"],
            unique_output_directory=True, scientific_entry_attempts=0,
            entry_scope="finite stdlib startup precedes guard; no scientific work before guard",
            core_scope="same protected process, no OS exec after dumpable0; not arbitrary provider startup",
            global_single_execution_service=False))

        def api_guard(event, arguments):
            if event.startswith("socket.") or event in (
                "os.system", "os.fork", "os.forkpty", "os.posix_spawn",
                "os.exec", "subprocess.Popen", "pty.spawn",
            ):
                denied[event] = denied.get(event, 0) + 1
                raise RuntimeError("forbidden scientific Python API: " + event)

        sys.addaudithook(api_guard)
        store = io.DurableStore(output / "science")
        names = [x["id"] for x in json.loads(io.read_regular(
            source, "frozen_candidate002/CASE_PLAN.json", 65536))["groups"]]
        if len(names) != 23 or len(set(names)) != 23:
            raise RuntimeError("exact23 primary roster required")
        gate = PhaseGate(names)
        store.control("STUDY_START.json", {
            "schema": "trajectory-direct-study-start-v1", "pid": os.getpid(),
            "source_files": expected, "plan_sha256": args.plan_sha256,
            "deadline_monotonic_ns": guard.deadline_ns, "scientific_entry_attempts": 0})
        loaded = {}
        for name in NUMERIC_MODULES:
            loaded[name] = load_exact(
                source, "frozen_candidate002/source/" + name + ".py", name, expected)
        if "rational_work" in sys.modules or "occupancy_solver" in sys.modules:
            raise RuntimeError("unexpected preexisting legacy numeric module")
        remaining = max(0.0, (guard.deadline_ns - time.monotonic_ns()) / 1_000_000_000)
        work = loaded["bounded_stats"].Work(4000000, remaining)
        work.deadline = guard.deadline_ns / 1_000_000_000

        def durable_sink(body):
            entry = store.event(body)
            gate.accept_recorded(json.loads(body), entry)

        writer.json("SCIENCE_INTENT.json", {
            "schema": "trajectory-single-scientific-entry-intent-v1",
            "pid": os.getpid(), "entry_attempt_ordinal": 1,
            "note": "intent precedes invocation; alone it does not prove the function entered",
            "plan_sha256": args.plan_sha256, "automatic_retry": False})
        record["scientific_entry_attempts"] = 1
        loaded["run_study"].run_reviewed_study(
            source / "dependencies" / "core",
            source / "dependencies" / "reference" / "bernoulli_reference.py",
            durable_sink, work)
        record["scientific_calls_returned"] = 1
        if not gate.final_seen or gate.failed:
            raise RuntimeError("scientific entry returned without complete accepted phase roster")
        succeeded = True
    except BaseException as error:
        record["error"] = {
            "type": type(error).__name__, "message": str(error),
            "code": getattr(error, "code", None), "signal": getattr(error, "signum", None),
            "traceback": "".join(traceback.format_exception(type(error), error, error.__traceback__))}
    finally:
        record["phase_gate"] = None if gate is None else gate.snapshot()
        record["work"] = None if work is None else work.snapshot()
        record["accepted"] = False
        try:
            if guard is not None:
                record["guard_after"] = guard.snapshot()
                guard.require_protection(record["guard_after"])
            if io is not None and expected is not None:
                record["source_after"] = io.inventory(source, expected)
                record["source_unchanged"] = record["source_after"] == expected
                record["plan_unchanged"] = sha(
                    io.read_regular(source, "EXECUTION_PLAN.json", 65536)) == args.plan_sha256
                if not record["source_unchanged"] or not record["plan_unchanged"]:
                    raise RuntimeError("source/plan changed during direct execution")
            if store is not None:
                store.control("API_GUARD.json", {
                    "schema": "trajectory-python-api-observation-v1", "pid": os.getpid(),
                    "blocked_api_attempts": denied,
                    "scope": "Python audit APIs after installation, not OS syscall/network audit",
                    "source_declared_fork_exec_popen_calls": 0,
                    "no_arbitrary_native_sandbox_claim": True})
                record["scientific_original_files"] = store.manifest()
            if succeeded:
                if guard is None or writer is None or store is None or denied:
                    raise RuntimeError("missing guard/original writer or forbidden API attempt")
                record.update(validate_complete_study(io, output, store, gate, names))
                record["accepted"] = True
        except BaseException as error:
            record["accepted"] = False
            record["finalization_error"] = {
                "type": type(error).__name__, "message": str(error),
                "traceback": "".join(traceback.format_exception(type(error), error, error.__traceback__))}
        record["measurement_scope"] = (
            "RUSAGE_SELF covers this Python process from process start through final receipt preparation; "
            "instrumented entry wall begins after finite module-level stdlib imports; "
            "guarded wall begins at actual ITIMER_REAL installation; "
            "last receipt/stdio flushing and external startup/termination observation are separate")
        record["protection_scope"] = (
            "limits and nondumpable readback apply after guard installation, not provider launch; "
            "same trusted process performs no OS exec/fork/Popen after guard; "
            "not a malicious-native sandbox or proof against privileged external mutation")
        record["abrupt_termination_rule"] = (
            "SIGALRM default termination, SIGKILL/hard CPU or unwritable storage may leave only "
            "START/partial originals; external owner must retain the true terminal/unknown state; never retry")
        record["usage_before_final_receipts"] = usage()
        record["entry_wall_ns_before_final_receipts"] = time.monotonic_ns() - entered_ns
        record["guarded_wall_ns_before_final_receipts"] = (
            None if guard is None else time.monotonic_ns() - guard.wall_armed_ns)
        if writer is not None:
            if not record["accepted"]:
                writer.json("FAIL.json", {
                    "schema": "trajectory-direct-failure-v1", "pid": os.getpid(),
                    "scientific_entry_attempts": record["scientific_entry_attempts"],
                    "error": record.get("error"), "finalization_error": record.get("finalization_error"),
                    "phase_gate": record["phase_gate"], "automatic_retry": False})
            if io is not None:
                record["retained_files_before_final_receipt"] = io.directory_files(output)
            writer.json("DIRECT_RECEIPT.json", record)
            if io is not None:
                io.directory_files(output)  # include receipt in final file/count/32MiB check
    print(json.dumps({
        "accepted_provisional": record["accepted"],
        "scientific_entry_attempts": record["scientific_entry_attempts"],
        "scientific_calls_returned": record["scientific_calls_returned"],
        "source_declared_fork_exec_popen_calls": 0,
        "error_type": record.get("error", record.get("finalization_error", {})).get("type"),
        "external_exit_and_readback_still_required": True}, sort_keys=True))
    return 0 if record["accepted"] else 1


if __name__ == "__main__":
    exit_code = main()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(exit_code)
