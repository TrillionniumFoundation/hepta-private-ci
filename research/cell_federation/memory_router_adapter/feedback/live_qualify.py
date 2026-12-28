"""Run the four frozen real-feedback cases once, retaining every partial prefix."""
import argparse
from pathlib import Path
import sys
import time
import traceback

from .live_binding import (PROTOCOL_SHA, frozen, load_manifest, loaded_sources,
                           plan, risk_input)
from ..io_bound import MAX_CONTROL, publish_json, read_bounded
from ..records import digest, require

CASE_IDS = ("L01", "L02", "L03", "L04")


def failure(error, phase):
    return dict(phase=phase, type=type(error).__name__, error=str(error),
        traceback="".join(traceback.format_exception(error))[:16384])


def case_once(out, case, compiled, risk, global_work, control_type, operation, checker, progress):
    directory = out/case["id"]
    control = cost = summary = actual = None
    errors = []
    began, cpu = time.monotonic_ns(), time.process_time_ns()
    try:
        control = control_type(directory, case, compiled, risk, global_work)
        control.prepare()
        summary = operation(control)
    except BaseException as error:
        errors.append(failure(error, "prepare_or_registered_case"))
    progress["completion_unknown"] = progress["completion_unknown"] or bool(
        control is not None and control.unresolved_threads)
    if control is not None:
        try:
            cost = control.finish()
        except BaseException as error:
            errors.append(failure(error, "retain_actual_prefixes"))
    if not errors:
        try:
            actual = checker(case, cost, risk)
        except BaseException as error:
            errors.append(failure(error, "registered_accounting_gate"))
    unknown_threads = bool(control is not None and control.unresolved_threads)
    progress["completion_unknown"] = progress["completion_unknown"] or unknown_threads
    cost_binding = None
    if cost is not None:
        name = "COST_AND_FINAL_UNKNOWN.json" if cost["completion_unknown"] else "COST_AND_FINAL.json"
        try:
            raw = read_bounded(directory/name, MAX_CONTROL)
            cost_binding = dict(path=str(directory/name), bytes=len(raw), sha256=digest(raw))
        except BaseException as error:
            errors.append(failure(error, "retained_cost_file_binding"))
    counters = None if cost is None else cost.get("counters")
    row = dict(case=case["id"], passed=not errors and actual is not None,
        summary=summary, actual=actual, errors=errors, original_cost=cost_binding,
        observed_function_counters=counters, completion_unknown=unknown_threads,
        actual_unobserved_calls=(None if cost is None or cost.get("completion_unknown")
            or cost.get("actual_readout_accounting") is None else
            cost["actual_readout_accounting"]["actual_unobserved_calls"]),
        tail_scope="function counters are distinct from exact owned PID and API journal prefixes",
        wall_ns=time.monotonic_ns()-began, own_cpu_ns=time.process_time_ns()-cpu,
        no_success_retry=True)
    publish_json(out/(case["id"]+".json"), row)
    return row, unknown_threads


def main():
    parser = argparse.ArgumentParser()
    for name in ("out", "sources", "sources-sha256", "compiled-build", "risk-source"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    repository, out = Path(__file__).resolve().parents[4], Path(args.out)
    require(out.is_absolute() and sys.flags.optimize == 0, "live_feedback_output_and_guards")
    out.mkdir(mode=0o700)
    started, cpu = time.monotonic_ns(), time.process_time_ns()
    manifest = before = after = declared = risk = None
    loaded_before = loaded_after = global_work = global_counts = actual = None
    rows, errors, attempted = [], [], []
    progress = dict(completion_unknown=False)
    try:
        manifest = load_manifest(args.sources, args.sources_sha256)
        declared, risk = plan(), risk_input()
        before = frozen(repository, manifest, args.compiled_build, args.risk_source)
        sys.path.insert(0, args.risk_source)
        from .live_control import GlobalWork, LiveControl
        from .live_cases import L01, L02, L03
        from .live_threads import L04
        from .live_checks import check_case, check_suite
        loaded_before = loaded_sources(repository, manifest, args.risk_source)
        require(tuple(case["id"] for case in declared["cases"]) == CASE_IDS,
                "live_feedback_frozen_case_sequence")
        publish_json(out/"START.json", dict(source_manifest_sha256=args.sources_sha256,
            source_before=before, loaded_before=loaded_before, protocol_sha256=PROTOCOL_SHA,
            original_source_manifest=manifest["original_source_manifest"],
            maximum_actual_work=declared["maximum_actual_work"],
            actual_memory_backend="original Rust raw_predict_q12",
            actual_cell_backend="host exact_integer_step; two sequential pairs per successful batch",
            original_kernel_or_query_replay=False, automatic_retry=False))
        global_work = GlobalWork()
        functions = dict(zip(CASE_IDS, (L01, L02, L03, L04), strict=True))
        for case in declared["cases"]:
            attempted.append(case["id"])
            row, unresolved = case_once(out, case, args.compiled_build, risk,
                global_work, LiveControl, functions[case["id"]], check_case, progress)
            rows.append(row)
            if not row["passed"] or unresolved:
                break
        if not progress["completion_unknown"]:
            global_counts = global_work.snapshot()
        if len(rows) == 4 and all(row["passed"] for row in rows) and not progress["completion_unknown"]:
            actual = check_suite(rows, global_counts)
    except BaseException as error:
        errors.append(failure(error, "qualification"))
    if manifest is not None:
        try:
            after = frozen(repository, manifest, args.compiled_build, args.risk_source)
            require(before is not None and before == after, "live_feedback_source_after_changed")
            if loaded_before is not None:
                loaded_after = loaded_sources(repository, manifest, args.risk_source)
        except BaseException as error:
            errors.append(failure(error, "source_after"))
    passed = (not errors and actual is not None and len(rows) == 4
              and all(row["passed"] for row in rows) and not progress["completion_unknown"])
    result = dict(schema="hepta.memory-feedback.live-qualification.v1",
        status="passed" if passed else "failed", source_manifest_sha256=args.sources_sha256,
        protocol_sha256=PROTOCOL_SHA, source_before=before, source_after=after,
        loaded_before=loaded_before, loaded_after=loaded_after,
        cases=rows, attempted_cases=attempted,
        not_attempted=[name for name in CASE_IDS if name not in attempted], errors=errors,
        actual=actual, global_actual_function_entries=global_counts,
        completion_unknown=progress["completion_unknown"], unknown_actual_tail=None if not passed else False,
        wall_ns=time.monotonic_ns()-started, own_cpu_ns=time.process_time_ns()-cpu,
        cost_scope="after interpreter/module imports; outer owns full exact-PID cost",
        actual_memory_backend="frozen Rust binary", actual_cell_backend="host exact_integer_step",
        model_calls_are_not_training_updates=True, hia_calls=0, ordinary_execute_calls=0,
        new_statistical_reservations=0, new_ledger_creates=0,
        original_kernel_status="passed", original_query_status="passed",
        original_first_suite_status="failed", original_kernel_or_query_replay=False,
        feedback_owner_present=True, semantic_utility_measured=False,
        automatic_retry=False, horizons_extended=False, thresholds_changed=False,
        unfinished_authority_or_owner_reset=False)
    publish_json(out/"RESULT.json", result)
    print(str(out/"RESULT.json"), flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
