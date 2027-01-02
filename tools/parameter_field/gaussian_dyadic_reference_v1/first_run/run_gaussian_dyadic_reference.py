"""Frozen functional checks for the dyadic Gaussian reference; no result-dependent tuning."""
import argparse
from dataclasses import fields, is_dataclass
from datetime import datetime, timezone
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import signal
import subprocess
import sys
import time
import traceback
import types

SELF, SPEC = "run_gaussian_dyadic_reference.py", "GAUSSIAN_DYADIC_FIRST_RUN_SPEC_V1.md"
MANIFEST, TARGET = "SOURCE_MANIFEST.json", "gaussian_dyadic_reference.py"
FIXTURES = "gaussian_dyadic_first_run_fixtures.py"
TARGET_DOC = "PFT_GAUSSIAN_DYADIC_REFERENCE_ZH.md"
TARGET_COMMIT = "518e1e99783b8d4770d27a8b5b3647bbdd71316d"
TARGET_HASHES = {
    TARGET: "8d5ea677bb5702757ca280c67c0668d3a067557803f972ab89ff263f57c1433c",
    TARGET_DOC: "0cd93e8365944bc6a8e74ca11593de730c6fbfcd2914e6a3b79a4b8a15c25f39",
}
SCHEMA = "hepta.gaussian-dyadic-first-functional-run.v1"
WALL_SECONDS, CPU_SECONDS, MEMORY_BYTES = 120, 60, 512 * 1024 * 1024
MAX_BYTES, EVENT_BYTES, RESERVE_BYTES = 16 * 1024 * 1024, 1024 * 1024, 131072
SUITE_WORK = 2_000_000
BUDGET_IDS = {}


def clock():
    return time.perf_counter_ns(), time.process_time_ns()


def elapsed(start):
    return {"wall_ns": time.perf_counter_ns() - start[0],
            "cpu_ns": time.process_time_ns() - start[1]}


def pack(value):
    if type(value) is F:
        bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        if bits > 12288:
            raise RuntimeError("audit rational serialization bit limit")
        return {"fraction": [str(value.numerator), str(value.denominator)], "bits": bits}
    if is_dataclass(value) and not isinstance(value, type):
        result = {"class": type(value).__name__,
                  "fields": {f.name: pack(getattr(value, f.name)) for f in fields(value)}}
        if id(value) in BUDGET_IDS:
            result["budget_id"] = BUDGET_IDS[id(value)]
        return result
    if type(value) is tuple:
        return {"tuple": [pack(x) for x in value]}
    if type(value) is list:
        return {"list": [pack(x) for x in value]}
    if type(value) is dict:
        return {key: pack(x) for key, x in value.items()}
    if type(value) is float:
        return {"binary64_hex": value.hex()}
    if value is None or type(value) in (str, int, bool):
        return value
    raise TypeError("unsupported audit value: " + type(value).__name__)


def encoded(value):
    return (json.dumps(value, sort_keys=True, allow_nan=False,
                       separators=(",", ":")) + "\n").encode()


def error_record(error):
    return {"type": type(error).__module__ + "." + type(error).__name__,
            "message": str(error), "traceback": traceback.format_exc()}


def reserved_write(path, value):
    start = clock()
    raw = encoded(value)
    if len(raw) > RESERVE_BYTES:
        raise RuntimeError("receipt byte reserve")
    temporary = path.with_suffix(".tmp")
    with temporary.open("wb") as stream:
        stream.write(raw + b" " * (RESERVE_BYTES - len(raw)))
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)
    return elapsed(start)


def small_read(path):
    if path.stat().st_size > 131072:
        raise ValueError("source byte limit")
    return path.read_bytes()


def preflight(args):
    here = Path(__file__).resolve().parent
    data = small_read(here / MANIFEST)
    if hashlib.sha256(data).hexdigest() != args.manifest_sha256:
        raise ValueError("manifest SHA256 mismatch")
    manifest = json.loads(data)
    if (manifest["schema"] != "hepta.gaussian-dyadic-first-run-source.v1"
            or manifest["target_commit"] != TARGET_COMMIT or manifest["target_files"] != TARGET_HASHES
            or set(manifest["runner_files"]) != {SELF, FIXTURES, SPEC}):
        raise ValueError("manifest source pins")
    hashes, sources = {}, {}
    for name, expected in manifest["runner_files"].items():
        raw = small_read(here / name)
        hashes[name] = hashlib.sha256(raw).hexdigest()
        if hashes[name] != expected:
            raise ValueError("runner source hash mismatch: " + name)
        sources[name] = raw
    for name, expected in TARGET_HASHES.items():
        raw = small_read(Path(args.source_dir) / name)
        hashes[name] = hashlib.sha256(raw).hexdigest()
        if hashes[name] != expected:
            raise ValueError("target hash mismatch: " + name)
        sources[name] = raw
    return hashes, sources


