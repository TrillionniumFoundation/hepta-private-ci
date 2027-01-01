"""SOURCE_ONLY native owner. One frozen arithmetic worker; no provider or old task replay."""
import hashlib
import os
from pathlib import Path
import resource
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from bridge_native_io import (
    need, issue, unique_json, read_exact, snapshot, unchanged, mkdir_new,
    write_new, write_json, stdout_json, direct, pin)
from bridge_native_supervisor import supervise
from bridge_native_stream import PHYSICAL_CAP

KEY = "ndu-saved-center-bridge-282018-native-v1-once"
RUN_ROOT = "/tmp/ndu-r383-saved-center-bridge-282018-native-v1"
SOURCE_ROOT = "/tmp/ndu-r383-saved-center-bridge-source-282018-v1/runtime"
GIB = 1024**3
MIB = 1048576


def fail(report, stage, error):
    record = dict(stage=stage, error=issue(error))
    if report["first_error"] is None:
        report["first_error"] = record
    else:
        report["secondary_errors"].append(record)


def plain_error(record):
    if record is None:
        return None
    error = record.get("error", record)
    return dict(stage=record.get("stage"), type=error.get("type"),
                message=error.get("message", "")[:2048])


def limits():
    # These are separate per-process limits, not an aggregate cgroup or RSS claim.
    resource.setrlimit(resource.RLIMIT_CPU, (120, 1920))
    resource.setrlimit(resource.RLIMIT_AS, (512*MIB, 3*GIB))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4*MIB, 4*MIB))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    current = os.getpriority(os.PRIO_PROCESS, 0)
    if current < 15:
        os.nice(15-current)
    cpus = sorted(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {cpus[0]})


def inventory_work(root, record, worker):
    """Hash complete final files only after terminal status is observed."""
    folder = root/"work"
    names = sorted(os.listdir(folder))
    need(len(names) <= 550 and all("/" not in n and len(n.encode()) <= 200 for n in names),
         "bounded work artifact inventory")
    rows = record["work_files"] = {}
    for name in names:
        row = rows[name] = {}
        read_exact(folder/name, None, row, cap=4*MIB)
    if worker is None:
        return
    expected = {"WORKER_START.private.json", "WORKER_RESULT.private.json"}
    expected.update("START_"+case+".private.json" for case in ("T0", "T1", "T2"))
    labels = ["INPUT_JOIN"]
    for case in ("T0", "T1", "T2"):
        labels += ["CASE_"+case] + ["LOCAL_INPUT_"+case+"_"+str(i) for i in (1, 2, 3)]
    labels += ["SOURCE_MODEL"]
    need([stream["label"] for stream in worker["streams"]] == labels,
         "all14 complete streams in fixed semantic order")
    total, logical, parts = 0, 0, 0
    for stream in worker["streams"]:
        need(stream["status"] == "COMPLETE", "all planned complete journal streams")
        whole = hashlib.sha256()
        size = 0
        for part in stream["parts"]:
            name = part["name"]
            need(name not in expected and name in rows and part["status"] == "COMPLETE"
                 and part["file_synced"] and part["directory_synced"],
                 "unique fully retained journal segment")
            expected.add(name)
            parts += 1
            need(rows[name]["observed"] == dict(bytes=part["bytes"], sha256=part["sha256"]),
                 "saved segment expected/actual bytes")
            raw = read_exact(folder/name, rows[name]["observed"], {}, cap=4*MIB)
            whole.update(raw)
            size += len(raw)
        need(size == stream["physical_bytes"] == stream["physical_bytes_written"]
             and whole.hexdigest() == stream["physical_sha256"],
             "complete segmented stream physical join")
        total += size
        logical += stream["logical_bytes"]
    need(total <= PHYSICAL_CAP and logical <= 2*GIB and set(names) == expected,
         "complete named artifact menu with no unknown file")
    budget = worker["output_budget"]
    need(budget["logical_bytes"] == logical and budget["physical_bytes"] == total
         and budget["streams_started"] == 14 and budget["parts_started"] == parts,
         "complete logical/physical retention budget and actual part join")
    record.update(complete_streams=len(worker["streams"]), physical_bytes=total,
                  logical_bytes=logical, all_segments_full_byte_joined=True,
                  mathematical_journals_not_reexecuted=True)


