"""Frozen-fixture exact iterations; parent supervision preserves partial evidence."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction as F
from functools import wraps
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

SCHEMA = "hepta.probability-exact-iteration-run.v1"
SELF = "run_exact_probability_iterations.py"
SPEC = "EXACT_ITERATION_SPEC_V1.md"
MANIFEST = "SOURCE_MANIFEST.json"
WALL_SECONDS, CPU_SECONDS, MEMORY_BYTES = 180, 120, 512 * 1024 * 1024
MAX_BYTES, MAX_EVENT_BYTES, RESERVE_BYTES = 32 * 1024 * 1024, 2 * 1024 * 1024, 65536
DEPENDENCIES = {
    "gap": ("probability_gap_exact_v1/probability_gap_exact.py",
            "9d8ec573836ee9c8421df6f2017d3b1ad305fe86698ead9af01ae363c3a54c00"),
    "waterfill": ("probability_waterfill_v1/waterfill_exact.py",
                  "a5ab58decd7075b787007296a1fd8abf663a15691b88c900c2ba8ed4f01bdecd"),
    "verifier": ("probability_waterfill_v1/verify_waterfill_exact.py",
                 "9bc931e6da891149a832cd5022f6d91afb16706eb39e79d1f68083ba3c48e07c"),
}
BUDGET_TYPES = ()
FIXTURES = (
    dict(name="A", gates=((1,), (1,)), labels=(0, 1), weights=(F(2, 3), F(1, 3)),
         initial=((F(1, 2), F(1, 2)),), c=F(1, 2), delta=F(1, 10), epsilon=F(1, 1000),
         cap=64, reference=((F(2, 3), F(1, 3)),)),
    dict(name="B", gates=((F(3, 4), F(1, 4)), (F(1, 4), F(3, 4))), labels=(0, 1),
         weights=(F(1, 2), F(1, 2)), initial=((F(1, 2), F(1, 2)), (F(1, 2), F(1, 2))),
         c=F(1, 2), delta=F(1, 10), epsilon=F(1, 100000), cap=16,
         reference=((F(9, 10), F(1, 10)), (F(1, 10), F(9, 10)))),
)


def qstr(value):
    return str(value.numerator) + "/" + str(value.denominator)


def default(value):
    if type(value) is F:
        if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > 4096:
            raise ValueError("runner serialization rational bit budget")
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if BUDGET_TYPES and isinstance(value, BUDGET_TYPES):
        return {"budget_object": type(value).__name__, "state": dict(vars(value))}
    raise TypeError("Unsupported captured value: " + type(value).__name__)


def encoded(value):
    return (json.dumps(value, default=default, sort_keys=True, allow_nan=False,
                       separators=(",", ":")) + "\n").encode()


def clock():
    return time.perf_counter_ns(), time.process_time_ns()


def elapsed(start):
    return {"wall_ns": time.perf_counter_ns() - start[0], "cpu_ns": time.process_time_ns() - start[1]}


def parse_q(value):
    if type(value) is str and len(value) <= 2472 and re.fullmatch(r"-?[0-9]+/[1-9][0-9]*", value):
        n, d = value.split("/")
    elif type(value) is dict and set(value) == {"numerator", "denominator"}:
        n, d = value["numerator"], value["denominator"]
    else:
        raise ValueError("runner rational representation")
    if type(n) is not str or type(d) is not str or max(len(n), len(d)) > 1236:
        raise ValueError("runner rational record domain")
    numerator, denominator = int(n), int(d)
    if denominator <= 0 or max(abs(numerator).bit_length(), denominator.bit_length()) > 4096:
        raise ValueError("runner rational value budget")
    return F(numerator, denominator)


def parse_matrix(rows):
    return tuple(tuple(parse_q(x) for x in row) for row in rows)


def candidate_id(b):
    value = [[qstr(x) for x in row] for row in b]
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def rational_peak(value):
    if type(value) is F:
        return max(abs(value.numerator).bit_length(), value.denominator.bit_length())
    if type(value) is dict:
        if set(value) == {"numerator", "denominator"}:
            return rational_peak(parse_q(value))
        return max((rational_peak(x) for x in value.values()), default=0)
    if type(value) in (tuple, list):
        return max((rational_peak(x) for x in value), default=0)
    if type(value) is str and re.fullmatch(r"-?[0-9]+/[1-9][0-9]*", value):
        return rational_peak(parse_q(value))
    return 0


def budget_states(values, tb=None):
    found = {}
    def inspect(value):
        if BUDGET_TYPES and isinstance(value, BUDGET_TYPES):
            found[str(id(value))] = {"class": type(value).__name__, "state": dict(vars(value))}
    for value in values:
        inspect(value)
    locals_found = []
    while tb is not None:
        for key in ("self", "budget", "arithmetic", "work"):
            inspect(tb.tb_frame.f_locals.get(key))
        scalar = {k: v for k, v in tb.tb_frame.f_locals.items()
                  if k in ("bits", "bound", "upper", "cap", "size") and type(v) is int}
        if scalar:
            locals_found.append({"function": tb.tb_frame.f_code.co_name, "values": scalar})
        tb = tb.tb_next
    return {"objects": list(found.values()), "refusal_locals": locals_found}


def small_read(path, limit=131072):
    if path.stat().st_size > limit:
        raise ValueError("source file byte budget")
    return path.read_bytes()


def preflight(args):
    here = Path(__file__).resolve().parent
    raw = small_read(here / MANIFEST)
    if hashlib.sha256(raw).hexdigest() != args.manifest_sha256:
        raise ValueError("source manifest hash mismatch")
    manifest = json.loads(raw)
    if manifest["schema"] != "hepta.probability-exact-iteration-source.v1":
        raise ValueError("source manifest schema")
    hashes, sources = {}, {}
    for name in (SELF, SPEC):
        data = small_read(here / name)
        hashes[name] = hashlib.sha256(data).hexdigest()
        if hashes[name] != manifest["source_files"][name]:
            raise ValueError("runner/spec source hash mismatch: " + name)
    for key, (relative, expected) in DEPENDENCIES.items():
        entry = manifest["dependencies"][key]
        commit = "ae0f9589a09936364599a79233cb7b26780880c2" if key == "gap" else "d2688d0dcd97878401f868305faf628870e79f3c"
        if (entry["relative_path"], entry["sha256"], entry["commit"]) != (relative, expected, commit):
            raise ValueError("dependency manifest mismatch")
        data = small_read(Path(args.source_root) / relative)
        hashes[key] = hashlib.sha256(data).hexdigest()
        if hashes[key] != expected:
            raise ValueError("dependency hash mismatch: " + key)
        sources[key] = data
    return hashes, sources


def load_verified(sources):
    modules = {}
    for key, data in sources.items():
        name = "_frozen_probability_iteration_" + key
        if name in sys.modules:
            raise RuntimeError("fresh worker required")
        module = types.ModuleType(name)
        module.__file__ = DEPENDENCIES[key][0]
        sys.modules[name] = module
        exec(compile(data, module.__file__, "exec"), module.__dict__)
        modules[key] = module
    return modules


def reserved_write(path, value, atomic=False):
    raw = encoded(value)
    if len(raw) > RESERVE_BYTES:
        raise RuntimeError("receipt reserve exceeded")
    target = path.with_suffix(".tmp") if atomic else path
    with target.open("wb") as stream:
        stream.write(raw + b" " * (RESERVE_BYTES - len(raw)))
        stream.flush()
        os.fsync(stream.fileno())
    if atomic:
        os.replace(target, path)


class Journal:
    def __init__(self, output):
        self.output = output
        self.stream = (output / "CALLS.jsonl").open("xb")
        self.next_id, self.bytes = 0, 0
        self.stack, self.counts, self.faults = [], {}, []
        self.context = {}
        self.phases = {"serialization_wall_ns": 0, "serialization_cpu_ns": 0,
                       "io_wall_ns": 0, "io_cpu_ns": 0}

    def event(self, kind, **fields):
        try:
            start = clock()
            raw = encoded({"kind": kind, "monotonic_ns": time.perf_counter_ns(),
                           "process_cpu_ns": time.process_time_ns(), **self.context, **fields})
            cost = elapsed(start)
            for key, value in cost.items():
                self.phases["serialization_" + key] += value
            if len(raw) > MAX_EVENT_BYTES or self.bytes + len(raw) > MAX_BYTES:
                raise RuntimeError("journal byte budget")
            start = clock()
            if self.stream.write(raw) != len(raw):
                raise RuntimeError("short journal write")
            self.stream.flush()
            os.fsync(self.stream.fileno())
            self.bytes += len(raw)
            cost = elapsed(start)
            for key, value in cost.items():
                self.phases["io_" + key] += value
        except BaseException as error:
            self.faults.append({"type": type(error).__name__, "message": str(error)})
            try:
                reserved_write(self.output / "EMERGENCY.json",
                               {"status": "evidence_failure", "active_call_ids": self.stack,
                                "error": self.faults[-1], "counts": self.counts, "failed_event": kind,
                                "call_id": fields.get("call_id"), "original_call_cost": fields.get("cost")})
            except BaseException:
                pass
            raise RuntimeError("evidence persistence failure") from error

    def install(self, owner, attribute, label):
        original = getattr(owner, attribute)
        counters = self.counts.setdefault(label, dict(attempts=0, invocations=0, returns=0, raises=0,
                                                      wrapper_returns=0, blocked_before_original=0))
        @wraps(original)
        def traced(*args, **kwargs):
            counters["attempts"] += 1
            self.next_id += 1
            call_id, parent_id = self.next_id, self.stack[-1] if self.stack else None
            self.stack.append(call_id)
            try:
                try:
                    self.event("api_attempt", call_id=call_id, parent_id=parent_id, function=label,
                               args=args, kwargs=kwargs, input_rational_peak_bits=rational_peak(args),
                               budget_before=budget_states(args))
                except BaseException:
                    counters["blocked_before_original"] += 1
                    raise
                counters["invocations"] += 1
                start = clock()
                try:
                    result = original(*args, **kwargs)
                except BaseException as error:
                    cost = elapsed(start)
                    counters["raises"] += 1
                    self.event("api_raised", call_id=call_id, function=label, cost=cost,
                               error_type=type(error).__name__, message=str(error),
                               category=getattr(error, "category", None), code=getattr(error, "code", None),
                               details=getattr(error, "details", None),
                               partial_budget=budget_states(args, error.__traceback__),
                               traceback="".join(traceback.format_exception(type(error), error, error.__traceback__))[-24000:])
                    raise
                else:
                    cost = elapsed(start)
                    counters["returns"] += 1
                    self.event("api_returned", call_id=call_id, function=label, cost=cost, result=result,
                               output_rational_peak_bits=rational_peak(result), budget_after=budget_states(args))
                    counters["wrapper_returns"] += 1
                    return result
            finally:
                self.stack.pop()
        setattr(owner, attribute, traced)

    def snapshot(self):
        return {"counts": self.counts, "phases": self.phases, "faults": self.faults,
                "bytes": self.bytes, "assigned_call_ids": self.next_id, "active_call_ids": list(self.stack),
                "nested_api_intervals_overlap": True, "inclusive_timings_include_nested_audit": True}


def theory_budget(fixture):
    alpha = 1 - len(fixture["initial"][0]) * fixture["delta"]
    curvature = 2 * alpha * alpha / ((1 - fixture["c"]) * fixture["delta"] ** 2)
    descent = min(fixture["epsilon"] ** 2 / (2 * curvature),
                  (1 - fixture["c"]) * fixture["epsilon"] / 2)
    bound = (alpha / fixture["delta"]) / descent
    return {"alpha": alpha, "M_Q": curvature, "d_epsilon": descent,
            "A_upper": alpha / fixture["delta"], "K_rat": bound.numerator // bound.denominator,
            "practical_cap": fixture["cap"], "practical_cap_is_not_the_theorem_budget": True}


def checkpoint(output, state, journal):
    state["audit"] = journal.snapshot()
    reserved_write(output / "STATE.json", state, atomic=True)


def run_case(fixture, modules, journal, state):
    b = fixture["initial"]
    case = {"fixture": fixture, "status": "running", "updates_completed": 0, "gap_checks_attempted": 0,
            "current_candidate": b, "last_fresh_gap": None, "theoretical_budget": theory_budget(fixture)}
    state["cases"].append(case)
    journal.context = {"fixture": fixture["name"]}
    journal.event("fixture_begin", fixture_definition=fixture, theoretical_budget=case["theoretical_budget"])
    try:
        for k in range(fixture["cap"] + 1):
            journal.context = {"fixture": fixture["name"], "updates_completed": k, "stage": "fresh_gap"}
            case["gap_checks_attempted"] += 1
            checkpoint(journal.output, state, journal)
            report = modules["gap"].recompute_candidate_gap(
                b, fixture["gates"], fixture["labels"], fixture["weights"], fixture["delta"])
            if report["candidate_sha256"] != candidate_id(b) or parse_q(report["raw_weight_total"]) != 1:
                raise RuntimeError("fresh-gap candidate or fixture-weight binding failed")
            gap = parse_q(report["mean_gap"])
            case["last_fresh_gap"] = {"at_updates_completed": k, "candidate_sha256": candidate_id(b),
                                     "mean_gap": gap, "raw_gap": report["raw_gap"],
                                     "input_binding_sha256": report["input_binding_sha256"]}
            checkpoint(journal.output, state, journal)
            if gap <= fixture["epsilon"]:
                case["status"] = "gap_passed"
                case["equals_reference_optimum"] = b == fixture["reference"]
                break
            if k == fixture["cap"]:
                case["status"] = "practical_cap_reached_without_gap_pass"
                break
            counts = parse_matrix(report["raw_candidate_counts"])
            journal.context["stage"] = "exact_step"
            result = modules["waterfill"].probability_step(b, counts, fixture["c"], fixture["delta"])
            record = modules["waterfill"].to_record(result)
            journal.context["stage"] = "independent_step_check"
            checked = modules["verifier"].verify_step(b, counts, fixture["c"], fixture["delta"], record)
            proposed = parse_matrix(record["probabilities"])
            if checked.get("verified") is not True or proposed != result["probabilities"]:
                raise RuntimeError("independent step verification or output binding failed")
            b = proposed
            case["current_candidate"], case["updates_completed"] = b, k + 1
            journal.event("verified_update_committed", candidate_sha256=candidate_id(b), candidate=b)
            checkpoint(journal.output, state, journal)
    except ValueError as error:
        category = getattr(error, "category", "")
        case["status"] = "budget_refused" if category == "budget" or "budget" in str(error).lower() else "api_refused"
        case["error"] = {"type": type(error).__name__, "message": str(error),
                         "category": category, "code": getattr(error, "code", None)}
    finally:
        checkpoint(journal.output, state, journal)
    journal.event("fixture_end", status=case["status"], updates_completed=case["updates_completed"])


def interrupted(signum, frame):
    raise InterruptedError("worker signal " + str(signum))


def worker(args):
    global BUDGET_TYPES
    output = Path(args.output_dir)
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_BYTES, MEMORY_BYTES))
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDS, CPU_SECONDS + 5))
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_BYTES, MAX_BYTES))
    for signum in (signal.SIGTERM, signal.SIGINT, signal.SIGXCPU):
        signal.signal(signum, interrupted)
    journal, state, start = Journal(output), {"status": "starting", "cases": []}, clock()
    try:
        hashes, sources = preflight(args)
        modules = load_verified(sources)
        BUDGET_TYPES = (modules["gap"]._Budget, modules["waterfill"]._Arithmetic, modules["verifier"].ExactWork)
        for key, names in (("gap", ("recompute_candidate_gap", "_gradient_gap")),
                           ("waterfill", ("probability_step", "_solve", "to_record")),
                           ("verifier", ("verify_step", "row_check"))):
            for name in names:
                journal.install(modules[key], name, key + "." + name)
        state["loaded_source_sha256"] = hashes
        state["loaded_from_verified_bytes"] = True
        journal.event("worker_sources_loaded", source_sha256=hashes)
        for fixture in FIXTURES:
            run_case(fixture, modules, journal, state)
        state["status"] = "gap_passed_both" if len(state["cases"]) == 2 and all(c["status"] == "gap_passed" for c in state["cases"]) else "not_passed"
    except BaseException as error:
        state["status"] = "interrupted" if isinstance(error, (KeyboardInterrupt, InterruptedError, SystemExit)) else "failed"
        state["error"] = {"type": type(error).__name__, "message": str(error),
                          "traceback": traceback.format_exc()[-24000:]}
    finally:
        for case in state["cases"]:
            if case["status"] == "running":
                case["status"] = state["status"]
        state["worker_cost"] = elapsed(start)
        state["peak_rss_platform_units"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        checkpoint(output, state, journal)
        journal.stream.close()
    return 0 if state["status"] == "gap_passed_both" and not journal.faults else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", required=True, help="Directory containing the two pinned dependency folders")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--frozen-commit", required=True)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{64}", args.manifest_sha256) or not re.fullmatch("[0-9a-f]{40}", args.frozen_commit):
        parser.error("Full lowercase source-manifest SHA256 and declared freeze commit required")
    if args.worker:
        return worker(args)
    output = Path(args.output_dir).resolve()
    output.mkdir(parents=True, exist_ok=False)
    receipt = {"schema": SCHEMA, "status": "starting", "declared_frozen_commit": args.frozen_commit,
               "manifest_sha256": args.manifest_sha256, "remote_commit_authenticated": False,
               "started_utc": datetime.now(timezone.utc).isoformat(), "fixture_names": ["A", "B"],
               "source_hashes_before": None, "source_hashes_after": None,
               "worker": None, "controller_error": None, "no_float_log_nll_claim": True,
               "no_original_data_or_native_execution_authentication": True, "automatic_pon_credit": False}
    reserved_write(output / "FINAL.json", receipt)
    reserved_write(output / "STATE.json", {"status": "not_started", "cases": []})
    reserved_write(output / "EMERGENCY.json", {"status": "reserved"})
    for signum in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signum, interrupted)
    process, before, start = None, None, clock()
    usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
        before, unused = preflight(args)
        receipt["source_hashes_before"] = before
        disk = os.statvfs(output)
        if disk.f_bavail * disk.f_frsize < 40 * 1024 * 1024:
            raise RuntimeError("insufficient output reserve; worker not started")
        command = [sys.executable, "-I", str(Path(__file__).resolve()), "--worker",
                   "--source-root", str(Path(args.source_root).resolve()), "--output-dir", str(output),
                   "--manifest-sha256", args.manifest_sha256, "--frozen-commit", args.frozen_commit]
        receipt["status"] = "worker_running"
        reserved_write(output / "FINAL.json", receipt)
        with (output / "worker.stdout").open("xb") as stdout, (output / "worker.stderr").open("xb") as stderr:
            process = subprocess.Popen(command, stdout=stdout, stderr=stderr, start_new_session=True)
            receipt["worker_exit_code"] = process.wait(timeout=WALL_SECONDS)
    except BaseException as error:
        receipt["controller_error"] = {"type": type(error).__name__, "message": str(error),
                                       "traceback": traceback.format_exc()[-16000:]}
    finally:
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
        receipt["worker_exit_code"] = process.returncode if process is not None else None
        try:
            receipt["worker"] = json.loads((output / "STATE.json").read_bytes())
        except BaseException as error:
            receipt["state_read_error"] = str(error)
        try:
            after, unused = preflight(args)
            receipt["source_hashes_after"] = after
            receipt["source_unchanged"] = before is not None and before == after
        except BaseException as error:
            receipt["post_source_error"] = str(error)
            receipt["source_unchanged"] = False
        usage_after = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt["controller_cost"] = elapsed(start)
        receipt["child_user_cpu_seconds"] = usage_after.ru_utime - usage_before.ru_utime
        receipt["child_system_cpu_seconds"] = usage_after.ru_stime - usage_before.ru_stime
        receipt["child_peak_rss_platform_units"] = usage_after.ru_maxrss
        receipt["finished_utc"] = datetime.now(timezone.utc).isoformat()
        worker_state = receipt.get("worker") or {}
        succeeded = (receipt.get("worker_exit_code") == 0 and receipt["controller_error"] is None
                     and receipt.get("source_unchanged") and worker_state.get("status") == "gap_passed_both")
        receipt["status"] = "gap_passed_both" if succeeded else "not_passed_or_interrupted"
        try:
            reserved_write(output / "FINAL.json", receipt)
        except BaseException as error:
            receipt["status"] = "receipt_failure"
            reserved_write(output / "FINAL.json", {"schema": SCHEMA, "status": "receipt_failure",
                                                   "error": str(error), "prior_evidence_retained": True})
    print(json.dumps({"status": receipt["status"], "receipt": str(output / "FINAL.json")}))
    return 0 if receipt["status"] == "gap_passed_both" else 1


if __name__ == "__main__":
    raise SystemExit(main())
