"""Run only the four unattempted hybrid cases after a separately retained failure."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import resource
import sys
import time

from .hybrid_reference_recovery import ARCHIVE_SHA, EVENT_SHA, OLD_SOURCE, recover
from .native_renewal import durable_json, exception_record, require, require_unoptimized
from .run_state_router_native_suite import compare_trace_files, control, inspect_case, run_case
from .state_router_native_support import source_package

CASES = (
    ("integer_reference", "atomic_batch", False),
    ("native", "serial", False),
    ("native", "atomic_batch", False),
    ("native", "atomic_batch", True),
)
PROTOCOL_PATH = "research/cell_federation/hcsn_state_router/NATIVE_CONTINUATION.json"
EXPECTED = dict(main_native_scalar_calls=1024, separate_failure_probe_native_scalar_calls=2,
    fixed_point_host_local_evaluations=3072, reference_backend_host_local_evaluations=256,
    independent_expected_host_local_evaluations=768, host_local_evaluations_in_counted_functions=4096)


def protocol(root):
    value, raw = control(root/PROTOCOL_PATH)
    require(value["schema"] == "hepta.hcsn.state-router.hybrid-continuation-protocol.v1"
            and value["original_source_commit"] == OLD_SOURCE
            and value["original_failed_linux_zip_sha256"] == ARCHIVE_SHA
            and value["original_event_sha256"] == EVENT_SHA
            and value["cases"] == [list(case) for case in CASES]
            and value["remaining_work_denominators"] == EXPECTED,
            "registered continuation identity and finite case matrix")
    return dict(value=value, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def comparison(output, processes, index, recovered):
    native = Path(processes[index]["case_output"])
    reference = output/"recovered_serial_reference" if index == 1 else Path(processes[0]["case_output"])
    result = compare_trace_files(reference/"SEMANTIC.json", native/"SEMANTIC.json")
    native_plan, _ = control(native/"PLAN.json")
    if index == 1:
        reference_owner = recovered["original_owner_label"]
        reference_source = OLD_SOURCE
    else:
        reference_plan, _ = control(reference/"PLAN.json")
        reference_owner = reference_plan["actual_owner_label"]
        reference_source = reference_plan["source_commit"]
    result.update(scheduler=processes[index]["scheduler"], reference_directory=str(reference),
        native_directory=str(native), reference_source_commit=reference_source,
        native_source_commit=native_plan["source_commit"],
        reference_status="posthoc data from original failed case" if index == 1 else "new passing reference case",
        owner_correspondence=dict(reference=reference_owner, native=native_plan["actual_owner_label"]),
        original_suite_passed=False, raw_timing_and_owner_records_retained=True)
    durable_json(output/("COMPARISON_"+result["scheduler"]+".json"), result)
    return result


def run(output, bundle, commit):
    require_unoptimized()
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    (output/"processes").mkdir()
    (output/"runs").mkdir()
    root = Path(__file__).resolve().parents[4]
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    attempted, processes, checks, comparisons = [], [], [], []
    recovered = sources = None
    try:
        sources = source_package(root, commit)
        registered = protocol(root)
        durable_json(output/"CONTINUATION_PLAN.json", dict(
            schema="hepta.hcsn.state-router.hybrid-continuation-plan.v1",
            source_commit=commit, sources=sources, protocol=registered, cases=CASES,
            remaining_work_denominators=EXPECTED, original_suite_passed=False,
            failed_bundle=str(Path(bundle).resolve()), source_root=str(root),
            python=sys.version, platform=platform.platform(), fresh_child_per_case=True,
            original_serial_reference_rerun=False, automatic_retry=False,
            case_failure="stop; retain pending cases; never rerun to replace failure"))
        recovered = recover(output/"recovered_serial_reference", bundle, commit)
        require(recovered["storage_recovered"] and not recovered["recovered_passing_qualification"]
                and not recovered["original_suite_passed"] and not recovered["original_case_passed"]
                and recovered["new_Cell_evaluations"] == recovered["new_exponential_evaluations"] ==
                    recovered["native_FFI_calls"] == 0, "data-only recovery scope")
        for index, case in enumerate(CASES):
            attempted.append(dict(continuation_index=index, original_case_index=index+1, case=case))
            process = run_case(root, output, index+1, case, commit)
            processes.append(process)
            checks.append(inspect_case(process, commit))
            if index in (1, 2):
                result = comparison(output, processes, index, recovered)
                comparisons.append(result)
                require(result["complete_semantic_objects_equal"], "complete semantic trace mismatch")
        require(sum(check["native_scalar_invocations"] for check in checks[:3]) == 1024
                and checks[3]["native_scalar_invocations"] == 2
                and sum(check["fixed_point_host_local_evaluations"] for check in checks) == 3072
                and sum(check["reference_backend_host_local_evaluations"] for check in checks) == 256
                and sum(check["independent_expected_host_local_evaluations"] for check in checks) == 768,
                "fixed remaining work denominators")
        require(source_package(root, commit) == sources, "continuation source changed")
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        result = dict(schema="hepta.hcsn.state-router.hybrid-continuation.v1",
            continuation_passed=True, original_suite_passed=False,
            original_case_passed=False, recovered_passing_qualification=False,
            source_commit=commit, original_source_commit=OLD_SOURCE,
            original_failed_archive_sha256=ARCHIVE_SHA, original_event_sha256=EVENT_SHA,
            recovery=recovered, cases=checks, processes=processes, comparisons=comparisons,
            remaining_work_denominators=EXPECTED,
            combined_original_and_continuation_work=registered["value"]["original_plus_remaining_work"],
            complete_continuation_wall_ns=time.perf_counter_ns()-started,
            wrapper_process_cpu_ns=time.process_time_ns()-cpu,
            child_user_cpu_seconds=after.ru_utime-before.ru_utime,
            child_system_cpu_seconds=after.ru_stime-before.ru_stime,
            host_count_scope="integer evaluator calls; other arithmetic remains in complete measured costs",
            external_model_tokens=None, external_costs_complete=False, training_speed_claim=False,
            semantic_utility_measured=False, original_serial_reference_rerun=False,
            physical_batch_parallelism=False)
        durable_json(output/"CONTINUATION.json", result)
        return result
    except BaseException as error:
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        durable_json(output/"CONTINUATION_FAILURE.json", dict(
            schema="hepta.hcsn.state-router.hybrid-continuation-failure.v1",
            continuation_passed=False, original_suite_passed=False, source_commit=commit,
            original_source_commit=OLD_SOURCE, original_failed_archive_sha256=ARCHIVE_SHA,
            exception=exception_record(error), sources=sources, recovery=recovered,
            processes=processes, attempted_cases=attempted, completed_case_checks=checks,
            comparisons=comparisons, unattempted_cases=CASES[len(attempted):],
            uncertain_case_internal_work="consult actual case prefixes/FAILURE; failed child is not zero work",
            complete_continuation_wall_ns=time.perf_counter_ns()-started,
            wrapper_process_cpu_ns=time.process_time_ns()-cpu,
            child_user_cpu_seconds=after.ru_utime-before.ru_utime,
            child_system_cpu_seconds=after.ru_stime-before.ru_stime,
            automatic_retry=False, original_serial_reference_rerun=False))
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--failed-bundle", required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    result = run(args.output, args.failed_bundle, args.source_commit)
    print(json.dumps(dict(continuation_passed=result["continuation_passed"],
        original_suite_passed=False, source_commit=args.source_commit,
        remaining_work_denominators=result["remaining_work_denominators"],
        complete_continuation_wall_ns=result["complete_continuation_wall_ns"]), sort_keys=True))