def main():
    began = time.monotonic()
    os.umask(0o077)
    report = dict(schema="hepta.raw32.center-bridge.native-owner.v1", key=KEY, status="STARTED",
        first_error=None, secondary_errors=[], directories={}, writes={},
        sources_before={}, sources_after={}, inputs_before={}, inputs_after={},
        worker=None, worker_result=None, candidate_result_accepted=False,
        provider_calls=0, new_model_calls=0, old_norm_or_core_calls=0,
        after_errors=[], original_normal_Q2_collection_complete=False)
    root = None
    source_entries = input_entries = None
    freeze = None
    first = None
    try:
        need(len(sys.argv) == 4 and sys.flags.isolated and sys.flags.no_site
             and sys.dont_write_bytecode, "exact owner -I -S -B invocation")
        limits()
        freeze_raw = read_exact(Path(sys.argv[1]),
            dict(bytes=int(sys.argv[2]), sha256=sys.argv[3]),
            report.setdefault("freeze_before", {}), cap=MIB)
        freeze = unique_json(freeze_raw)
        need(freeze["schema"] == "hepta.raw32.center-bridge.native-run.v1"
             and freeze["request_key"] == KEY and freeze["run_root"] == RUN_ROOT
             and freeze["source_stage"] == SOURCE_ROOT and HERE == Path(SOURCE_ROOT),
             "exact new native identity and path")
        need(1 <= len(freeze["sources"]) <= 48 and 1 <= len(freeze["inputs"]) <= 32
             and all("/" not in n for n in freeze["sources"])
             and all("/" not in n for n in freeze["inputs"]), "bounded fixed inventories")
        need(str(Path(sys.executable).resolve()) == freeze["interpreter"]["path"],
             "one exact observed native interpreter")
        read_exact(Path(sys.executable).resolve(), freeze["interpreter"]["pin"],
                   report.setdefault("interpreter_before", {}))
        available = os.statvfs(Path(RUN_ROOT).parent)
        report["capacity"] = dict(available_bytes=available.f_bavail*available.f_frsize,
            minimum_free_bytes=3*GIB, logical_journal_cap=2*GIB,
            separate_worker_AS_cap=3*GIB, owner_AS_soft_cap=512*MIB,
            no_completion_guarantee_from_resource_limits=True,
            no_aggregate_cgroup_or_RSS_claim=True)
        need(report["capacity"]["available_bytes"] >= 3*GIB, "fixed3GiB retention capacity")
        root = Path(RUN_ROOT)
        mkdir_new(root, report["directories"].setdefault("root", {}))
        for name in ("source", "input_before", "input_after", "source_after", "work"):
            mkdir_new(root/name, report["directories"].setdefault(name, {}))
        write_new(root/"RUN_FREEZE.original.json", freeze_raw,
                  report["writes"].setdefault("freeze", {}), cap=MIB)
        write_json(root/"OWNER_START.json", dict(schema=report["schema"], key=KEY,
                   freeze=pin(freeze_raw), capacity=report["capacity"]),
                   report["writes"].setdefault("start", {}))
        source_entries = {name: dict(path=str(HERE/name), pin=value, cap=MIB)
                          for name, value in freeze["sources"].items()}
        input_entries = freeze["inputs"]
        snapshot(source_entries, report["sources_before"], root/"source")
        snapshot(input_entries, report["inputs_before"], root/"input_before")
        write_json(root/"SOURCES_BEFORE.json", report["sources_before"],
                   report["writes"].setdefault("sources_before", {}))
        write_json(root/"INPUTS_BEFORE.private.json", report["inputs_before"],
                   report["writes"].setdefault("inputs_before", {}))
        argv = [freeze["interpreter"]["path"], "-I", "-S", "-B",
                str(root/"source"/"WORKER.py"), str(root/"RUN_FREEZE.original.json"),
                str(len(freeze_raw)), pin(freeze_raw)["sha256"]]
        report["worker"] = {}
        try:
            supervise(argv, root, report["worker"], began)
        except BaseException as error:
            first = error
            fail(report, "supervision", error)
        if report["worker"].get("terminal_known"):
            read_row = report["worker_result_read"] = {}
            try:
                raw = read_exact(root/"work"/"WORKER_RESULT.private.json", None, read_row, cap=4*MIB)
                result = unique_json(raw)
                report["worker_result"] = dict(pin=pin(raw), schema=result["schema"],
                    status=result["status"], first_error=result["first_error"],
                    cases_started=result.get("cases_started"), cases_returned=result.get("cases_returned"),
                    adapters_started=result.get("adapters_started"),
                    adapters_returned=result.get("adapters_returned"),
                    output_budget=result.get("output_budget"))
                if result["first_error"] is not None and report["first_error"] is None:
                    report["first_error"] = dict(stage="worker", original=result["first_error"],
                                                 error=result["first_error"].get("error", result["first_error"]))
                need(report["worker"]["exit_code"] == 0 and result["status"] == "PASS"
                     and result["first_error"] is None and not result["after_errors"]
                     and not report["worker"]["signals"], "complete worker and resource outcome")
                need(result["schema"] == "hepta.raw32.center-bridge.native-worker.v1"
                     and result["cases_started"] == result["cases_returned"] == 3
                     and result["adapters_started"] == result["adapters_returned"] == 9
                     and result["adapter_rows_returned"] == 465
                     and result["counts"]["integer_sqrt_calls"] == 620
                     and result["scope"]["new_mathematical_source_points"] == 468
                     and result["scope"]["further_LOCAL_final_output_cases_solved"] == 0,
                     "fixed mathematical menu saved result")
                inventory_work(root, report.setdefault("artifact_join", {}), result)
                report["candidate_result_join_passed"] = True
            except BaseException as error:
                if first is None:
                    first = error
                fail(report, "worker acceptance", error)
        else:
            raise RuntimeError("worker terminal identity is unavailable; no replay or live hashing")
    except BaseException as error:
        if first is None:
            first = error
        fail(report, "owner", error)
    finally:
        owned = report["directories"].get("root", {}).get("created") is True
        def after(label, body):
            nonlocal first
            try:
                body()
            except BaseException as error:
                report["after_errors"].append(dict(stage=label, error=issue(error)))
                if first is None:
                    first = error
                fail(report, "after:"+label, error)
        if owned:
            if source_entries is not None:
                after("sources", lambda: snapshot(source_entries, report["sources_after"], root/"source_after"))
                if len(report["sources_before"]) == len(source_entries):
                    after("sources equality", lambda: unchanged(
                        report["sources_before"], report["sources_after"]))
                after("save sources after", lambda: write_json(root/"SOURCES_AFTER.json",
                    report["sources_after"], report["writes"].setdefault("sources_after", {})))
            if input_entries is not None:
                after("inputs", lambda: snapshot(input_entries, report["inputs_after"], root/"input_after"))
                if len(report["inputs_before"]) == len(input_entries):
                    after("inputs equality", lambda: unchanged(report["inputs_before"], report["inputs_after"]))
                after("save inputs after", lambda: write_json(root/"INPUTS_AFTER.private.json",
                    report["inputs_after"], report["writes"].setdefault("inputs_after", {})))
            child = report.get("worker")
            if child is not None and child.get("terminal_known"):
                for label in ("stdout", "stderr"):
                    after(label, lambda label=label: read_exact(
                        Path(child[label]["path"]), None, report.setdefault(label+"_final", {}), cap=4*MIB))
                if "work_files" not in report.get("artifact_join", {}):
                    after("failure artifact inventory", lambda: inventory_work(
                        root, report.setdefault("artifact_join", {}), None))
            elif child is not None:
                report["artifact_scope"] = "TERMINAL_UNKNOWN_NO_LIVE_STREAM_HASH"
        if freeze is not None:
            after("interpreter", lambda: read_exact(Path(sys.executable).resolve(),
                freeze["interpreter"]["pin"], report.setdefault("interpreter_after", {})))
            if "interpreter_before" in report and "interpreter_after" in report:
                after("interpreter equality", lambda: unchanged(
                    {"python": report["interpreter_before"]}, {"python": report["interpreter_after"]}))
            after("freeze", lambda: read_exact(Path(sys.argv[1]),
                dict(bytes=int(sys.argv[2]), sha256=sys.argv[3]),
                report.setdefault("freeze_after", {}), cap=MIB))
        if time.monotonic() > began+1980:
            error = RuntimeError("owner total1980-second wall budget exceeded")
            if first is None:
                first = error
            fail(report, "owner final wall", error)
    report.update(status="PASS" if first is None and report["first_error"] is None
                  and report.get("candidate_result_join_passed") else "FAILED",
                  wall_seconds_text=str(time.monotonic()-began))
    report["candidate_result_accepted"] = report["status"] == "PASS"
    receipt = None
    owned = report["directories"].get("root", {}).get("created") is True
    if owned:
        try:
            receipt = write_json(root/"OWNER_RESULT.private.json", report, {})
        except BaseException as error:
            if first is None:
                first = error
            fail(report, "owner result retention", error)
            report["status"] = "FAILED"
            report["candidate_result_accepted"] = False
            try:
                write_json(root/"OWNER_RETENTION_FAILURE.private.json",
                    dict(schema=report["schema"], status="FAILED", key=KEY,
                         first_error=report["first_error"], secondary_errors=report["secondary_errors"],
                         worker=report["worker"], candidate_result_accepted=False,
                         full_owner_report_retention_failed=True), {})
            except BaseException as secondary:
                fail(report, "owner fallback retention", secondary)
    summary = dict(schema=report["schema"], status=report["status"], key=KEY, result=receipt,
        first_error=plain_error(report["first_error"]),
        secondary_errors=[plain_error(v) for v in report["secondary_errors"][-4:]],
        root_created_this_invocation=owned,
        child_launch_attempts=(report["worker"] or {}).get("launch_attempts", 0),
        child_launches_returned=(report["worker"] or {}).get("launches_returned", 0),
        child_terminal_known=(report["worker"] or {}).get("terminal_known", False),
        child_exit_code=(report["worker"] or {}).get("exit_code"),
        candidate_result_accepted=report["candidate_result_accepted"],
        provider_calls=0, original_science_replayed=False)
    try:
        stdout_json(summary)
    except BaseException as error:
        if first is None:
            first = error
        try:
            os.write(2, ("native owner summary failed: "+type(error).__name__+"\n").encode())
        except BaseException:
            pass
    return 0 if first is None and report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
