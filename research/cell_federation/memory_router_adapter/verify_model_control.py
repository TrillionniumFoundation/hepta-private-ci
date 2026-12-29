"""Run the fixed sixteen actual-Rust controls once; stop at first unexpected failure."""
import argparse
from pathlib import Path
import signal
import time
import traceback

from tools.hcsn.direct_stem_20261227.hia_renewal import state_router as router
from .io_bound import MAX_CONTROL, publish_json, read_bounded
from .model_binding_controls import m01, m02, m03, m04, m05, m06, m07, m08
from .model_concurrency_controls import m13, m14
from .model_control_support import Control
from .model_owner_controls import m09, m10, m11, m12, m15, m16
from .readback import APIS
from .records import decoded, digest, require

PROTOCOL_SHA256 = "f39a3550d06e897a654f68e3e2c2bc55c0fab6e15eeb39ef4dd6346364c76d94"
CASES = tuple(zip(("M"+str(i).zfill(2) for i in range(1, 17)),
    (m01, m02, m03, m04, m05, m06, m07, m08, m09, m10, m11, m12, m13, m14, m15, m16)))
FAILURES = {"M04": {"head_edit_bound": 3}, "M05": {"port_from_bytes": 5}}
PUBLICATIONS = {"M09": 16, "M11": 2, "M12": 5, "M13": 1}


def error_record(error):
    return dict(error_type=type(error).__name__, error=str(error),
                traceback="".join(traceback.format_exception(error))[:32768])


def observed_counts(cost):
    require(cost is not None and cost["accounting"] is not None and cost["counts"] is not None,
            "actual_accounting_unavailable")
    accounting = cost["accounting"]
    require(not accounting["uncertain"] and accounting["actual_rust_children"] is not None,
            "actual_accounting_has_unknown_remainder")
    return dict(rust_children=accounting["actual_rust_children"],
        methods=accounting["counters_from_complete_original_journals"],
        initial_predictions=accounting["initial_predictions"],
        candidate_predictions=accounting["candidate_predictions"], **cost["counts"])


def check_counts(plan, cost):
    require(cost is not None and not cost["cleanup_errors"], "control_cost_or_cleanup_incomplete")
    value = observed_counts(cost)
    accounting, counts = cost["accounting"], cost["counts"]
    require(cost["dispatch_entries"] == accounting["actual_rust_children"] == plan["rust_children"],
            "actual_rust_process_count")
    actual = accounting["counters_from_complete_original_journals"]
    for i, api in enumerate(APIS):
        requested = plan["counts"][i]
        failed = FAILURES.get(plan["id"], {}).get(api, 0)
        require(actual[api] == dict(requests=requested, returns=requested, successes=requested-failed),
                "actual_public_method_count:"+api)
    require(counts == dict(bound_backend_entries=plan["bound_cell_entries"],
        legacy_backend_entries=plan["legacy_cell_entries"],
        exact_pair_attempts=plan["integer_pairs"], exact_pair_returns=plan["integer_pairs"],
        backend_error_returns=int(plan["id"] in ("M10", "M15")),
        bound_state_publications=PUBLICATIONS.get(plan["id"], 0)), "actual_host_work_count")
    require(accounting["initial_predictions"]+accounting["candidate_predictions"] == plan["counts"][3]
            and accounting["active_reevaluations"] == 0, "prediction_scope_count")
    return value


def sources(repository, expected):
    values = {}
    for name in expected:
        try:
            raw = read_bounded(repository/name, MAX_CONTROL)
            values[name] = dict(bytes=len(raw), sha256=digest(raw))
        except Exception as error:
            values[name] = dict(error_type=type(error).__name__, error=str(error))
    return values


def totals(rows):
    result = dict(rust_children=0, methods={api: dict(requests=0, returns=0, successes=0) for api in APIS},
        initial_predictions=0, candidate_predictions=0, bound_backend_entries=0,
        legacy_backend_entries=0, exact_pair_attempts=0, exact_pair_returns=0,
        backend_error_returns=0, bound_state_publications=0)
    incomplete = []
    for row in rows:
        if row["verified_counts"] is None:
            incomplete.append(row["case"])
            continue
        value = row["verified_counts"]
        for key in result:
            if key != "methods":
                result[key] += value[key]
        for api in APIS:
            for field in result["methods"][api]:
                result["methods"][api][field] += value["methods"][api][field]
    return dict(complete_case_totals=result, incomplete_cases=incomplete,
        missing_actual_calls=None if incomplete else 0,
        scope="complete originals from verified cases; incomplete-case prefixes remain in case directories")


