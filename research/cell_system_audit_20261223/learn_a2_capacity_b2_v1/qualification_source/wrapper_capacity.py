#!/usr/bin/env python3
"""Root-bound single B2 capacity qualification. This wrapper never builds or retries."""
import argparse
import json
import pathlib
import runpy
import sys
import time
import traceback
import capacity_common as c

RUNNERS = pathlib.Path("/home/alex/work/cell-fcf2-learn-a2-capacity-b2-runners-20261223-v1")
GO_PATH = c.NEW_EVIDENCE / "ROOT_CAPACITY_QUALIFICATION_GO_B2.json"


def main():
    original_start = time.monotonic_ns()
    expiry_ms = time.time_ns() // 1_000_000 + c.BUDGET_NS // 1_000_000
    boot = pathlib.Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    namespace = str(pathlib.Path("/proc/self/ns/time").readlink())
    parser = argparse.ArgumentParser()
    parser.add_argument("--go-sha256", required=True)
    args = parser.parse_args()
    C = runpy.run_path(str(RUNNERS / "common_b2.py"))
    before = C["guards"]()
    C["require_tools"]()
    qualification_sha = c.qualification_guard()
    plan = c.pin(c.HERE / "EXECUTION_PLAN_QUALIFICATION_B2.json")
    build_path = c.NEW_EVIDENCE / "BUILD_RESULT_B2.json"
    build_raw = c.read(build_path)
    build = json.loads(build_raw)
    c.require(build["status"] == "SUCCEEDED" and build["returncode"] == 0
              and build["source_manifest_sha256"] == c.NEW_SOURCE
              and build["runner_manifest_sha256"] == C["runner_guard"]()
              and build["product_head"] == c.HEAD, "one successful original new build")
    binary = {k: build["binary"][k] for k in ("path", "bytes", "sha256")}
    source_lineage = c.lineage(binary)
    c.guard_tree(c.CORE, "SOURCE_MANIFEST_B2.json", c.CORE_SHA)
    c.require(c.pin(GO_PATH)["sha256"] == args.go_sha256, "actual externally granted exact GO")
    go = C["root_go"]("ROOT_CAPACITY_QUALIFICATION_GO_B2.json", "capacity_qualification", {
        "qualification_manifest_sha256": qualification_sha,
        "execution_plan_sha256": plan["sha256"],
        "core_manifest_sha256": c.CORE_SHA,
        "build_result_sha256": c.sha(build_raw), "binary_sha256": binary["sha256"],
        "parent_qualification_sha256": c.OLD_QUAL,
    })
    c.require(go["automatic_retries"] == 0 and go["actual_child_roster"] == 6
              and go["successful_reader_calls"] == 17 and go["native_calls"] == 0
              and go["official_data_rows"] == 0 and go["original_budget_ns"] == c.BUDGET_NS
              and go["logical_output_limit_bytes"] == c.QUAL_CAP,
              "finite capacity roster and resources explicitly authorized")
    limits = c.cgroup_limits()
    output = c.NEW_EVIDENCE / "capacity-qualification-b2"
    transport = pathlib.Path("/home/alex/work/a2b2q")
    c.require(not output.exists() and not transport.exists(), "new original roots; never retry")
    command_input = {
        "schema": "hepta.research.har.a2-capacity-input.b2",
        "source_manifest_sha256": c.NEW_SOURCE, "core_manifest_sha256": c.CORE_SHA,
        "qualification_manifest_sha256": qualification_sha, "binary": binary,
        "build_result": c.pin(build_path), "root_go": c.pin(GO_PATH),
        "original_started_ns": original_start,
        "original_deadline_ns": original_start + c.BUDGET_NS,
        "original_expiry_unix_ms": expiry_ms, "output": str(output), "transport": str(transport),
    }
    c.require(time.monotonic_ns() < command_input["original_deadline_ns"],
              "original budget includes wrapper admission and source/binary reads")
    input_pin = c.write(c.NEW_EVIDENCE / "CAPACITY_QUALIFICATION_INPUT_B2.json", command_input)
    command = ["/usr/bin/python3", "-B", str(c.HERE / "qualify_capacity.py"),
               "--input", input_pin["path"], "--input-sha256", input_pin["sha256"]]
    returned = C["run"]("CAPACITY_QUALIFICATION_B2", command, cwd=c.HERE)
    after = result = terminal = wrapper_after = None
    error = None
    try:
        after = C["guards"]()
        c.require(c.qualification_guard() == qualification_sha
                  and c.lineage(binary) == source_lineage, "original full source/binary lineage after execution")
        c.guard_tree(c.CORE, "SOURCE_MANIFEST_B2.json", c.CORE_SHA)
        result = c.load(output / "RESULT.json")
        terminal = c.load(output / "TERMINAL_DEADLINE_GATE.json")
        c.require(returned["returncode"] == 0 and result["status"] == terminal["status"] == "PASS",
                  "original child and both terminal result gates passed")
        expected = {"actual_a2_child_attempts": 6, "actual_successful_invocations": 2,
                    "actual_expected_refusals": 4, "actual_reader_calls": 17,
                    "actual_native_calls": 0, "unknown_reader_upper": 0,
                    "original_v9_qualification_reexecuted": False, "official_data_rows": 0,
                    "python_capacity_status": "PASS", "python_capacity_actual_cases": 6}
        c.require(all(result[k] == v for k, v in expected.items()), "original fixed actual outcome counts")
        c.require(result["source_lineage"] == source_lineage
                  and result["active_or_unknown_process"] is None and result["unverified_phase"] is None,
                  "no unknown original work and same independently checked lineage")
        c.require(result["python_capacity_function_calls"] ==
                  {"runtime_measure.retained": 4, "cost_ledger.audit": 7},
                  "eleven actual Python production calls; no old20/gross2")
        wrapper_after = time.monotonic_ns()
        c.require(result["original_started_ns"] == terminal["original_started_ns"] == original_start
                  and result["original_deadline_ns"] == terminal["original_deadline_ns"] ==
                      command_input["original_deadline_ns"]
                  and original_start <= result["actual_end_ns"] <= terminal["after_result_write_ns"]
                  <= wrapper_after < command_input["original_deadline_ns"]
                  and c.tree_size(output) < c.QUAL_CAP,
                  "original full180s covers artifact checking, no postprocessing renewal")
    except BaseException:
        error = traceback.format_exc()
    wrapper_result = {
        "schema": "hepta.research.har.a2-capacity-wrapper.b2",
        "status": "PASS" if error is None else "FAIL", "error": error,
        "source_manifest_sha256": c.NEW_SOURCE, "binary_sha256": binary["sha256"],
        "core_manifest_sha256": c.CORE_SHA, "qualification_manifest_sha256": qualification_sha,
        "runner_manifest_sha256": C["runner_guard"](), "build_result_sha256": c.sha(build_raw),
        "source_lineage": source_lineage, "parent_qualification": source_lineage["parent_qualification"],
        "source_before": before, "source_after": after, "actual_cgroup_limits": limits,
        "original_child": returned, "original_result": result,
        "original_terminal_deadline_gate": terminal, "wrapper_after_all_verification_ns": wrapper_after,
        "input": input_pin, "root_go": c.pin(GO_PATH), "model_reexecution_by_wrapper": 0,
        "automatic_retries": 0, "official_data_rows": 0,
    }
    out = c.NEW_EVIDENCE / "CAPACITY_QUALIFICATION_WRAPPER_RESULT_B2.json"
    c.write(out, wrapper_result)
    actual_end = time.monotonic_ns()
    observed = {
        "schema": "hepta.research.har.a2-capacity-observed-interval.b2",
        "original_monotonic_start_ns": original_start, "actual_monotonic_end_ns": actual_end,
        "observed_elapsed_ns": actual_end - original_start,
        "clock_id": "CLOCK_MONOTONIC|" + boot + "|" + namespace,
        "scope": "original admission, actual finite work, source checks and wrapper RESULT retention",
        "within_original_deadline_after_result": actual_end < command_input["original_deadline_ns"],
        "status": "PASS" if error is None and actual_end < command_input["original_deadline_ns"] else "FAIL",
        "bootstrap_before_main_included": False, "final_interval_receipt_write_included": False,
        "full_historical_total_active_ns": None, "physical_bytes_written": None,
        "is_nested_with_original_child_interval": True, "do_not_add_nested_timers": True,
    }
    c.write(c.NEW_EVIDENCE / "CAPACITY_OBSERVED_INTERVAL_B2.json", observed)
    print(json.dumps({"wrapper": c.pin(out), "status": observed["status"]}), flush=True)
    c.require(error is None and observed["status"] == "PASS",
              "new finite qualification failed; originals retained, no automatic retry")


if __name__ == "__main__":
    main()