class Journal:
    def __init__(self, output):
        self.output, self.stream = output, (output / "CALLS.jsonl").open("xb")
        self.serial = self.bytes = self.event_id = self.durable_event_id = 0
        self.stack, self.stats, self.faults, self.budgets, self.buffer = [], {}, [], [], []
        self.case = None
        self.costs = {key: 0 for key in ("serialization_wall_ns", "serialization_cpu_ns",
                     "io_wall_ns", "io_cpu_ns", "checkpoint_wall_ns", "checkpoint_cpu_ns")}

    def event(self, kind, **items):
        try:
            start = clock()
            self.event_id += 1
            raw = encoded(pack({"kind": kind, "event_id": self.event_id, "case": self.case,
                                "monotonic_ns": time.perf_counter_ns(), **items}))
            for key, value in elapsed(start).items():
                self.costs["serialization_" + key] += value
            if len(raw) > EVENT_BYTES or self.bytes + len(raw) > MAX_BYTES:
                raise RuntimeError("journal byte limit")
            self.buffer.append(raw)
            self.bytes += len(raw)
        except BaseException as error:
            self.faults.append({"kind": kind, "type": type(error).__name__, "message": str(error)})
            raise

    def flush(self):
        start = clock()
        for raw in self.buffer:
            if self.stream.write(raw) != len(raw):
                raise OSError("short journal write")
        self.stream.flush()
        os.fsync(self.stream.fileno())
        self.buffer.clear()
        self.durable_event_id = self.event_id
        for key, value in elapsed(start).items():
            self.costs["io_" + key] += value

    def budget(self, module, limit=SUITE_WORK):
        remaining = SUITE_WORK - sum(b.used for b in self.budgets)
        if remaining < 1:
            raise RuntimeError("suite declared work exhausted before API call")
        b = module.Budget(min(limit, remaining))
        BUDGET_IDS[id(b)] = len(self.budgets) + 1
        self.budgets.append(b)
        return b

    def install(self, module, name):
        original = getattr(module, name)
        self.stats[name] = {key: 0 for key in ("attempts", "original_invocations", "original_returns",
                           "original_raises", "wrapper_returns", "wrapper_raises",
                           "blocked_before_original", "evidence_failures")}
        def call(*args, **kwargs):
            self.serial += 1
            identifier, counters = self.serial, self.stats[name]
            counters["attempts"] += 1
            parent = self.stack[-1] if self.stack else None
            self.stack.append(identifier)
            entered_original = evidence_failed = terminal_evidenced = False
            def evidence(kind, payload=None, **items):
                nonlocal evidence_failed
                try:
                    if payload is not None:
                        items.update(payload())
                    self.event(kind, call_id=identifier, api=name, **items)
                except BaseException:
                    evidence_failed = True
                    counters["evidence_failures"] += 1
                    raise
            try:
                budgets = [x for x in (*args, *kwargs.values()) if type(x) is module.Budget]
                evidence("api_attempt", parent_call_id=parent, args=args, kwargs=kwargs,
                         budgets_before=budgets)
                start = clock()
                entered_original = True
                counters["original_invocations"] += 1
                try:
                    result = original(*args, **kwargs)
                except BaseException as error:
                    counters["original_raises"] += 1
                    evidence("api_raise", payload=lambda: {"cost": elapsed(start),
                             "error": error_record(error), "budgets_after": budgets})
                    terminal_evidenced = True
                    raise
                else:
                    counters["original_returns"] += 1
                    evidence("api_return", payload=lambda: {"cost": elapsed(start),
                             "result": result, "budgets_after": budgets})
                    terminal_evidenced = True
                    counters["wrapper_returns"] += 1
                    return result
            except BaseException:
                if not entered_original:
                    counters["blocked_before_original"] += 1
                if not evidence_failed and (not entered_original or not terminal_evidenced):
                    counters["evidence_failures"] += 1
                counters["wrapper_raises"] += 1
                raise
            finally:
                self.stack.pop()
        setattr(module, name, call)

    def original_counts(self):
        return {name: {"attempts": s["original_invocations"], "returns": s["original_returns"],
                       "raises": s["original_raises"]} for name, s in self.stats.items()}

    def checkpoint(self, state):
        self.flush()
        balanced = (self.serial == sum(s["attempts"] for s in self.stats.values()) and all(
            s["attempts"] == s["original_invocations"] + s["blocked_before_original"]
            and s["original_invocations"] == s["original_returns"] + s["original_raises"]
            and s["attempts"] == s["wrapper_returns"] + s["wrapper_raises"]
            and s["wrapper_returns"] <= s["original_returns"] for s in self.stats.values()))
        evidence_ok = not self.faults and not any(s["evidence_failures"] for s in self.stats.values())
        state["audit"] = {"calls_complete_through_checkpoint": balanced and not self.stack and evidence_ok,
                          "counter_balanced": balanced, "api_counts": self.stats,
                          "original_call_projection": self.original_counts(),
                          "bytes": self.bytes, "faults": self.faults,
                          "durable_event_id": self.durable_event_id, "unknown_suffix_if_interrupted": True,
                          "phase_costs_before_this_checkpoint": dict(self.costs),
                          "unique_budgets": pack(self.budgets),
                          "declared_work": sum(b.used for b in self.budgets)}
        for key, value in reserved_write(self.output / "STATE.json", state).items():
            self.costs["checkpoint_" + key] += value



