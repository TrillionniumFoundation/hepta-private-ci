"""SOURCE_ONLY isolated native arithmetic worker; root must admit the frozen request."""
import os
from pathlib import Path
import resource
import signal
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from bridge_native_io import (
    need, issue, pin, unique_json, read_exact, snapshot, unchanged, direct,
    write_new, stdout_json)
from bridge_native_stream import Budget, small_exact
from bridge_native_supervisor import parent_guard
from bridge_native_work import run_fixed, recorded_error, checkpoint

PHASE = {"value": "ADMISSION", "stop_requested": None}
STOP = {"requested": None, "signals": []}


class BudgetStop(RuntimeError):
    pass


def stop_signal(number, frame):
    STOP["signals"].append(number)
    PHASE["stop_requested"] = number
    if STOP["requested"] is None:
        STOP["requested"] = number
    if PHASE["value"] not in ("RETAINING", "FINALIZING"):
        raise BudgetStop("native bounded worker stop signal "+str(number))


def actual_limits():
    return {name: list(resource.getrlimit(getattr(resource, name))) for name in
            ("RLIMIT_CPU", "RLIMIT_AS", "RLIMIT_FSIZE", "RLIMIT_NOFILE", "RLIMIT_CORE")}


def main():
    began = time.monotonic_ns()
    report = dict(schema="hepta.raw32.center-bridge.native-worker.v1", status="STARTED",
        first_error=None, secondary_errors=[], streams=[], small_writes=[],
        inputs_before={}, inputs_after={}, sources_before={}, sources_after={},
        after_errors=[], first_full_worker_entry=True,
        actual_scientific_model_calls=0, provider_calls=0, Torch_imports=0)
    budget = Budget()
    freeze = None
    source_entries = input_entries = None
    root = None
    first = None
    report["resource_stop"] = STOP
    for number in (signal.SIGTERM, signal.SIGXCPU, signal.SIGXFSZ):
        signal.signal(number, stop_signal)
    try:
        need(len(sys.argv) == 4 and sys.flags.isolated and sys.flags.no_site
             and sys.dont_write_bytecode, "exact -I -S -B worker invocation")
        raw = read_exact(Path(sys.argv[1]),
            dict(bytes=int(sys.argv[2]), sha256=sys.argv[3]),
            report.setdefault("freeze_before", {}), cap=1048576)
        freeze = unique_json(raw)
        need(freeze["schema"] == "hepta.raw32.center-bridge.native-run.v1"
             and freeze["candidate_execution_mode"] == "ROOT_REVIEW_REQUIRED_EXACTLY_ONCE",
             "frozen native run contract")
        root = Path(freeze["run_root"])
        need(HERE == root/"source" and Path(sys.argv[1]) == root/"RUN_FREEZE.original.json"
             and os.getpgrp() == os.getpid(), "owner-owned isolated worker process group")
        expected_limits = {
            "RLIMIT_CPU": [1800, 1920], "RLIMIT_AS": [3*1024**3, 3*1024**3],
            "RLIMIT_FSIZE": [4*1048576, 4*1048576], "RLIMIT_NOFILE": [64, 64],
            "RLIMIT_CORE": [0, 0]}
        limits = actual_limits()
        expected_parent = int(os.environ["HEPTA_NATIVE_OWNER_PID"])
        guard = parent_guard(expected_parent)
        need(limits == expected_limits and len(os.sched_getaffinity(0)) == 1
             and os.getpriority(os.PRIO_PROCESS, 0) >= 15, "actual worker limits and CPU")
        report["environment"] = dict(pid=os.getpid(), ppid=os.getppid(), pgid=os.getpgrp(),
            uid=os.getuid(), python=sys.version, executable=str(Path(sys.executable).resolve()),
            uname=dict(zip(("sysname", "nodename", "release", "version", "machine"), os.uname())),
            limits=limits, affinity=sorted(os.sched_getaffinity(0)),
            expected_parent_pid=expected_parent, parent_death_signal=guard,
            nice=os.getpriority(os.PRIO_PROCESS, 0))
        read_exact(Path(sys.executable).resolve(), freeze["interpreter"]["pin"],
                   report.setdefault("interpreter_before", {}))
        source_entries = {name: dict(path=str(HERE/name), pin=info, cap=1048576)
                          for name, info in freeze["sources"].items()}
        input_entries = {name: dict(path=str(root/"input_before"/name), pin=info["pin"],
                                   cap=info["cap"]) for name, info in freeze["inputs"].items()}
        source_data = snapshot(source_entries, report["sources_before"])
        data = snapshot(input_entries, report["inputs_before"])
        from bridge_native_loader import prior_acceptance
        report["native_input_lineage"] = {}
        prior_acceptance(data, source_data["NATIVE_ACCEPTANCE.original.json"],
            source_data["NATIVE_LINEAGE.original.json"], report["native_input_lineage"])
        need("torch" not in sys.modules and "numpy" not in sys.modules, "no model stack imported")
        checkpoint(root/"work", "WORKER_START.private.json",
            dict(schema=report["schema"], environment=report["environment"],
                 sources=report["sources_before"], inputs=report["inputs_before"]), report)
        PHASE["value"] = "WORKING"
        run_fixed(data, root/"work", budget, report, PHASE)
    except BaseException as error:
        first = error
        if report["first_error"] is None:
            recorded_error(report, "worker", error)
    finally:
        PHASE["value"] = "FINALIZING"
        def after(label, body):
            nonlocal first
            try:
                body()
            except BaseException as error:
                report["after_errors"].append(dict(stage=label, error=issue(error)))
                if first is None:
                    first = error
                    if report["first_error"] is None:
                        recorded_error(report, "after:"+label, error)
        if source_entries is not None:
            after("sources", lambda: snapshot(source_entries, report["sources_after"]))
            if len(report["sources_before"]) == len(source_entries):
                after("source equality", lambda: unchanged(
                    report["sources_before"], report["sources_after"]))
        if input_entries is not None:
            after("inputs", lambda: snapshot(input_entries, report["inputs_after"]))
            if len(report["inputs_before"]) == len(input_entries):
                after("input equality", lambda: unchanged(
                    report["inputs_before"], report["inputs_after"]))
        if freeze is not None:
            after("interpreter", lambda: read_exact(Path(sys.executable).resolve(),
                freeze["interpreter"]["pin"], report.setdefault("interpreter_after", {})))
            if "interpreter_before" in report and "interpreter_after" in report:
                after("interpreter equality", lambda: unchanged(
                    {"python": report["interpreter_before"]}, {"python": report["interpreter_after"]}))
            after("freeze", lambda: read_exact(Path(sys.argv[1]),
                dict(bytes=int(sys.argv[2]), sha256=sys.argv[3]),
                report.setdefault("freeze_after", {}), cap=1048576))
        after("no Torch", lambda: need("torch" not in sys.modules and "numpy" not in sys.modules,
                                       "no model import after work"))
        if STOP["requested"] is not None and first is None:
            first = BudgetStop("resource stop requested during retention/finalization")
            recorded_error(report, "resource stop", first)
    report.update(status="PASS" if first is None and report["first_error"] is None else "FAILED",
                  wall_ns=time.monotonic_ns()-began, output_budget=budget.report())
    receipt = fallback_receipt = None
    if root is not None:
        try:
            write_row = {}
            raw = small_exact(report)
            receipt = write_new(root/"work"/"WORKER_RESULT.private.json", raw, write_row)
            report["terminal_write_observation"] = write_row
        except BaseException as error:
            if first is None:
                first = error
                recorded_error(report, "result retention", error)
            else:
                report["secondary_errors"].append(dict(stage="result retention", error=issue(error)))
            report["status"] = "FAILED"
            try:
                fallback = dict(schema=report["schema"], status="FAILED",
                    first_error=report["first_error"], secondary_errors=report["secondary_errors"],
                    cases_started=report.get("cases_started", 0),
                    cases_returned=report.get("cases_returned", 0),
                    adapters_started=report.get("adapters_started", 0),
                    adapters_returned=report.get("adapters_returned", 0),
                    output_budget=budget.report(), full_report_retention_failed=True)
                fallback_receipt = write_new(root/"work"/"WORKER_RETENTION_FAILURE.private.json",
                                             small_exact(fallback), {})
            except BaseException as secondary:
                report["secondary_errors"].append(dict(stage="fallback", error=issue(secondary)))
    if STOP["requested"] is not None and first is None:
        first = BudgetStop("resource stop observed after terminal report serialization")
        recorded_error(report, "late resource stop", first)
        report["status"] = "FAILED"
        if root is not None:
            try:
                fallback_receipt = write_new(root/"work"/"WORKER_RETENTION_FAILURE.private.json",
                    small_exact(dict(schema=report["schema"], status="FAILED",
                        first_error=report["first_error"], secondary_errors=report["secondary_errors"],
                        terminal_report_predated_stop=True, superseded_pass_is_not_accepted=True)), {})
            except BaseException as secondary:
                report["secondary_errors"].append(dict(stage="late stop retention", error=issue(secondary)))
    def brief(record):
        if record is None:
            return None
        error = record.get("error", record)
        return dict(stage=record.get("stage"), type=error.get("type"),
                    message=error.get("message", "")[:2048])
    summary = dict(schema=report["schema"], status=report["status"], result=receipt,
        first_error=brief(report["first_error"]),
        secondary_errors=[brief(v) for v in report["secondary_errors"][-4:]],
        fallback_result=fallback_receipt,
        full_errors_retained_in_result_or_fallback=(receipt is not None or fallback_receipt is not None)
            and STOP["requested"] is None,
        cases_started=report.get("cases_started", 0), cases_returned=report.get("cases_returned", 0),
        adapters_started=report.get("adapters_started", 0),
        adapters_returned=report.get("adapters_returned", 0),
        new_model_calls=0, original_normal_collection_complete=False)
    try:
        stdout_json(summary)
    except BaseException as error:
        if first is None:
            first = error
        try:
            os.write(2, ("worker summary write failed: "+type(error).__name__+"\n").encode())
        except BaseException:
            pass
    return 0 if first is None and report["status"] == "PASS" and STOP["requested"] is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