def check_total(actual, registered):
    require(not actual["incomplete_cases"], "incomplete_actual_total")
    value = actual["complete_case_totals"]
    mappings = dict(rust_children="rust_processes", initial_predictions="actual_initial_predictions",
        candidate_predictions="actual_candidate_predictions", bound_backend_entries="bound_owner_backend_entries",
        legacy_backend_entries="legacy_reference_backend_entries",
        exact_pair_returns="host_exact_integer_pair_evaluations",
        backend_error_returns="host_backend_error_returns", bound_state_publications="bound_state_publications")
    require(all(value[name] == registered[target] for name, target in mappings.items()),
            "registered_complete_total_mismatch")
    for field in ("requests", "returns", "successes"):
        require([value["methods"][api][field] for api in APIS]
                == registered["public_computational_method_"+field], "registered_method_total:"+field)
    require(sum(value["methods"][api]["requests"] for api in APIS)
            == registered["public_computational_method_total"]
            and value["exact_pair_attempts"] == value["exact_pair_returns"], "complete_attempt_return_total")


def requested_stop(signum, frame):
    raise InterruptedError("qualification_termination_requested:"+str(signum))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--sources", required=True)
    parser.add_argument("--sources-sha256", required=True)
    parser.add_argument("--compiled-build", required=True)
    args = parser.parse_args()
    root = Path(args.out)
    require(root.is_absolute(), "absolute_model_control_directory")
    root.mkdir()
    began, cpu = time.monotonic_ns(), time.process_time_ns()
    cache_before = router.exp_bounds.cache_info()._asdict()
    base = Path(__file__).resolve().parent
    repository = base.parents[2]
    manifest_raw = read_bounded(Path(args.sources), MAX_CONTROL)
    require(digest(manifest_raw) == args.sources_sha256, "frozen_model_source_manifest")
    manifest = decoded(manifest_raw)
    require(manifest["schema"] == "hepta.memory-router.model-control-source.v1"
            and not manifest["dynamic_loads_for_review"] and 0 < len(manifest["sources"]) <= 128,
            "complete_model_source_closure")
    expected = {}
    for item in manifest["sources"]:
        name, path = item["path"], Path(item["path"])
        require(type(name) is str and not path.is_absolute() and ".." not in path.parts
                and name not in expected, "model_source_member_path")
        expected[name] = dict(bytes=item["bytes"], sha256=item["sha256"])
    before = sources(repository, expected)
    require(before == expected, "model_source_before_not_frozen")
    protocol_raw = read_bounded(base/"MODEL_CONTROL_PROTOCOL.json", MAX_CONTROL)
    require(digest(protocol_raw) == PROTOCOL_SHA256, "original_model_protocol_changed")
    protocol = decoded(protocol_raw)
    require([plan["id"] for plan in protocol["cases"]] == [name for name, _ in CASES],
            "registered_model_case_order")
    publish_json(root/"START.json", dict(source_manifest_sha256=args.sources_sha256,
        source_commit=manifest["source_commit"], source_before=before,
        protocol_sha256=PROTOCOL_SHA256, compiled_build=args.compiled_build,
        registered_totals=protocol["registered_totals"], first_unexpected_failure_stops=True,
        artificial_coordination_not_performance=True))
    signal.signal(signal.SIGTERM, requested_stop)
    rows, failure = [], None
    for plan, (name, function) in zip(protocol["cases"], CASES):
        control, value, error, cost, verified = None, None, None, None, None
        started, started_cpu = time.monotonic_ns(), time.process_time_ns()
        try:
            control = Control(root/name, plan, args.compiled_build)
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
            check_counts(plan, cost)
        except BaseException as caught:
            error = dict(primary=error, registered_count_check=error_record(caught))
        passed = error is None
        detailed = dict(case=name, passed=passed, result=value, error=error,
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
    actual = totals(rows)
    if failure is None:
        try:
            check_total(actual, protocol["registered_totals"])
        except BaseException as caught:
            failure = "complete_total"
            publish_json(root/"TOTAL_FAILURE.json", error_record(caught))
    result = dict(schema="hepta.memory-router.actual-controls.result.v1",
        status="failed" if failure else "passed", failure=failure, cases=rows,
        not_attempted=[name for name, _ in CASES[len(rows):]], accounting=actual,
        source_before=before, source_after=after, source_unchanged=before == after,
        protocol_sha256=PROTOCOL_SHA256, source_manifest_sha256=args.sources_sha256,
        cache_before=cache_before, cache_after=router.exp_bounds.cache_info()._asdict(),
        full_harness_wall_ns=time.monotonic_ns()-began, full_harness_parent_cpu_ns=time.process_time_ns()-cpu,
        hia_native_cell_scalar_calls=0, ordinary_execute_receipts=0, old_trajectory_replays=0,
        manual_fixture_edits_not_learned=True, semantic_utility_measured=False,
        arbitrary_query_epoch_tested=False, automatic_retry=False)
    publish_json(root/"RESULT.json", result)
    print("actual_memory_controls_"+result["status"], flush=True)
    return int(failure is not None)


if __name__ == "__main__":
    raise SystemExit(main())