EXPECTED_COUNTS = {
    "exp_negative_bounds": {"attempts": 41, "returns": 33, "raises": 8},
    "reference_row": {"attempts": 14, "returns": 3, "raises": 11},
    "reference_counts": {"attempts": 8, "returns": 5, "raises": 3},
    "to_record": {"attempts": 5, "returns": 5, "raises": 0},
}


def interrupted(signum, frame):
    raise InterruptedError("signal " + str(signum))


def load_verified(name, filename, data):
    if name in sys.modules:
        raise RuntimeError("fresh worker module required")
    module = types.ModuleType(name)
    module.__file__ = filename
    sys.modules[name] = module
    exec(compile(data, filename, "exec"), module.__dict__)
    return module


def worker(args):
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_BYTES, MEMORY_BYTES))
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDS, CPU_SECONDS + 5))
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_BYTES, MAX_BYTES))
    for signum in (signal.SIGTERM, signal.SIGINT, signal.SIGXCPU):
        signal.signal(signum, interrupted)
    start, output = clock(), Path(args.output_dir)
    j, state = Journal(output), {"status": "running", "cases": [], "current_case": None}
    try:
        hashes, sources = preflight(args)
        m = load_verified("_frozen_gaussian_dyadic_reference", TARGET, sources[TARGET])
        fixtures = load_verified("_frozen_gaussian_dyadic_fixtures", FIXTURES, sources[FIXTURES])
        for name in EXPECTED_COUNTS:
            j.install(m, name)
        state["loaded_source_sha256"] = hashes
        state["loaded_from_verified_bytes"] = True
        state["runtime"] = {"python": sys.version, "executable": sys.executable, "platform": sys.platform,
                            "decimal_libmpdec": getattr(sys.modules.get("decimal"), "__libmpdec_version__", None)}
        j.event("worker_sources_loaded", hashes=hashes)
        suite_start = clock()
        fixtures.run_suite(m, j, state, pack, error_record)
        state["suite_cost_including_audit_and_oracles"] = elapsed(suite_start)
        state["expected_api_counts"] = EXPECTED_COUNTS
        passed = (len(state["cases"]) == 37 and all(c["status"] == "passed" for c in state["cases"])
                  and j.original_counts() == EXPECTED_COUNTS and not j.faults
                  and not any(s["evidence_failures"] or s["blocked_before_original"] for s in j.stats.values()))
        state["status"] = "passed_fixed_suite" if passed else "not_passed"
    except BaseException as error:
        state["status"] = "interrupted" if isinstance(error, InterruptedError) else "failed"
        state["error"] = error_record(error)
    finally:
        state["worker_cost_before_final_checkpoint"] = elapsed(start)
        state["peak_rss_linux_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        try:
            j.event("worker_finish", status=state["status"])
            j.checkpoint(state)
        finally:
            j.stream.close()
    print(json.dumps({"worker_status": state["status"], "audit_costs_including_final_checkpoint": j.costs,
                      "worker_cost_before_stdout": elapsed(start)}, sort_keys=True))
    return 0 if state["status"] == "passed_fixed_suite" and not j.faults else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-dir", required=True, help="Directory containing both pinned target files")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--frozen-commit", required=True)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{64}", args.manifest_sha256) or not re.fullmatch("[0-9a-f]{40}", args.frozen_commit):
        parser.error("full lowercase manifest SHA256 and freeze commit required")
    if args.worker:
        return worker(args)
    output = Path(args.output_dir).resolve()
    output.mkdir(parents=True, exist_ok=False)
    start, process, before = clock(), None, None
    receipt = {"schema": SCHEMA, "status": "starting", "manifest_sha256": args.manifest_sha256,
               "declared_frozen_commit": args.frozen_commit, "remote_commit_authenticated": False,
               "started_utc": datetime.now(timezone.utc).isoformat(), "controller_error": None,
               "expected_fixture_cases": 37, "no_retries_or_parameter_search": True,
               "numeric_comparisons_are_not_universal_proof": True, "automatic_pon_credit": False,
               "interrupted_suffix_unknown": True, "controller_receipt_costs": []}
    receipt["controller_receipt_costs"].append(reserved_write(output / "FINAL.json", receipt))
    receipt["controller_receipt_costs"].append(reserved_write(
        output / "STATE.json", {"status": "not_started", "cases": []}))
    for signum in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signum, interrupted)
    usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
        before, unused = preflight(args)
        receipt["source_hashes_before"] = before
        disk = os.statvfs(output)
        if disk.f_bavail * disk.f_frsize < 24 * 1024 * 1024:
            raise RuntimeError("insufficient output reserve; worker not started")
        command = [sys.executable, "-I", str(Path(__file__).resolve()), "--worker",
                   "--source-dir", str(Path(args.source_dir).resolve()), "--output-dir", str(output),
                   "--manifest-sha256", args.manifest_sha256, "--frozen-commit", args.frozen_commit]
        receipt["status"] = "worker_running"
        receipt["controller_receipt_costs"].append(reserved_write(output / "FINAL.json", receipt))
        with (output / "worker.stdout").open("xb") as stdout, (output / "worker.stderr").open("xb") as stderr:
            process = subprocess.Popen(command, stdout=stdout, stderr=stderr, start_new_session=True)
            receipt["worker_exit_code"] = process.wait(timeout=WALL_SECONDS)
    except BaseException as error:
        receipt["controller_error"] = error_record(error)

    finally:
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGTERM)
                process.wait(timeout=5)
            except ProcessLookupError:
                pass
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
        if process is not None:
            process.wait()
        receipt["worker_exit_code"] = process.returncode if process is not None else None
        try:
            receipt["worker"] = json.loads(small_read(output / "STATE.json"))
            lines = small_read(output / "worker.stdout").decode().splitlines()
            receipt["worker_measurement"] = json.loads(lines[-1]) if lines else None
        except BaseException as error:
            receipt["worker_read_error"] = error_record(error)
        try:
            after, unused = preflight(args)
            receipt["source_hashes_after"] = after
            receipt["source_unchanged"] = before is not None and before == after
        except BaseException as error:
            receipt["post_source_error"], receipt["source_unchanged"] = error_record(error), False
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt["child_user_cpu_seconds"] = usage.ru_utime - usage_before.ru_utime
        receipt["child_system_cpu_seconds"] = usage.ru_stime - usage_before.ru_stime
        receipt["child_peak_rss_linux_kib"] = usage.ru_maxrss
        receipt["controller_cost_before_final_receipt"] = elapsed(start)
        receipt["finished_utc"] = datetime.now(timezone.utc).isoformat()
        worker_state, measurement = receipt.get("worker") or {}, receipt.get("worker_measurement") or {}
        audit = worker_state.get("audit", {})
        receipt["interrupted_suffix_unknown"] = (not measurement or bool(audit.get("faults"))
                                                or not audit.get("calls_complete_through_checkpoint", False))
        passed = (receipt["worker_exit_code"] == 0 and receipt["controller_error"] is None
                  and receipt.get("source_unchanged") and worker_state.get("status") == "passed_fixed_suite"
                  and measurement.get("worker_status") == "passed_fixed_suite"
                  and not receipt["interrupted_suffix_unknown"])
        receipt["status"] = "passed_fixed_suite" if passed else "not_passed_or_interrupted"
        try:
            reserved_write(output / "FINAL.json", receipt)
        except BaseException as error:
            receipt["status"] = "receipt_failure"
            reserved_write(output / "FINAL.json", {"schema": SCHEMA, "status": "receipt_failure",
                                                   "error": str(error), "prior_evidence_retained": True})
    print(json.dumps({"status": receipt["status"], "receipt": str(output / "FINAL.json")}))
    return 0 if receipt["status"] == "passed_fixed_suite" else 1


if __name__ == "__main__":
    raise SystemExit(main())
