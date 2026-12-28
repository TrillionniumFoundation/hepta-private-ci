"""Execute the five registered hybrid cases once, each in a fresh child process."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time

from .native_renewal import durable_json, exception_record, require, require_unoptimized
from .state_router_native_support import source_package
from .semantic_storage import encoded, read_trace

CASES = (
    ("integer_reference", "serial", False),
    ("integer_reference", "atomic_batch", False),
    ("native", "serial", False),
    ("native", "atomic_batch", False),
    ("native", "atomic_batch", True),
)


def control(path):
    with Path(path).open("rb") as handle:
        raw = handle.read(1024*1024+1)
    require(len(raw) <= 1024*1024, "bounded suite control")
    return json.loads(raw), raw


def compare_trace_files(reference, native):
    left, left_raw = read_trace(reference)
    right, right_raw = read_trace(native)
    require(left["schema"] == right["schema"] == "hepta.hcsn.state-router.semantic-trace.v1",
            "semantic trace schema")
    comparison = dict(reference_sha256=hashlib.sha256(left_raw).hexdigest(),
        native_sha256=hashlib.sha256(right_raw).hexdigest(), reference_bytes=len(left_raw),
        native_bytes=len(right_raw), reference_entries=len(left["entries"]), native_entries=len(right["entries"]),
        reference_logical_sha256=hashlib.sha256(encoded(left)).hexdigest(),
        native_logical_sha256=hashlib.sha256(encoded(right)).hexdigest(),
        first_difference=None, complete_semantic_objects_equal=left == right)
    for index, (a, b) in enumerate(zip(left["entries"], right["entries"])):
        if a != b:
            comparison["first_difference"] = dict(index=index, reference=a, native=b)
            break
    if comparison["first_difference"] is None and len(left["entries"]) != len(right["entries"]):
        comparison["first_difference"] = dict(index=min(len(left["entries"]), len(right["entries"])),
                                               reason="entry_count")
    return comparison


def run_case(root, output, index, case, commit):
    mode, scheduler, probe = case
    label = f"{index:02d}_{mode}_{scheduler}"+("_failure_probe" if probe else "")
    process_directory = output/"processes"/label
    process_directory.mkdir()
    case_output = output/"runs"/label
    command = [sys.executable, "-m", "tools.hcsn.direct_stem_20261227.hia_renewal.qualify_state_router_native",
               "--output", str(case_output), "--source-commit", commit, "--mode", mode, "--scheduler", scheduler]
    if probe:
        command.append("--failure-probe")
    durable_json(process_directory/"PROCESS_PLAN.json", dict(command=command, source_commit=commit,
        mode=mode, scheduler=scheduler, separate_failure_probe=probe,
        expected_native_scalar_calls=(2 if probe else 512) if mode == "native" else 0,
        expected_fixed_point_host_local_evaluations=0 if probe else 1024,
        timeout_seconds=600, fresh_child_process=True, automatic_retry=False))
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    result = error = None
    with (process_directory/"stdout.log").open("xb") as out, (process_directory/"stderr.log").open("xb") as err:
        try:
            result = subprocess.run(command, cwd=root, stdout=out, stderr=err, timeout=600,
                                    env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        except BaseException as exception:
            error = exception_record(exception)
        finally:
            for handle in (out, err):
                handle.flush()
                os.fsync(handle.fileno())
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    report = dict(label=label, mode=mode, scheduler=scheduler, separate_failure_probe=probe,
        command=command, returncode=None if result is None else result.returncode, exception=error,
        complete_child_and_log_wall_ns=time.perf_counter_ns()-started,
        wrapper_process_cpu_ns=time.process_time_ns()-cpu,
        child_user_cpu_seconds=after.ru_utime-before.ru_utime,
        child_system_cpu_seconds=after.ru_stime-before.ru_stime,
        stdout_bytes=(process_directory/"stdout.log").stat().st_size,
        stderr_bytes=(process_directory/"stderr.log").stat().st_size,
        case_output=str(case_output), process_output=str(process_directory),
        external_model_tokens=None, external_costs_complete=False)
    durable_json(process_directory/"PROCESS_RESULT.json", report)
    return report


def inspect_case(process, commit):
    require(process["returncode"] == 0 and process["exception"] is None,
            "registered child failed; no automatic retry or replacement case")
    directory = Path(process["case_output"])
    report, raw = control(directory/"QUALIFICATION.json")
    require(report["passed"] and report["source_commit"] == commit and
            (report["mode"], report["scheduler"], report["separate_failure_probe"]) ==
            (process["mode"], process["scheduler"], process["separate_failure_probe"]),
            "case result identity")
    mode, probe = process["mode"], process["separate_failure_probe"]
    scalar = 2 if probe else 512
    actual = sum(item["retention"]["invocations_observed"] for item in report["native_returns"])
    require(actual == (scalar if mode == "native" else 0), "native prefix invocation denominator")
    require(sum(item["retention"]["returns_observed"] for item in report["native_returns"]) == actual,
            "native prefix complete returns")
    if probe:
        require(report["publications"] == 0 and report["exact_preserved_snapshot"]["poisoned"]
                and report["main_native_scalar_calls"] == 0 and report["separate_probe_native_scalar_calls"] == 2,
                "separate failed-batch scope")
    else:
        observed = report["observed"]
        require(report["updates_by_cell"] == [64]*4 and
                observed["transition_attempts"] == observed["transitions_returned"] ==
                (256 if process["scheduler"] == "serial" else 128)
                and observed["local_blocks_in_returned_transitions"] == 256
                and observed["independently_checked_blocks"] == 256
                and observed["integer_check_attempts"] == observed["integer_checks_returned"] == 256
                and report["fixed_point"]["metrics"]["local_evaluations_in_returned_picard_outputs"] == 1024,
                "fixed registered main denominator")
        require(report["terminal"]["terminal_target_pass"] and
                report["terminal"]["interval_readback_consistent"], "terminal observations")
    semantic, semantic_raw = read_trace(directory/"SEMANTIC.json")
    require(hashlib.sha256(semantic_raw).hexdigest() == report["semantic_trace"]["sha256"]
            and len(semantic_raw) == report["semantic_trace"]["bytes"], "full retained semantic bytes")
    return dict(label=process["label"], native_scalar_invocations=actual,
        fixed_point_host_local_evaluations=0 if probe else 1024,
        main_backend_pairs=0 if probe else 256,
        reference_backend_host_local_evaluations=256 if mode == "integer_reference" and not probe else 0,
        independent_expected_host_local_evaluations=report["independent_expected_host_local_evaluations"],
        qualification_bytes=len(raw), qualification_sha256=hashlib.sha256(raw).hexdigest(),
        semantic_entries=len(semantic["entries"]), passed=True)


def run(output, commit):
    require_unoptimized()
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    (output/"processes").mkdir()
    (output/"runs").mkdir()
    root = Path(__file__).resolve().parents[4]
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    attempted, processes, checks, comparisons = [], [], [], []
    try:
        sources = source_package(root, commit)
        durable_json(output/"SUITE_PLAN.json", dict(schema="hepta.hcsn.state-router.hybrid-suite-plan.v1",
            source_commit=commit, cases=CASES, sources=sources,
            main_native_scalar_calls=1024, separate_failure_probe_native_scalar_calls=2,
            fixed_point_host_local_evaluations=4096, reference_backend_host_local_evaluations=512,
            independent_expected_host_local_evaluations=1024, source_root=str(root),
            python=sys.version, platform=platform.platform(), fresh_child_per_case=True,
            case_failure="stop; retain pending case list; never rerun to replace failure",
            same_host_suite=True, performance_speedup_claim=False))
        for index, case in enumerate(CASES):
            attempted.append(dict(index=index, case=case))
            process = run_case(root, output, index, case, commit)
            processes.append(process)
            checks.append(inspect_case(process, commit))
        for reference_index, native_index in ((0, 2), (1, 3)):
            reference = Path(processes[reference_index]["case_output"])
            native = Path(processes[native_index]["case_output"])
            comparison = compare_trace_files(reference/"SEMANTIC.json", native/"SEMANTIC.json")
            reference_plan, _ = control(reference/"PLAN.json")
            native_plan, _ = control(native/"PLAN.json")
            comparison.update(scheduler=processes[reference_index]["scheduler"],
                reference_directory=str(reference), native_directory=str(native),
                owner_correspondence=dict(reference=reference_plan["actual_owner_label"],
                                          native=native_plan["actual_owner_label"]),
                raw_timing_and_owner_records_retained=True)
            comparisons.append(comparison)
            durable_json(output/("COMPARISON_"+comparison["scheduler"]+".json"), comparison)
            require(comparison["complete_semantic_objects_equal"], "full semantic trace mismatch")
        require(sum(check["native_scalar_invocations"] for check in checks[:4]) == 1024
                and checks[4]["native_scalar_invocations"] == 2
                and sum(check["fixed_point_host_local_evaluations"] for check in checks) == 4096
                and sum(check["reference_backend_host_local_evaluations"] for check in checks) == 512
                and sum(check["independent_expected_host_local_evaluations"] for check in checks) == 1024,
                "separate suite cost denominators")
        require(source_package(root, commit) == sources, "suite source changed")
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        result = dict(schema="hepta.hcsn.state-router.hybrid-suite.v1", passed=True, source_commit=commit,
            cases=checks, processes=processes, comparisons=comparisons,
            complete_suite_wall_ns=time.perf_counter_ns()-started,
            suite_wrapper_process_cpu_ns=time.process_time_ns()-cpu,
            child_user_cpu_seconds=after.ru_utime-before.ru_utime,
            child_system_cpu_seconds=after.ru_stime-before.ru_stime,
            main_native_scalar_calls=1024, separate_failure_probe_native_scalar_calls=2,
            fixed_point_host_local_evaluations=4096, reference_backend_host_local_evaluations=512,
            independent_expected_host_local_evaluations=1024, host_local_evaluations_in_counted_functions=5632,
            host_count_scope="integer evaluator calls; other arithmetic remains in complete measured costs",
            native_calls_in_development_tests=0,
            external_model_tokens=None, external_costs_complete=False,
            training_speed_claim=False, semantic_utility_measured=False)
        durable_json(output/"SUITE.json", result)
        return result
    except BaseException as error:
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        durable_json(output/"SUITE_FAILURE.json", dict(
            schema="hepta.hcsn.state-router.hybrid-suite-failure.v1", passed=False,
            source_commit=commit, exception=exception_record(error), processes=processes,
            attempted_cases=attempted, completed_case_checks=checks, comparisons=comparisons,
            unattempted_cases=CASES[len(attempted):],
            uncertain_case_internal_work="consult retained case native prefixes/FAILURE; never infer zero from child failure",
            complete_suite_wall_ns=time.perf_counter_ns()-started,
            suite_wrapper_process_cpu_ns=time.process_time_ns()-cpu,
            child_user_cpu_seconds=after.ru_utime-before.ru_utime,
            child_system_cpu_seconds=after.ru_stime-before.ru_stime, automatic_retry=False))
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    result = run(args.output, args.source_commit)
    print(json.dumps(dict(passed=result["passed"], source_commit=args.source_commit,
        main_native_scalar_calls=result["main_native_scalar_calls"],
        separate_failure_probe_native_scalar_calls=result["separate_failure_probe_native_scalar_calls"],
        fixed_point_host_local_evaluations=result["fixed_point_host_local_evaluations"],
        complete_suite_wall_ns=result["complete_suite_wall_ns"]), sort_keys=True))
