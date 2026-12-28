"""One finite source-bound feedback kernel qualification; first failure stops."""
import argparse
import json
from pathlib import Path
import signal
import sys
import time
import traceback

from .binding import frozen, load_manifest, loaded_sources
from .fixtures import CASE_NAMES, PROTOCOL_SHA256, protocol
from ..io_bound import publish_json
from ..records import require


def error_record(error, phase):
    return dict(phase=phase, type=type(error).__name__, error=str(error),
                traceback="".join(traceback.format_exception(type(error), error, error.__traceback__)))


def requested_stop(signum, frame):
    raise RuntimeError("feedback_qualification_signal:"+str(signum))


def main():
    parser = argparse.ArgumentParser()
    for name in ("out", "sources", "sources-sha256", "compiled-build"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    repository = Path(__file__).resolve().parents[4]
    out = Path(args.out)
    require(out.is_absolute() and Path(args.compiled_build).is_absolute(),
            "feedback_absolute_qualification_paths")
    out.mkdir(mode=0o700)
    signal.signal(signal.SIGTERM, requested_stop)
    began, cpu = time.monotonic_ns(), time.process_time_ns()
    manifest = plan = before = after = loaded_before = loaded_after = None
    control = retained = None
    results, started_cases, global_errors = [], [], []
    try:
        manifest = load_manifest(args.sources, args.sources_sha256)
        plan = protocol()
        before = frozen(repository, manifest, args.compiled_build)
        from .checks import CASES
        from .control import Control
        loaded_before = loaded_sources(repository, manifest)
        publish_json(out/"START.json", dict(schema="hepta.memory-feedback.qualification-start.v1",
            source_manifest_sha256=args.sources_sha256, protocol_sha256=PROTOCOL_SHA256,
            source_before=before, loaded_before=loaded_before, python=sys.version,
            optimize=sys.flags.optimize, registered_maximums=plan["maximum_actual_work"],
            original_query_replay=False, live_feedback_owner=False))
        control = Control(out/"caller", plan, args.compiled_build)
        for case in plan["cases"]:
            started_cases.append(case["id"])
            value = failure = None
            try:
                control.begin(case)
                value = CASES[case["id"]](control, case)
                start = control.case_starts[case["id"]]
                control.check(control.factory_entries-start["factory_entries"]
                              == case["predict_q12_calls"]
                              == control.factory_returns-start["factory_returns"]
                              and control.factory_raised-start["factory_raised"] == 0,
                              "case_actual_factory_budget")
            except BaseException as error:
                failure = error_record(error, "control:"+case["id"])
                control.failed = True
            try:
                if case["id"] in control.case_starts:
                    observed = control.end(case, value, failure)
                else:
                    observed = dict(case=case["id"], passed=False, result=None,
                        failure=failure, case_start_not_completed=True)
                    publish_json(out/(case["id"]+".PRE_START_FAILURE.json"), observed)
            except BaseException as error:
                storage = error_record(error, "case_retention:"+case["id"])
                global_errors.append(storage)
                control.failed = True
                observed = dict(case=case["id"], passed=False, result=value,
                    failure=failure, retention_failure=storage,
                    original_case_record_may_exist=True, original_record_rewritten=False)
            results.append(observed)
            if not observed["passed"]:
                break
    except BaseException as error:
        global_errors.append(error_record(error, "qualification_setup_or_dispatch"))
        if control is not None:
            control.failed = True
    if control is not None:
        try:
            retained = control.finish()
        except BaseException as error:
            global_errors.append(error_record(error, "caller_final_retention"))
    if manifest is not None:
        try:
            after = frozen(repository, manifest, args.compiled_build)
        except BaseException as error:
            global_errors.append(error_record(error, "full_source_after"))
        try:
            loaded_after = loaded_sources(repository, manifest)
        except BaseException as error:
            global_errors.append(error_record(error, "loaded_source_after"))

    completed = (len(results) == len(CASE_NAMES)
                 and tuple(row["case"] for row in results) == CASE_NAMES
                 and all(row["passed"] for row in results))
    accounting = None if retained is None else retained["actual_build_accounting"]
    if completed and not global_errors:
        try:
            require(retained is not None and not retained["failed"]
                    and not retained["journal_failed"] and not retained["retention_failures"],
                    "complete_caller_retention")
            require(retained["factory_entries"] == retained["factory_returns"]
                    == retained["locally_returned_origins"]
                    == retained["numerically_checked_origins"] == 8
                    and retained["factory_raised"] == 0
                    and retained["pending_factory"] is None, "exact_eight_returned_readouts")
            expected_labels = [name+"."+str(index).zfill(2)
                for name, count in (("F01", 2), ("F03", 2), ("F05", 4))
                for index in range(count)]
            require(retained["used_labels"] == expected_labels, "exact_registered_readout_order")
            require(accounting is not None and accounting["attempt_count"] == 8
                    and accounting["actual_rust_children"] == 8
                    and accounting["known_rust_children"] == 8
                    and not accounting["unknown_child_attempts"]
                    and not accounting["uncertain"], "eight_known_original_rust_children")
            require(len(accounting["rows"]) == 8
                    and len({row["execution_id"] for row in accounting["rows"]}) == 8
                    and all(row["locally_issued"] and row["unknown_actual_calls"] == 0
                            for row in accounting["rows"]), "eight_owned_rust_executions")
            counters = accounting["counters_from_complete_original_journals"]
            for api in ("artifact_from_bytes", "port_from_bytes", "raw_predict_q12"):
                require(counters[api] == dict(requests=8, returns=8, successes=8),
                        "exact_actual_method_budget:"+api)
            require(counters["head_edit_bound"] == dict(requests=0, returns=0, successes=0)
                    and accounting["initial_predictions"] == 8
                    and accounting["candidate_predictions"] == 0
                    and accounting["active_reevaluations"] == 0
                    and accounting["ordinary_execute_receipts"] == 0,
                    "no_other_model_work")
            epoch, allowed, unresolved, authority_failed = retained["registry_state"]
            require(epoch == 0 and len(allowed) == 3 and not unresolved and not authority_failed,
                    "unchanged_three_fixture_authority")
            require(before is not None and before == after and loaded_after is not None,
                    "complete_unchanged_frozen_sources")
        except BaseException as error:
            global_errors.append(error_record(error, "complete_suite_accounting"))
    passed = completed and not global_errors
    if control is None:
        actual = dict(known_rust_children=0, actual_rust_children=0,
            factory_entries=0, factory_returns=0, factory_raised=0,
            successful_raw_predictions=0, unknown_actual_tail=False,
            justification="Control construction has no model or Cell dispatch",
            accounting=None)
    else:
        actual = dict(
            known_rust_children=None if accounting is None else accounting["known_rust_children"],
            actual_rust_children=None if accounting is None else accounting["actual_rust_children"],
            factory_entries=control.factory_entries, factory_returns=control.factory_returns,
            factory_raised=control.factory_raised,
            successful_raw_predictions=None if accounting is None else
                accounting["counters_from_complete_original_journals"]["raw_predict_q12"]["successes"],
            prediction_counter_scope="complete original Rust journals; unknown tails are separate",
            unknown_actual_tail=(accounting is None or bool(accounting["uncertain"])),
            accounting=accounting)
    result = dict(schema="hepta.memory-feedback.qualification-result.v1",
        status="passed" if passed else "failed", protocol_sha256=PROTOCOL_SHA256,
        source_manifest_sha256=args.sources_sha256, cases=results, errors=global_errors,
        started_cases=started_cases,
        not_attempted=[name for name in CASE_NAMES if name not in started_cases],
        source_before=before, source_after=after,
        loaded_sources_before=loaded_before, loaded_sources_after=loaded_after,
        caller=retained, actual=actual,
        full_qualification_wall_ns=time.monotonic_ns()-began,
        qualification_cpu_ns=time.process_time_ns()-cpu,
        cost_scope="complete preflight, finite cases, raw readback, shutdown and source checks; excludes final result publication",
        internal_artifact_decodes_source_implied=16 if passed else None,
        internal_decode_scope="source-implied nested decodes, not separately instrumented and not extra predictions",
        new_cell_pair_calls=0, hia_native_calls=0, ordinary_execute_calls=0,
        head_edit_bound_api_calls=0, circuit_state_or_artifact_publications=0,
        risk_reservations=0, semantic_training=False, original_query_replay=False,
        original_first_suite_status="failed", live_feedback_owner_present=False,
        automatic_retry=False, unfinished_origin_or_authority_reset=False)
    publish_json(out/"RESULT.json", result)
    print(json.dumps(dict(status=result["status"], out=str(out),
        completed_cases=len(results), known_rust_children=actual["known_rust_children"],
        raw_predictions=actual["successful_raw_predictions"]), sort_keys=True), flush=True)
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
