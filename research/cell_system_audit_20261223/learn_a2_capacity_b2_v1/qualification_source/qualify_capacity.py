#!/usr/bin/env python3
"""One new B2 finite capacity qualification; no old roster or formal data execution."""
import argparse
import importlib
import json
import pathlib
import resource
import sys
import time
import traceback
import capacity_common as c


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--input-sha256", required=True)
    args = parser.parse_args()
    root = None
    run = None
    python_result = None
    source_lineage = None
    initial = None
    result = None
    error = None
    try:
        raw = c.read(args.input)
        c.require(c.sha(raw) == args.input_sha256, "original wrapper input bytes")
        command = json.loads(raw)
        c.require(command["schema"] == "hepta.research.har.a2-capacity-input.b2"
                  and command["source_manifest_sha256"] == c.NEW_SOURCE
                  and command["core_manifest_sha256"] == c.CORE_SHA,
                  "exact B2 input contract")
        started, deadline = command["original_started_ns"], command["original_deadline_ns"]
        c.require(type(started) is int and type(deadline) is int
                  and deadline - started == c.BUDGET_NS
                  and started <= time.monotonic_ns() < deadline,
                  "same original whole-wrapper180s, not a renewed child budget")
        root = c.checked_path(command["output"])
        c.require(root == c.NEW_EVIDENCE / "capacity-qualification-b2", "fixed new output")
        c.mkdir(root)
        c.write(root / "RUN_BEGIN.json", command)
        initial = c.qualification_guard()
        c.require(initial == command["qualification_manifest_sha256"], "original runner closure")
        limits = c.cgroup_limits()
        core = c.guard_tree(c.CORE, "SOURCE_MANIFEST_B2.json", c.CORE_SHA)
        source_lineage = c.lineage(command["binary"])
        c.write(root / "SOURCE_LINEAGE_BEFORE.json", source_lineage)
        c.require(time.monotonic_ns() < deadline, "remaining original budget before first finite case")
        module = importlib.import_module("python_capacity_cases")
        c.require(pathlib.Path(module.__file__) == c.HERE / "python_capacity_cases.py",
                  "actual frozen Python capacity helper")
        python_result = module.run_python_capacity_cases(root / "python-capacity", c.CORE)
        c.require(python_result["status"] == "PASS" and python_result["case_count"] == 6
                  and python_result["actual_function_calls"] == {
                      "runtime_measure.retained": 4, "cost_ledger.audit": 7}
                  and python_result["Reader_or_native_dispatches"] == 0
                  and python_result["formal_payload_reads"] == 0, "new finite Python cap boundary scope")
        c.require(time.monotonic_ns() < deadline and c.tree_size(root) < c.QUAL_CAP,
                  "same total budget after Python cases, before any A2")
        actual = importlib.import_module("capacity_run")
        c.require(pathlib.Path(actual.__file__) == c.HERE / "capacity_run.py",
                  "actual fixed six-process implementation")
        run = actual.CapacityRun(root, command["binary"], source_lineage, started, deadline,
                                 command["original_expiry_unix_ms"], command["transport"])
        actual_facts = run.run()
        c.require(c.lineage(command["binary"]) == source_lineage
                  and c.qualification_guard() == initial, "all old/new originals unchanged after six calls")
        c.guard_tree(c.CORE, "SOURCE_MANIFEST_B2.json", c.CORE_SHA)
        c.write(root / "SOURCE_LINEAGE_AFTER.json", source_lineage)
        logical = c.tree_size(root)
        c.require(logical < c.QUAL_CAP, "one total4GiB logical retained qualification bound")
        c.require(time.monotonic_ns() < deadline, "original deadline includes retained artifact checking")
        result = {
            "schema": "hepta.research.har.a2-capacity-result.b2", "status": "PASS", **actual_facts,
            "python_capacity_status": python_result["status"],
            "python_capacity_original_result": c.pin(root / "python-capacity/RESULT.json"),
            "python_capacity_original_calls": python_result["production_calls"],
            "python_capacity_function_calls": python_result["actual_function_calls"],
            "python_capacity_actual_cases": 6,
            "logical_output_bytes_before_result": logical, "logical_output_cap": c.QUAL_CAP,
            "sparse_padding_logical_bytes": 3623878659,
            "actual_cgroup_limits": limits, "source_lineage": source_lineage,
            "core_source_members": len(core["files"]), "qualification_manifest_sha256": initial,
            "original_started_ns": started, "original_deadline_ns": deadline,
            "actual_end_ns": time.monotonic_ns(), "active_or_unknown_process": None,
            "unverified_phase": None, "automatic_retries": 0,
            "production_budgets": {"per_unit_output": c.CAP, "active_ns": 1_200_000_000_000,
                                   "rss_bytes": 2 * 1024**3, "entry_limit": 131072},
            "qualification_only": True, "production_study_executions": 0,
        }
    except BaseException:
        error = traceback.format_exc()
        if root is not None and root.exists():
            result = {
                "schema": "hepta.research.har.a2-capacity-result.b2", "status": "FAIL",
                "error": error, "source_lineage": source_lineage,
                "python_capacity_completed": python_result,
                "actual_a2_process_starts": 0 if run is None else run.process_starts,
                "checked_original_a2_results": [] if run is None else run.rows,
                "confirmed_reader_calls": 0 if run is None else run.confirmed,
                "unverified_phase": None if run is None else run.unverified,
                "active_or_unknown_process": None if run is None else run.active,
                "actual_native_calls": 0, "official_data_rows": 0,
                "originals_retained": True, "automatic_retries": 0,
                "original_v9_qualification_reexecuted": False,
                "actual_end_ns": time.monotonic_ns(),
            }
    if root is not None and result is not None:
        c.write(root / "RESULT.json", result)
        observed = time.monotonic_ns()
        gate = {
            "schema": "hepta.research.har.a2-capacity-terminal.b2",
            "status": "PASS" if result["status"] == "PASS"
                      and observed < command["original_deadline_ns"]
                      and c.tree_size(root) < c.QUAL_CAP else "FAIL",
            "original_started_ns": command["original_started_ns"],
            "original_deadline_ns": command["original_deadline_ns"],
            "after_result_write_ns": observed, "original_result_status": result["status"],
            "reader_reexecutions": 0, "final_interval_receipt_write_included": False,
        }
        c.write(root / "TERMINAL_DEADLINE_GATE.json", gate)
        print(json.dumps({"result": c.pin(root / "RESULT.json"), "terminal": gate}), flush=True)
        c.require(result["status"] == gate["status"] == "PASS",
                  "new finite qualification failed; preserve originals, no retry")
    else:
        print(error, file=sys.stderr, flush=True)
        raise RuntimeError("pre-dispatch qualification admission failed; no restart")


if __name__ == "__main__":
    main()
