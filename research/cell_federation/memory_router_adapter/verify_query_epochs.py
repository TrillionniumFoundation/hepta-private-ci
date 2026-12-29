"""Run the frozen nine cold-query controls once; preserve every failed prefix."""
import argparse
from pathlib import Path
import signal
import sys
import time

from .epoch_control_binding import (PROTOCOL_SHA256, frozen, load_manifest, load_plan,
                                    loaded_sources)
from .io_bound import MAX_CONTROL, publish_json, read_bounded
from .records import digest, require


def requested_stop(signum, frame):
    raise InterruptedError("query_qualification_termination_requested:"+str(signum))


def main():
    parser = argparse.ArgumentParser()
    for name in ("out", "sources", "sources-sha256", "compiled-build", "risk-source"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    root = Path(args.out)
    require(root.is_absolute(), "query_absolute_qualification_directory")
    root.mkdir()
    began, cpu = time.monotonic_ns(), time.process_time_ns()
    signal.signal(signal.SIGTERM, requested_stop)
    repository = Path(__file__).resolve().parents[3]
    manifest = load_manifest(args.sources, args.sources_sha256)
    before = frozen(repository, manifest, args.compiled_build, args.risk_source)
    plan = load_plan(Path(__file__).resolve().parent)
    # The outer exact-PID executor intentionally sets PYTHONPATH to repository.
    # Only after the declared two files have been verified do we add this path.
    sys.path.insert(0, args.risk_source)
    from tools.hcsn.direct_stem_20261227.hia_renewal import state_router as router
    from .epoch_control_accounting import check_case, check_totals, error_record, observed, totals
    from .epoch_control_fixtures import PROTOCOL_SHA256 as FIXTURE_PROTOCOL
    from .epoch_control_positive import EXPECTED_LOGITS, batch_queries, envelope_controls, serial_queries
    from .epoch_control_negative import (input_revoked, model_revoked, old_response,
                                        pre_adoption, risk_rollback, unknown_completion)
    from .epoch_control_readback import actual_prefixes
    from .epoch_control_support import QueryControl
    from .epoch_control_threads import thread_order
    cases = tuple(zip(("Q0"+str(i) for i in range(1, 10)), (
        serial_queries, batch_queries, pre_adoption, risk_rollback, input_revoked,
        model_revoked, old_response, unknown_completion, thread_order)))
    require(FIXTURE_PROTOCOL == PROTOCOL_SHA256
            and {str(key):list(value) for key, value in EXPECTED_LOGITS.items()}
            == plan["artifact_fixture"]["expected_raw_logits_q24"], "query_literal_expectation_binding")
    loaded_before = loaded_sources(repository, manifest, args.risk_source)
    cache_before = router.exp_bounds.cache_info()._asdict()
    publish_json(root/"START.json", dict(protocol_sha256=PROTOCOL_SHA256,
        source_manifest_sha256=args.sources_sha256, source_commit=manifest["source_commit"],
        source_before=before, loaded_before=loaded_before, registered_maximums=plan["aggregate_maximums"],
        original_first_suite_status="failed", old_case_or_model_replay=False,
        actual_cell_backend="host exact HCSN integer pair", hia_native_calls=0))
    rows, failed, boundary, global_errors = [], None, None, []
    try:
        boundary = envelope_controls(root)
    except BaseException as error:
        failed = "cold_envelope_controls"
        global_errors.append(dict(phase=failed, error=error_record(error)))
    for case_plan, (name, function) in zip(plan["cases"], cases, strict=True):
        if failed:
            break
        control = value = cost = counts = prefixes = detail_digest = None
        errors, case_began, case_cpu = [], time.monotonic_ns(), time.process_time_ns()
        try:
            control = QueryControl(root/name, case_plan, args.compiled_build)
            control.prepare()
            value = function(control)
        except BaseException as error:
            errors.append(dict(phase="registered_case", error=error_record(error)))
        finally:
            if control is not None:
                try:
                    cost = control.finish()
                except BaseException as error:
                    errors.append(dict(phase="case_finish", error=error_record(error)))
        for phase, operation in (
                ("actual_counts", lambda: observed(cost)),
                ("original_prefixes", lambda: actual_prefixes(root/name, cost))):
            try:
                result = operation()
                if phase == "actual_counts":
                    counts = result
                else:
                    prefixes = result
                    publish_json(root/name/"PREFIX_READBACK.json", prefixes)
            except BaseException as error:
                errors.append(dict(phase=phase, error=error_record(error)))
        try:
            check_case(case_plan, cost, prefixes)
        except BaseException as error:
            errors.append(dict(phase="registered_counts_and_terminal_state", error=error_record(error)))
        cost_name = None if cost is None else (
            "COST_AND_FINAL_UNKNOWN.json" if cost.get("completion_unknown") else "COST_AND_FINAL.json")
        cost_digest = None
        if cost_name is not None:
            try:
                cost_digest = digest(read_bounded(root/name/cost_name, MAX_CONTROL))
            except BaseException as error:
                errors.append(dict(phase="cost_publication_readback", error=error_record(error)))
        detail = dict(case=name, passed=not errors, result=value, errors=errors,
            observed_in_memory_counts=counts, original_prefixes=prefixes,
            cost_path=None if cost_name is None else name+"/"+cost_name, cost_sha256=cost_digest,
            full_case_wall_ns=time.monotonic_ns()-case_began,
            full_case_parent_cpu_ns=time.process_time_ns()-case_cpu,
            construction_failed_before_model_use=control is None)
        try:
            publish_json(root/(name+".json"), detail)
            detail_digest = digest(read_bounded(root/(name+".json"), MAX_CONTROL))
        except BaseException as error:
            errors.append(dict(phase="case_detail_publication", error=error_record(error)))
        rows.append(dict(case=name, passed=not errors,
            observed_counts=counts if prefixes is not None else None,
            detail_path=None if detail_digest is None else name+".json", detail_sha256=detail_digest,
            errors=errors, completion_unknown=bool(cost and cost.get("completion_unknown"))))
        if errors:
            failed = name
    after = loaded_after = None
    for phase, operation in (
            ("source_after", lambda: frozen(repository, manifest, args.compiled_build, args.risk_source)),
            ("loaded_after", lambda: loaded_sources(repository, manifest, args.risk_source))):
        try:
            result = operation()
            if phase == "source_after":
                after = result
                require(after == before, "query_full_source_after_changed")
            else:
                loaded_after = result
                require(all(loaded_after.get(key) == value for key, value in loaded_before.items()),
                        "query_loaded_source_after_changed")
        except BaseException as error:
            failed = failed or phase
            global_errors.append(dict(phase=phase, error=error_record(error)))
    actual = totals(rows)
    if not failed:
        try:
            check_totals(actual, plan["aggregate_maximums"])
        except BaseException as error:
            failed = "complete_totals"
            global_errors.append(dict(phase=failed, error=error_record(error)))
    unknown_threads = any(row["completion_unknown"] for row in rows)
    result = dict(schema="hepta.memory-router.query-epochs.result.v1",
        status="failed" if failed else "passed", failure=failed, cases=rows,
        not_attempted=[name for name, _ in cases[len(rows):]], global_errors=global_errors,
        accounting=actual, pure_envelope_controls=boundary,
        source_before=before, source_after=after, source_unchanged=before == after,
        loaded_before=loaded_before, loaded_after=loaded_after,
        source_manifest_sha256=args.sources_sha256, protocol_sha256=PROTOCOL_SHA256,
        cache_before=cache_before, cache_after=None if unknown_threads else router.exp_bounds.cache_info()._asdict(),
        full_harness_wall_ns=time.monotonic_ns()-began, full_harness_parent_cpu_ns=time.process_time_ns()-cpu,
        original_first_suite_status="failed", old_case_or_model_replays=0,
        hia_native_cell_scalar_calls=0, ordinary_execute_calls=0,
        statistical_reveals_or_reward_authorizations=0, semantic_training=False,
        risk_prefix_observation_is_atomic_reservation=False, physical_parallelism=False,
        completion_unknown_is_retryable=False, automatic_retry=False)
    publish_json(root/"RESULT.json", result)
    print("actual_query_epochs_"+result["status"], flush=True)
    return int(failed is not None)


if __name__ == "__main__":
    raise SystemExit(main())
