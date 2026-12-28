"""One prospective ridge-to-owner bridge; first unexpected failure is terminal."""
from pathlib import Path
import time
import traceback

from research.cell_federation.memory_router_adapter.io_bound import (
    MAX_CONTROL, publish_json, read_bounded)
from research.cell_federation.memory_router_adapter.records import decoded, digest, require
from ..online_head_owner.build_v1 import BuildPin as OwnerPin
from ..ridge_producer_v1.build_v1 import BuildPin as ProducerPin
from .accounting_v1 import collect, require_success
from .binding_v1 import PROTOCOL_SHA, fence_snapshot, frozen, loaded, record, require_fence
from .case_v1 import run_case
from .support_v1 import BridgeControl


def error_record(error, phase):
    return dict(phase=phase, type=type(error).__name__, message=str(error),
                traceback="".join(traceback.format_exception(error)))


def run(args, sources, before):
    started, cpu = time.monotonic_ns(), time.process_time_ns()
    root = Path(args.out)
    require(root.is_absolute() and not root.exists(), "new_bridge_qualification_output")
    root.mkdir(mode=0o700)
    publish_json(root/"SOURCE_BEFORE.json", before)
    require(before["unchanged"], "bridge_source_before_imports")
    publish_json(root/"IMPORT_FENCE_BEFORE.json", require_fence())
    publish_json(root/"LOADED_BEFORE.json", loaded(sources))
    protocol_raw = read_bounded(Path(__file__).with_name("PROTOCOL_V2.json"), 65536)
    require(digest(protocol_raw) == PROTOCOL_SHA, "registered_one_bridge_protocol")
    protocol = decoded(protocol_raw)
    owner_pin = OwnerPin(**decoded(read_bounded(Path(args.owner_pin), 65536)))
    producer_pin = ProducerPin(**decoded(read_bounded(Path(args.producer_pin), 65536)))
    require(all(Path(getattr(args, name)) == Path(sources[name]) for name in
                ("owner_build_path", "owner_pin", "producer_build_path", "producer_pin"))
        and Path(args.risk_source) == Path(sources["risk_source_directory"]),
        "exact_frozen_bridge_arguments")
    results, errors, control = [], [], None
    began, process_cpu = time.monotonic_ns(), time.process_time_ns()
    directory = root/"B01"
    directory.mkdir()
    publish_json(directory/"START.json", dict(case="B01", monotonic_ns=began,
        automatic_retry=False, protocol_sha256=PROTOCOL_SHA))
    try:
        control = BridgeControl(root/"continuing-owner", protocol, args.owner_build_path,
            owner_pin, args.producer_build_path, producer_pin, sources["risk_input_record"])
        outcome = run_case(control)
        result = dict(case="B01", **outcome,
            case_work_before_result_publication_wall_ns=time.monotonic_ns()-began,
            case_process_cpu_ns_excluding_children=time.process_time_ns()-process_cpu)
        publish_json(directory/"RESULT.json", result)
        results.append(dict(case="B01", status="passed", result=record(directory/"RESULT.json")))
    except BaseException as error:
        failure = error_record(error, "B01")
        failure.update(case="B01", status="failed",
            case_work_before_failure_publication_wall_ns=time.monotonic_ns()-began,
            case_process_cpu_ns_excluding_children=time.process_time_ns()-process_cpu)
        errors.append(failure)
        for phase, execute in (
                ("retain_original_failure", lambda:publish_json(directory/"FAILURE.json", failure)),
                ("capture_actual_failed_state", lambda:control.capture("failed")
                    if control is not None else None)):
            try:
                execute()
            except BaseException as secondary:
                errors.append(error_record(secondary, phase))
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
            except BaseException as error:
                errors.append(error_record(error, phase))
        if not errors and len(results) == 1:
            try:
                require_success(accounting, protocol)
            except BaseException as error:
                errors.append(error_record(error, "complete_registered_budget_and_state_gate"))
    after = None
    try:
        after = frozen(sources)
        publish_json(root/"SOURCE_AFTER.json", after)
        require(after["unchanged"] and after["records"] == before["records"],
                "complete_bridge_sources_before_after")
    except BaseException as error:
        errors.append(error_record(error, "source_after"))
    try:
        publish_json(root/"LOADED_AFTER.json", loaded(sources))
    except BaseException as error:
        errors.append(error_record(error, "loaded_source_after"))
    try:
        publish_json(root/"IMPORT_FENCE_AFTER.json", fence_snapshot())
        require_fence()
    except BaseException as error:
        errors.append(error_record(error, "optional_import_fence_after"))
    passed = (not errors and len(results) == 1 and accounting is not None
              and books is not None and control_journal is not None)
    if errors:
        publish_json(root/"ERRORS.json", errors)
    bindings = {}
    for filename in ("SOURCE_BEFORE.json", "SOURCE_AFTER.json", "LOADED_BEFORE.json",
            "LOADED_AFTER.json", "ACCOUNTING.json", "BOOKS.json", "CONTROL_JOURNAL.json",
            "ERRORS.json", "IMPORT_FENCE_BEFORE.json", "IMPORT_FENCE_AFTER.json"):
        if (root/filename).is_file():
            bindings[filename] = record(root/filename)
    summary = None if accounting is None else {
        key:value for key,value in accounting.items() if key not in ("owner", "producer")}
    final = dict(schema="hepta.ridge-feedback.bridge-result.v1",
        status="passed" if passed else "failed", protocol_sha256=PROTOCOL_SHA,
        cases=results, attempted=["B01"], not_attempted=[], error_count=len(errors),
        evidence=bindings, accounting_summary=summary, setup_completed=control is not None,
        raw_counts_unknown_when_summary_absent=accounting is None,
        source_unchanged=after is not None and after["unchanged"]
            and after["records"] == before["records"],
        qualification_work_before_terminal_publication_wall_ns=time.monotonic_ns()-started,
        qualification_process_cpu_ns_excluding_children=time.process_time_ns()-cpu,
        cost_scope="partial qualifier before terminal write; outer exact owned process includes setup/imports/persistence/return",
        original_controls_replayed=0, actual_training_from_user_tasks=False,
        utility_or_reward_proved=False, two_transition_convergence_proved=False)
    publish_json(root/"RESULT.json", final)
    print(__import__("json").dumps(dict(status=final["status"], result=record(root/"RESULT.json"),
        cases_returned=len(results), new_model_calls_unknown=accounting is None), sort_keys=True),
        flush=True)
    return 0 if passed else 1
