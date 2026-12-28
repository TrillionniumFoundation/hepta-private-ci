"""One whole qualification child; no retries or native replay in collection."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time
import traceback

HELPER_SHA = "e9fde91a1b129cf45d5f24b7202ef7c8c9f089fc82711bc2e080cb7bec611a75"


def main():
    started, cpu = time.monotonic_ns(), time.process_time_ns()
    if sys.flags.optimize != 0:
        raise ValueError("nonoptimized_outer_required")
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--plan-sha256", required=True)
    args = parser.parse_args()
    repository = Path(__file__).absolute().parents[5]
    sys.path.insert(0, str(repository))
    from research.cell_federation.dynamic_circuit.feedback_gain.online_head_owner.control_binding_v1 import (
        frozen, manifest, record, require)
    require(args.plan.is_absolute() and record(args.plan)["sha256"] == args.plan_sha256,
            "exact_outer_control_plan")
    plan_raw = args.plan.read_bytes()
    require(hashlib.sha256(plan_raw).hexdigest() == args.plan_sha256, "plan_parse_same_bytes")
    plan = json.loads(plan_raw)
    require(plan["schema"] == "hepta.editable-feedback.control-invocation.v1"
            and plan["repository"] == str(repository), "control_outer_scope")
    output = Path(plan["output"])
    require(output.is_absolute() and not output.exists(), "new_control_outer_output")
    helper_path = Path(__file__).with_name("natural_compile_execution_v1.py")
    require(record(helper_path)["sha256"] == HELPER_SHA, "natural_owned_outer_helper")
    spec = importlib.util.spec_from_file_location("editable_control_natural_execution", helper_path)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    output.mkdir(mode=0o700)
    before = after = command = result = actual_host = sources = None
    errors = []
    qualification_dispatch_entered = False
    phase = "manifest"
    try:
        sources = manifest(plan["sources"], plan["sources_sha256"])
        require(plan["argv"] == ["/opt/homebrew/bin/python3", "-B",
            str(Path(__file__).with_name("control_entry_v1.py")),
            "--sources", plan["sources"], "--sources-sha256", plan["sources_sha256"],
            "--compiled-build", sources["compiled_build"], "--build-pin", sources["build_pin"],
            "--risk-source", sources["risk_source_directory"], "--out", str(output/"qualification")]
            and plan["cwd"] == str(repository)
            and plan["environment"] == {"PYTHONOPTIMIZE":"0", "PYTHONDONTWRITEBYTECODE":"1"},
            "exact_single_qualification_invocation")
        phase = "before"
        before = frozen(sources)
        helper.write_json_new(output/"SOURCE_BEFORE.json", before)
        require(before["unchanged"], "all_sources_unchanged_before_child")
        guard_path = Path(__file__).with_name("host_natural_guard_v1.py")
        guard_spec = importlib.util.spec_from_file_location("editable_control_host_guard", guard_path)
        guard = importlib.util.module_from_spec(guard_spec)
        guard_spec.loader.exec_module(guard)
        command_text = ("exec /opt/homebrew/bin/python3 -B "+str(Path(__file__).absolute())
            +" --plan "+str(args.plan)+" --plan-sha256 "+args.plan_sha256)
        phase = "actual_host"
        actual_host = guard.verify(output, command_text, plan["environment"], helper)
        phase = "owned_qualification"
        qualification_dispatch_entered = True
        command = helper.run_owned(plan["argv"], plan["cwd"], plan["environment"],
                                   output/"qualification-command", 900)
        phase = "qualification_return"
        result_path = output/"qualification"/"RESULT.json"
        result_binding = record(result_path)
        result = json.loads(helper.checked_file(result_path, result_binding))
        require(command["terminal_confirmed"] and command["terminal_receipt_saved"]
                and command["exit_code"] == 0 and not command["timed_out"]
                and not command["infrastructure_errors"], "actual_whole_qualification_failed")
        require(result["schema"] == "hepta.editable-feedback.owner-controls.v1"
                and result["status"] == "passed" and result["error_count"] == 0
                and result["not_attempted"] == []
                and [row["case"] for row in result["cases"]] == ["W01", "W02", "W03"]
                and result["source_unchanged"] is True, "actual_complete_control_result")
        lines = helper.checked_file(output/"qualification-command"/"stdout.log",
                                    command["stdout"]).splitlines()
        require(len(lines) == 1, "one_actual_qualification_acknowledgement")
        acknowledgement = json.loads(lines[0])
        require(acknowledgement["status"] == "passed"
                and acknowledgement["result"] == result_binding
                and acknowledgement["cases_returned"] == 3
                and acknowledgement["new_model_calls_unknown"] is False,
                "actual_qualification_terminal_acknowledgement")
    except BaseException as exc:
        errors.append(dict(phase=phase, type=type(exc).__name__, message=str(exc),
                           traceback="".join(traceback.format_exception(exc))))
    finally:
        if sources is not None:
            try:
                after = frozen(sources)
                helper.write_json_new(output/"SOURCE_AFTER.json", after)
                require(before is not None and after["unchanged"]
                        and after["records"] == before["records"], "outer_complete_source_after")
            except BaseException as exc:
                errors.append(dict(phase="outer_source_after", type=type(exc).__name__,
                    message=str(exc), traceback="".join(traceback.format_exception(exc))))
    summary = None if result is None else result.get("accounting_summary")
    model_unknown = qualification_dispatch_entered and (
        summary is None or summary.get("unobserved_native_tail") is None)
    report = dict(schema="hepta.editable-feedback.control-outer.v1",
        status="passed" if not errors else "failed",
        plan_path=str(args.plan), plan_sha256=args.plan_sha256,
        qualification_dispatch_entered=qualification_dispatch_entered,
        actual_host=actual_host, owned_qualification=command,
        qualification_result=record(output/"qualification"/"RESULT.json")
            if (output/"qualification"/"RESULT.json").is_file() else None,
        qualifier_status=None if result is None else result.get("status"),
        accounting_summary=summary, model_call_total_unknown=model_unknown,
        no_qualification_entered_model_calls=0 if not qualification_dispatch_entered else None,
        errors=errors, source_unchanged=before is not None and after is not None
            and after["unchanged"] and before["records"] == after["records"],
        outer_work_before_terminal_publication_wall_ns=time.monotonic_ns()-started,
        outer_process_cpu_ns_excluding_children=time.process_time_ns()-cpu,
        whole_owned_scope="complete qualifier including imports/setup/locks/actions/capture/retain_books/seal/result publication and actual return",
        nested_costs_are_not_added=True, original_model_or_control_replays=0)
    helper.write_json_new(output/"FINISH.json", report)
    print(json.dumps(dict(status=report["status"], receipt=record(output/"FINISH.json"),
        model_call_total_unknown=model_unknown, actual_original_replays=0), sort_keys=True),
        flush=True)
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
