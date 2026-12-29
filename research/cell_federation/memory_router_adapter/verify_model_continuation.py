"""Execute only the thirteen registered remaining controls; preserve the old failure."""
import argparse
from pathlib import Path
import signal
import time

from tools.hcsn.direct_stem_20261227.hia_renewal import state_router as router
from .io_bound import MAX_CONTROL, publish_json, read_bounded
from .model_continuation_binding import CONTINUATION_SHA256, bind_prior, cumulative, load_plan
from .model_continuation_case import m04_remaining
from .model_control_support import Control
from .records import decoded, digest, require
from .verify_model_control import (CASES as ORIGINAL_CASES, check_counts, check_total,
    error_record, observed_counts, requested_stop, sources, totals)

CASES = (("M04", m04_remaining),)+ORIGINAL_CASES[4:]


def main():
    parser = argparse.ArgumentParser()
    for name in ("out", "sources", "sources-sha256", "compiled-build"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    root = Path(args.out)
    require(root.is_absolute(), "absolute_continuation_directory")
    root.mkdir()
    began, cpu = time.monotonic_ns(), time.process_time_ns()
    cache_before = router.exp_bounds.cache_info()._asdict()
    signal.signal(signal.SIGTERM, requested_stop)
    base = Path(__file__).resolve().parent
    repository = base.parents[2]
    manifest_raw = read_bounded(Path(args.sources), MAX_CONTROL)
    require(digest(manifest_raw) == args.sources_sha256, "frozen_continuation_source_manifest")
    manifest = decoded(manifest_raw)
    require(manifest["schema"] == "hepta.memory-router.model-control-source.v1"
            and not manifest["dynamic_loads_for_review"] and 51 < len(manifest["sources"]) <= 128,
            "complete_continuation_source_closure")
    expected = {}
    for item in manifest["sources"]:
        name, path = item["path"], Path(item["path"])
        require(type(name) is str and not path.is_absolute() and ".." not in path.parts
                and name not in expected, "continuation_source_member")
        expected[name] = dict(bytes=item["bytes"], sha256=item["sha256"])
    before = sources(repository, expected)
    require(before == expected, "continuation_source_before_not_frozen")
    plan = load_plan(base)
    prior_before = bind_prior(repository, manifest, plan)
    require([case["id"] for case in plan["cases"]] == [name for name, _ in CASES],
            "only_thirteen_remaining_controls")
    publish_json(root/"START.json", dict(source_manifest_sha256=args.sources_sha256,
        source_commit=manifest["source_commit"], source_before=before,
        continuation_protocol_sha256=CONTINUATION_SHA256, prior=prior_before,
        compiled_build=args.compiled_build, registered_totals=plan["registered_totals"],
        first_unexpected_failure_stops=True, artificial_coordination_not_performance=True,
        original_suite_status="failed", initial_recovery_is_new_work=True))
    rows, failure = [], None
    for case_plan, (name, function) in zip(plan["cases"], CASES):
        control, value, error, cost, verified = None, None, None, None, None
        started, started_cpu = time.monotonic_ns(), time.process_time_ns()
        try:
            control = Control(root/name, case_plan, args.compiled_build)
            value = function(control)
        except BaseException as caught:
            error = error_record(caught)
        finally:
            if control is not None:
                try:
                    cost = control.finish()
                except BaseException as caught:
                    error = dict(primary=error, finish=error_record(caught))
        try:
            verified = observed_counts(cost)
        except BaseException as caught:
            error = dict(primary=error, observation=error_record(caught))
        try:
            check_counts(case_plan, cost)
        except BaseException as caught:
            error = dict(primary=error, registered_count_check=error_record(caught))
        passed = error is None
        detailed = dict(case=name, passed=passed, result=value, error=error,
            phase="continuation", original_suite_status="failed",
            verified_counts=verified, cost_path=None if cost is None else name+"/COST_AND_FINAL.json",
            cost_sha256=None if cost is None else digest(read_bounded(root/name/"COST_AND_FINAL.json", MAX_CONTROL)),
            full_control_wall_ns=time.monotonic_ns()-started,
            full_control_parent_cpu_ns=time.process_time_ns()-started_cpu,
            construction_failed_before_any_model_use=control is None)
        path = root/(name+".json")
        publish_json(path, detailed)
        rows.append(dict(case=name, passed=passed, verified_counts=verified,
            detail_path=path.name, detail_sha256=digest(read_bounded(path, MAX_CONTROL))))
        if not passed:
            failure = name
            break
    after = sources(repository, expected)
    if after != before:
        failure = failure or "source_changed"
    prior_after = None
    try:
        prior_after = bind_prior(repository, manifest, plan)
        require(prior_after["result_sha256"] == prior_before["result_sha256"]
                and prior_after["archive_sha256"] == prior_before["archive_sha256"],
                "original_evidence_changed_during_continuation")
    except BaseException as caught:
        failure = failure or "prior_evidence_after"
        publish_json(root/"PRIOR_AFTER_FAILURE.json", error_record(caught))
    actual, combined = totals(rows), cumulative(prior_before, rows)
    if failure is None:
        try:
            check_total(actual, plan["registered_totals"])
            total = combined["complete_case_totals"]
            require(not combined["incomplete_cases"] and total["rust_children"] == 68
                    and total["initial_predictions"]+total["candidate_predictions"] == 51
                    and total["exact_pair_returns"] == 42
                    and total["bound_state_publications"] == 24, "cumulative_observed_work")
            methods = total["methods"]
            require(sum(value["requests"] for value in methods.values()) == 300
                    and sum(value["returns"] for value in methods.values()) == 300
                    and sum(value["successes"] for value in methods.values()) == 292,
                    "cumulative_method_counts")
        except BaseException as caught:
            failure = "complete_total"
            publish_json(root/"TOTAL_FAILURE.json", error_record(caught))
    result = dict(schema="hepta.memory-router.actual-controls.continuation-result.v1",
        status="failed" if failure else "passed", failure=failure, cases=rows,
        not_attempted=[name for name, _ in CASES[len(rows):]], accounting=actual,
        cumulative_actual_accounting=combined, original_suite_status="failed",
        original_result_sha256=prior_before["result_sha256"], prior_before=prior_before, prior_after=prior_after,
        source_before=before, source_after=after, source_unchanged=before == after,
        continuation_protocol_sha256=CONTINUATION_SHA256, source_manifest_sha256=args.sources_sha256,
        cache_before=cache_before, cache_after=router.exp_bounds.cache_info()._asdict(),
        full_harness_wall_ns=time.monotonic_ns()-began, full_harness_parent_cpu_ns=time.process_time_ns()-cpu,
        hia_native_cell_scalar_calls=0, ordinary_execute_receipts=0, old_trajectory_replays=0,
        completed_cases_rerun=[], manual_fixture_edits_not_learned=True,
        semantic_utility_measured=False, arbitrary_query_epoch_tested=False, automatic_retry=False)
    publish_json(root/"RESULT.json", result)
    print("actual_memory_continuation_"+result["status"], flush=True)
    return int(failure is not None)


if __name__ == "__main__":
    raise SystemExit(main())
