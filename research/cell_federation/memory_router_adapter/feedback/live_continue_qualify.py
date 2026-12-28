"""Run only the three original unattempted cases, once, with a six-call cap."""
import argparse
from pathlib import Path
import sys
import time

from .live_continue_binding import (CASE_IDS, PROTOCOL_SHA, frozen, load_manifest,
                                    loaded_sources, plan)
from .live_binding import risk_input
from .live_continue_accounting import ContinuationWork, check_continuation
from .live_qualify import case_once, failure
from ..io_bound import publish_json
from ..records import require


def main():
    parser = argparse.ArgumentParser()
    for name in ("out", "sources", "sources-sha256", "compiled-build", "risk-source"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    repository, out = Path(__file__).resolve().parents[4], Path(args.out)
    require(out.is_absolute() and sys.flags.optimize == 0, "continuation_output_and_guards")
    out.mkdir(mode=0o700)
    started, cpu = time.monotonic_ns(), time.process_time_ns()
    manifest = before = after = declared = risk = None
    loaded_before = loaded_after = work = counts = actual = None
    rows, errors, attempted = [], [], []
    progress = dict(completion_unknown=False)
    try:
        manifest = load_manifest(args.sources, args.sources_sha256)
        declared, risk = plan(), risk_input()
        before = frozen(repository, manifest, args.compiled_build, args.risk_source)
        sys.path.insert(0, args.risk_source)
        from .live_control import LiveControl
        from .live_cases import L02, L03
        from .live_threads import L04
        from .live_checks import check_case
        loaded_before = loaded_sources(repository, manifest, args.risk_source)
        publish_json(out/"START.json", dict(source_manifest_sha256=args.sources_sha256,
            source_before=before, loaded_before=loaded_before,
            continuation_protocol_sha256=PROTOCOL_SHA,
            maximum_actual_work=declared["maximum_actual_work"],
            actual_memory_backend="original Rust raw_predict_q12",
            actual_cell_backend="original host exact_integer_step",
            case_dispatch=list(CASE_IDS), original_live_suite_status="failed",
            L01_rerun=False, G01_rerun=False, automatic_retry=False))
        work = ContinuationWork()
        operations = dict(zip(CASE_IDS, (L02, L03, L04), strict=True))
        for case in declared["cases"]:
            attempted.append(case["id"])
            row, unresolved = case_once(out, case, args.compiled_build, risk,
                work, LiveControl, operations[case["id"]], check_case, progress)
            rows.append(row)
            if not row["passed"] or unresolved:
                break
        if not progress["completion_unknown"]:
            counts = work.snapshot()
        if len(rows) == 3 and all(row["passed"] for row in rows) and not progress["completion_unknown"]:
            actual = check_continuation(rows, counts)
    except BaseException as error:
        errors.append(failure(error, "continuation_qualification"))
    if work is not None and counts is None and not progress["completion_unknown"]:
        try:
            counts = work.snapshot()
        except BaseException as error:
            errors.append(failure(error, "continuation_count_observation"))
    if manifest is not None:
        try:
            after = frozen(repository, manifest, args.compiled_build, args.risk_source)
            require(before is not None and before == after, "continuation_source_after_changed")
            if loaded_before is not None:
                loaded_after = loaded_sources(repository, manifest, args.risk_source)
        except BaseException as error:
            errors.append(failure(error, "continuation_source_after"))
    passed = (not errors and actual is not None and len(rows) == 3
              and all(row["passed"] for row in rows) and not progress["completion_unknown"])
    result = dict(schema="hepta.memory-feedback.live-continuation-qualification.v1",
        status="passed" if passed else "failed", source_manifest_sha256=args.sources_sha256,
        continuation_protocol_sha256=PROTOCOL_SHA, source_before=before, source_after=after,
        loaded_before=loaded_before, loaded_after=loaded_after,
        cases=rows, attempted_cases=attempted,
        not_attempted=[name for name in CASE_IDS if name not in attempted], errors=errors,
        actual=actual, global_actual_function_entries=counts,
        completion_unknown=progress["completion_unknown"],
        unknown_actual_tail=None if not passed else False,
        wall_ns=time.monotonic_ns()-started, own_cpu_ns=time.process_time_ns()-cpu,
        cost_scope="qualification plus all prefix/source readback; outer includes import and process costs",
        original_live_suite_status="failed", original_live_suite_rewritten=False,
        original_L01_observation="separate source-bound posthoc readback, not a new live owner",
        L01_rerun=False, G01_rerun=False, original_kernel_or_query_replay=False,
        actual_memory_backend="original Rust binary", actual_cell_backend="host exact_integer_step",
        hia_calls=0, ordinary_execute_calls=0, new_statistical_reservations=0, new_ledger_creates=0,
        semantic_utility_measured=False, automatic_retry=False,
        horizons_extended=False, thresholds_changed=False, unfinished_authority_or_owner_reset=False)
    publish_json(out/"RESULT.json", result)
    print(str(out/"RESULT.json"), flush=True)
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
