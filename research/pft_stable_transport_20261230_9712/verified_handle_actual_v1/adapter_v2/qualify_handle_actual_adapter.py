"""One new eight-group synthetic qualifier; no real Arena, actual input, or old-suite run."""
import argparse
import json
import os
from pathlib import Path
import sys
import time

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
import handle_actual_common as common
import handle_actual_process as process
from handle_actual_contract import REVIEW_FREEZE_SCHEMA


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze", required=True, type=Path)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    os.umask(0o077)
    common.require(args.out.is_absolute(), "absolute exclusive qualification output")
    args.out.mkdir(mode=0o700, parents=False, exist_ok=False)
    start, cpu = time.monotonic(), time.process_time()
    result = {"schema": "hepta.verified-handles.actual-adapter-qualification.v1",
        "status": "running", "source_review_sha256": args.freeze_sha256, "retries": 0,
        "child": {}, "validation_errors": [], "artifacts": [], "actual_private_JSON_parses": 0,
        "real_Arena_API_calls": 0, "NPZ_reads": 0, "model_forwards": 0, "optimizer_calls": 0,
        "old_qualification_suites_rerun": 0}
    files, freeze_record, before, controls = {}, None, {}, None
    try:
        raw = common.read_bytes(args.freeze, common.FILE_CAP, result, "review_freeze_before")
        common.require(common.digest(raw) == args.freeze_sha256, "review freeze identity")
        freeze_record = dict(path=str(args.freeze), **common.identity(raw))
        frozen = common.parse_document(raw, result, "review_freeze", "qualification_metadata")
        common.require(frozen["schema"] == REVIEW_FREEZE_SCHEMA and
            frozen["status"] == "prepared_not_executed" and
            frozen["qualification_entrypoint"] == "qualify_handle_actual_adapter.py" and
            frozen["qualification_plan"] == {"named_cases": 8, "main_children": 1, "small_CLI_children": 2,
                "actual_private_JSON_parses": 0, "real_Arena_API_calls": 0, "old_suites_rerun": 0},
            "fixed new qualification manifest")
        files = frozen["files"]
        common.check_records(files)
        common.require(all(Path(row["path"]).resolve().is_relative_to(BASE) for row in files.values()),
                       "source-only review package paths")
        common.require({str(Path(__file__).resolve()), str(Path(process.__file__).resolve()),
                        str(process.CLEANUP.resolve()), str(BASE / "test_handle_actual_adapter.py")} <=
                       {row["path"] for row in files.values()}, "frozen qualification dependencies")
        before, _, errors = common.scan(files, result, "before")
        result["source_before"], result["source_errors_before"] = before, errors
        common.require(not errors, "source preflight rejected before qualification start")
        cleanup = process.load_cleanup(result)
        command = [sys.executable, "-I", "-B", str(BASE / "test_handle_actual_adapter.py"),
            "--out", str(args.out), "--source-review-sha256", args.freeze_sha256]
        process.child_once(command, args.out, "QUALIFICATION_CHILD", process.QUALIFICATION_LIMITS,
                           cleanup, result["child"])
    except BaseException as error:
        result["validation_errors"].append({"stage": "preflight_or_child",
            "error_type": type(error).__name__, "error": str(error)})
    finally:
        try:
            common.require(bool(files), "source roster was not bound")
            after, _, errors = common.scan(files, result, "after")
            result["source_after"], result["source_errors_after"] = after, errors
            result["source_unchanged"] = bool(not errors and before == after and len(before) == len(files))
        except BaseException as error:
            result["source_unchanged"] = False
            result["validation_errors"].append({"stage": "source_after",
                "error_type": type(error).__name__, "error": str(error)})
        try:
            common.require(freeze_record is not None, "review freeze not bound")
            common.read_record(freeze_record, result, "review_freeze_after")
            result["freeze_unchanged"] = True
        except BaseException as error:
            result["freeze_unchanged"] = False
            result["validation_errors"].append({"stage": "freeze_after",
                "error_type": type(error).__name__, "error": str(error)})
    try:
        raw = common.read_bytes(args.out / "ADAPTER_CONTROLS.json", common.FILE_CAP,
                                result, "new_controls")
        result["controls"] = common.identity(raw)
        controls = common.parse_document(raw, result, "new_controls", "qualification_metadata")
        common.require(controls["schema"] == "hepta.verified-handles.actual-adapter-controls.v1" and
            controls["source_review_sha256"] == args.freeze_sha256 and
            controls["attempted"] == controls["passed"] == 8 and
            len(controls["cases"]) == 8 and all(x["passed"] for x in controls["cases"]),
            "eight new groups passed")
        nested = controls["cli_children"]
        common.require(controls["all_nested_children_terminal"] is True and len(nested) == 2 and
            all(x["child_terminal_received"] and x["child_exit_code"] == 1 and not x["wall_timed_out"]
                for x in nested), "two known negative CLI terminals")
        limits = controls["resource_limits"]
        common.require(limits == {"cpu_affinity": result["child"]["cpu_affinity"],
            "address_space": [536870912, 536870912], "cpu_seconds": [30, 31],
            "file_bytes": [8388608, 8388608]}, "actual qualification resource constraints")
        for key in ("actual_private_JSON_parses", "real_Arena_API_calls", "NPZ_reads",
                    "model_forwards", "optimizer_calls", "old_qualification_suites_rerun", "actual_runs"):
            common.require(controls[key] == 0, "synthetic-only scope")
        common.require(controls["real_wrapper_modules_imported"] == [], "no real wrapper imports")
    except BaseException as error:
        result["validation_errors"].append({"stage": "controls",
            "error_type": type(error).__name__, "error": str(error)})
    if result["child"].get("process_started") and not (
            type(controls) is dict and controls.get("all_nested_children_terminal") is True):
        child = result["child"]
        child["complete_child_cost_available"] = False
        child["whole_child_tree_cpu_seconds"] = None
        child["waited_process_peak_rss_kib"] = None
        child["nested_terminal_set_unknown"] = True
    passed = bool(result["child"].get("normal_success") and result["source_unchanged"] and
                  result["freeze_unchanged"] and not result["validation_errors"])
    result["status"] = "passed" if passed else "failed"
    result["operator_wall_seconds"] = time.monotonic() - start
    result["operator_self_cpu_seconds"] = time.process_time() - cpu
    result["cost_scope"] = "source checks, one qualifier child and two known nested negative CLIs, postchecks; excludes receipt serialization"
    try:
        common.write_artifact(args.out, "ADAPTER_QUALIFICATION_OPERATOR.json",
            json.dumps(result, sort_keys=True, indent=2, allow_nan=False).encode() + b"\n", result)
    except BaseException as error:
        result.update(status="receipt_write_failed", receipt_error_type=type(error).__name__,
                      receipt_error=str(error))
        print(json.dumps({"complete_receipt_fallback": result}, sort_keys=True, allow_nan=False))
        return 1
    print(json.dumps({"status": result["status"], "controls": result.get("controls"),
                      "child": result["child"]}, sort_keys=True, allow_nan=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())

