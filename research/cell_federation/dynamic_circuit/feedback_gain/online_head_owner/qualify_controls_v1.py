"""Execute each newly registered control once, stopping at first unexpected error."""
from pathlib import Path
import time
import traceback

from research.cell_federation.memory_router_adapter.io_bound import (
    MAX_CONTROL, publish_json, read_bounded)
from research.cell_federation.memory_router_adapter.records import decoded, digest, require
from .build_v1 import BuildPin
from .control_accounting_v1 import collect, require_success
from .control_binding_v1 import fence_snapshot, frozen, loaded, record, require_fence
from .control_cases_v1 import actual_four_steps, inconclusive_witness
from .control_pointer_v1 import run_pointer_control
from .control_support_v1 import Control

PROTOCOL_SHA = "9ef7a5a422b62bba17c6fa43a51996df658e39dc9cfbc854afa33902fbb0a0e5"


def error_record(exc, phase):
    return dict(phase=phase, type=type(exc).__name__, message=str(exc),
                traceback="".join(traceback.format_exception(exc)))


def run(args, sources, before):
    started, cpu = time.monotonic_ns(), time.process_time_ns()
    root = Path(args.out)
    require(root.is_absolute() and not root.exists(), "new_control_qualification_output")
    root.mkdir(mode=0o700)
    publish_json(root/"SOURCE_BEFORE.json", before)
    require(before["unchanged"], "control_sources_changed_before_imports")
    publish_json(root/"IMPORT_FENCE_BEFORE.json", require_fence())
    loaded_before = loaded(sources)
    publish_json(root/"LOADED_BEFORE.json", loaded_before)
    protocol_path = Path(__file__).with_name("CONTROL_PROTOCOL_V1.json")
    protocol_raw = read_bounded(protocol_path, 65536)
    require(digest(protocol_raw) == PROTOCOL_SHA, "registered_literal_control_protocol")
    protocol = decoded(protocol_raw)
    pin_raw = read_bounded(Path(args.build_pin), 65536)
    pin = BuildPin(**decoded(pin_raw))
    require(Path(args.compiled_build) == Path(sources["compiled_build"])
            and Path(args.build_pin) == Path(sources["build_pin"])
            and Path(args.risk_source) == Path(sources["risk_source_directory"]),
            "exact_frozen_control_arguments")
    results, errors, attempted = [], [], []
    control = None
    cases = ("W01", "W02", "W03")
    for case in cases:
        began, process_cpu = time.monotonic_ns(), time.process_time_ns()
        attempted.append(case)
        directory = root/case
        try:
            directory.mkdir()
            publish_json(directory/"START.json", dict(case=case, monotonic_ns=began,
                automatic_retry=False, protocol_sha256=PROTOCOL_SHA))
            if case == "W01":
                outcome = run_pointer_control()
            elif case == "W02":
                control = Control(root/"continuing-owner", protocol, args.compiled_build, pin,
                                  sources["risk_input_record"])
                outcome = actual_four_steps(control)
            else:
                require(control is not None, "same_continuing_owner_required")
                outcome = inconclusive_witness(control)
            result = dict(case=case, **outcome,
                case_work_before_result_publication_wall_ns=time.monotonic_ns()-began,
                case_process_cpu_ns_excluding_children=time.process_time_ns()-process_cpu)
            publish_json(directory/"RESULT.json", result)
            results.append(dict(case=case, status="passed", result=record(directory/"RESULT.json")))
        except BaseException as exc:
            failure = error_record(exc, case)
            failure.update(case=case, status="failed",
                case_work_before_failure_publication_wall_ns=time.monotonic_ns()-began,
                case_process_cpu_ns_excluding_children=time.process_time_ns()-process_cpu)
            errors.append(failure)
            try:
                publish_json(directory/"FAILURE.json", failure)
            except BaseException as secondary:
                errors.append(error_record(secondary, case+":failure_publication"))
            break
    accounting = books = control_journal = None
    if control is not None:
        for phase, execute, filename in (
                ("actual_prefix_accounting", lambda:collect(control), "ACCOUNTING.json"),
                ("retain_original_books", control.retain_books, "BOOKS.json"),
                ("seal_control_journal", control.seal_journal, "CONTROL_JOURNAL.json")):
            try:
                value = execute()
                publish_json(root/filename, value)
                if phase == "actual_prefix_accounting":
                    accounting = value
                elif phase == "retain_original_books":
                    books = value
                else:
                    control_journal = value
            except BaseException as exc:
                errors.append(error_record(exc, phase))
        if not errors and len(results) == 3:
            try:
                require_success(accounting, protocol)
            except BaseException as exc:
                errors.append(error_record(exc, "registered_complete_cost_and_publication_gate"))
    after = loaded_after = None
    try:
        after = frozen(sources)
        publish_json(root/"SOURCE_AFTER.json", after)
        require(after["unchanged"] and after["records"] == before["records"],
                "complete_sources_before_after")
    except BaseException as exc:
        errors.append(error_record(exc, "source_after"))
    try:
        loaded_after = loaded(sources)
        publish_json(root/"LOADED_AFTER.json", loaded_after)
    except BaseException as exc:
        errors.append(error_record(exc, "loaded_source_after"))
    try:
        publish_json(root/"IMPORT_FENCE_AFTER.json", fence_snapshot())
        require_fence()
    except BaseException as exc:
        errors.append(error_record(exc, "optional_import_fence_after"))
    passed = (not errors and len(results) == 3 and accounting is not None
              and books is not None and control_journal is not None)
    if errors:
        publish_json(root/"ERRORS.json", errors)
    bindings = {}
    for filename in ("SOURCE_BEFORE.json", "SOURCE_AFTER.json", "LOADED_BEFORE.json",
            "LOADED_AFTER.json", "ACCOUNTING.json", "BOOKS.json", "CONTROL_JOURNAL.json",
            "ERRORS.json", "IMPORT_FENCE_BEFORE.json", "IMPORT_FENCE_AFTER.json"):
        path = root/filename
        if path.is_file():
            bindings[filename] = record(path)
    summary = None
    if accounting is not None:
        summary = {key:accounting[key] for key in (
            "complete_prefix_counts", "unobserved_native_tail", "native_attempt_directories",
            "observed_native_pids", "public_return_path_complete",
            "host_pair_requests", "host_pair_returns", "owner_action_requests",
            "owner_action_returns", "owner_publication_marks", "publication_kinds",
            "actual_state_transition_clock", "actual_current_prefix",
            "current_owner_poisoned", "risk_snapshot_returns", "risk_observation_records",
            "host_gain_row_checks_from_complete_validated_returns",
            "host_partial_validation_work_unknown", "created_risk_trials", "new_ledger_creates",
            "HIA_calls")}
    final = dict(schema="hepta.editable-feedback.owner-controls.v1",
        status="passed" if passed else "failed", protocol_sha256=PROTOCOL_SHA,
        cases=results, attempted=attempted, not_attempted=[case for case in cases if case not in attempted],
        error_count=len(errors), evidence=bindings, accounting_summary=summary,
        setup_completed=control is not None, raw_counts_unknown_when_summary_absent=accounting is None,
        source_unchanged=after is not None and after["unchanged"]
            and after["records"] == before["records"],
        qualification_work_before_terminal_publication_wall_ns=time.monotonic_ns()-started,
        qualification_process_cpu_ns_excluding_children=time.process_time_ns()-cpu,
        cost_scope="partial qualifier before terminal write; outer owned process includes setup/imports/persistence/return",
        original_controls_replayed=0, actual_training_from_user_tasks=False,
        utility_or_reward_proved=False, fixed_point_change_proved=False)
    publish_json(root/"RESULT.json", final)
    print(__import__("json").dumps(dict(status=final["status"], result=record(root/"RESULT.json"),
        cases_returned=len(results), new_model_calls_unknown=accounting is None), sort_keys=True),
        flush=True)
    return 0 if passed else 1
