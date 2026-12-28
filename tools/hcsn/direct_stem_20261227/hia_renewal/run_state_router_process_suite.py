"""Run exactly the registered main process case and three separate fault cases."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

from .native_renewal import durable_json, exception_record, require, require_unoptimized
from .process_owner import PARALLEL_PROTOCOL_SHA
from .process_reference import ARCHIVE_BYTES, ARCHIVE_SHA, LOGICAL_SHA, frozen_bytes
from .qualify_state_router_process import PARALLEL_PROTOCOL, require_process_sources
from .semantic_storage import _read, encoded, read_trace
from .state_router_native_support import source_package

CASES = ("none","missing","duplicate","timeout")


def stop_owned_group(process):
    """The caller registers only a newly created case session as owned."""
    require(type(process.pid) is int and process.pid > 0
            and getattr(process,"hepta_owned_session",None) == process.pid
            and process.pid not in (os.getpid(),os.getpgrp()),"owned fresh case session required")
    signals,errors = [],[]
    for sig,wait_seconds in ((signal.SIGTERM,5),(signal.SIGKILL,1)):
        try:
            os.killpg(process.pid,sig)
            signals.append(dict(signal=int(sig),group=process.pid,sent=True))
        except ProcessLookupError:
            signals.append(dict(signal=int(sig),group=process.pid,already_gone=True))
        except BaseException as error:
            errors.append(exception_record(error))
        if process.poll() is None:
            try:
                process.wait(timeout=wait_seconds)
            except BaseException as error:
                errors.append(exception_record(error))
    return dict(signals=signals,errors=errors,leader_returncode=process.poll(),
                incomplete_native_invocations_remain_unknown=True)


def run_case(root,output,index,fault,commit,reference):
    label = f"{index:02d}_"+("main" if fault=="none" else fault)
    directory = output/"processes"/label
    directory.mkdir()
    case_output = output/"runs"/label
    command = [sys.executable,"-m","tools.hcsn.direct_stem_20261227.hia_renewal.qualify_state_router_process",
        "--output",str(case_output),"--source-commit",commit,
        "--reference-archive",str(reference),"--fault",fault]
    durable_json(directory/"PROCESS_PLAN.json",dict(command=command,source_commit=commit,fault=fault,
        expected_native_scalar_calls=512 if fault=="none" else 2,timeout_seconds=600,
        fresh_session_and_case_process=True,automatic_retry=False))
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    began,cpu = time.perf_counter_ns(),time.process_time_ns()
    process = error = cleanup = None
    with (directory/"stdout.log").open("xb") as out,(directory/"stderr.log").open("xb") as err:
        try:
            process = subprocess.Popen(command,cwd=root,stdout=out,stderr=err,stdin=subprocess.DEVNULL,
                env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1"),start_new_session=True)
            process.hepta_owned_session = process.pid
            process.wait(timeout=600)
            if process.returncode != 0:
                cleanup = stop_owned_group(process)
        except BaseException as caught:
            error = exception_record(caught)
            if process is not None:
                cleanup = stop_owned_group(process)
        finally:
            for handle in (out,err):
                handle.flush()
                os.fsync(handle.fileno())
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = dict(label=label,fault=fault,command=command,
        pid=None if process is None else process.pid,
        returncode=None if process is None else process.poll(),exception=error,group_cleanup=cleanup,
        complete_case_process_and_log_wall_ns=time.perf_counter_ns()-began,
        wrapper_process_cpu_ns=time.process_time_ns()-cpu,
        OS_reaped_child_user_cpu_seconds=after.ru_utime-before.ru_utime,
        OS_reaped_child_system_cpu_seconds=after.ru_stime-before.ru_stime,
        OS_child_CPU_not_added_to_nested_worker_costs=True,
        stdout_bytes=(directory/"stdout.log").stat().st_size,
        stderr_bytes=(directory/"stderr.log").stat().st_size,
        case_output=str(case_output),process_output=str(directory),
        failed_child_does_not_mean_zero_work=True)
    durable_json(directory/"PROCESS_RESULT.json",result)
    return result


def inspect_case(process,commit):
    require(process["returncode"] == 0 and process["exception"] is None,
            "registered process case did not complete")
    directory = Path(process["case_output"])
    report,raw,_ = _read(directory/"QUALIFICATION.json",1024*1024)
    fault = process["fault"]
    require(report["passed"] is True and report["source_commit"] == commit and report["fault"] == fault
            and report["process_protocol_sha256"] == PARALLEL_PROTOCOL_SHA
            and report["actual_native_scalar_returns"] == (512 if fault=="none" else 2)
            and report["actual_independent_integer_checks"] == (256 if fault=="none" else 0)
            and report["actual_reference_backend_evaluations"] == report["new_fixed_point_local_evaluations"] == 0,
            "registered process qualification denominator")
    logical,index_raw = read_trace(directory/"SEMANTIC.json")
    logical_raw = encoded(logical)
    require(len(logical["entries"]) == (388 if fault=="none" else 1),"registered complete semantic count")
    if fault == "none":
        comparison = report["comparison"]
        require(comparison["scope"] == "actual_process_trajectory"
                and comparison["all_values_equal_after_typed_identity_mapping"] is True
                and comparison["compared_function_identities"] == 67
                and comparison["normalized_logical_sha256"] == LOGICAL_SHA
                and comparison["process_logical_sha256"] == hashlib.sha256(logical_raw).hexdigest()
                and report["parallel_observation"]["positive_overlap_batches"] >= 1
                and report["progress"]["main_numerical_checks_passed"] is True,
                "process semantic and natural overlap gates")
    else:
        require(report["owner_publications"] == 0 and report["poisoned"] is True
                and report["old_snapshot_and_histories_preserved"] is True,
                "process expected failure preserves original owner")
    return dict(fault=fault,qualification_bytes=len(raw),qualification_sha256=hashlib.sha256(raw).hexdigest(),
        actual_native_scalar_returns=report["actual_native_scalar_returns"],
        actual_independent_integer_checks=report["actual_independent_integer_checks"],
        semantic_entries=len(logical["entries"]),logical_bytes=len(logical_raw),
        logical_sha256=hashlib.sha256(logical_raw).hexdigest(),
        semantic_index_bytes=len(index_raw),semantic_index_sha256=hashlib.sha256(index_raw).hexdigest(),
        worker_native_returns=report["native_returns"],pool_control=report["pool_control"],
        parallel_observation=report.get("parallel_observation"),child_phase_costs=report["phase_costs"])


def run(output,commit,reference_archive):
    require_unoptimized()
    root = Path(__file__).resolve().parents[4]
    output = Path(output).resolve()
    output.mkdir(parents=True,exist_ok=False)
    (output/"processes").mkdir()
    (output/"runs").mkdir()
    reference = Path(reference_archive).resolve()
    began,cpu = time.perf_counter_ns(),time.process_time_ns()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    sources = None
    attempted,processes,checks = [],[],[]
    try:
        sources = source_package(root,commit)
        require_process_sources(root,sources)
        frozen_bytes(reference,ARCHIVE_BYTES,ARCHIVE_SHA,8*1024*1024)
        protocol_raw = (root/PARALLEL_PROTOCOL).read_bytes()
        require(hashlib.sha256(protocol_raw).hexdigest() == PARALLEL_PROTOCOL_SHA,
                "registered process suite protocol")
        protocol = json.loads(protocol_raw)
        require(protocol["main_measurement"]["main_native_scalar_calls"] == 512
                and protocol["failure_case_rules"]["planned_separate_native_scalar_calls"] == 6,
                "unchanged process suite total budget")
        durable_json(output/"SUITE_PLAN.json",dict(schema="hepta.hcsn.state-router.process-suite-plan.v1",
            source_commit=commit,source_manifest_sha256=sources["manifest_sha256"],
            process_protocol_sha256=PARALLEL_PROTOCOL_SHA,cases=CASES,
            expected_main_native_scalar_calls=512,expected_separate_probe_native_scalar_calls=6,
            expected_independent_host_integer_checks=256,new_reference_backend_evaluations=0,
            new_fixed_point_local_evaluations=0,reference_archive_sha256=ARCHIVE_SHA,
            reference_archive_bytes=ARCHIVE_BYTES,automatic_retry=False,
            original_five_case_status="failed; unchanged"))
        for index,fault in enumerate(CASES):
            attempted.append(dict(index=index,fault=fault))
            process = run_case(root,output,index,fault,commit,reference)
            processes.append(process)
            checks.append(inspect_case(process,commit))
        require(sum(item["actual_native_scalar_returns"] for item in checks) == 518
                and sum(item["actual_independent_integer_checks"] for item in checks) == 256,
                "complete finite process suite denominators")
        require(source_package(root,commit) == sources,"process suite source changed")
        frozen_bytes(reference,ARCHIVE_BYTES,ARCHIVE_SHA,8*1024*1024)
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        result = dict(schema="hepta.hcsn.state-router.process-suite.v1",passed=True,source_commit=commit,
            process_protocol_sha256=PARALLEL_PROTOCOL_SHA,cases=checks,processes=processes,
            actual_main_native_scalar_returns=checks[0]["actual_native_scalar_returns"],
            actual_separate_probe_native_scalar_returns=sum(item["actual_native_scalar_returns"] for item in checks[1:]),
            actual_independent_host_integer_checks=256,new_reference_backend_evaluations=0,
            new_fixed_point_local_evaluations=0,original_five_case_status="failed; unchanged",
            suite_wall_ns_before_final_publication=time.perf_counter_ns()-began,
            wrapper_process_cpu_ns=time.process_time_ns()-cpu,
            OS_reaped_child_user_cpu_seconds=after.ru_utime-before.ru_utime,
            OS_reaped_child_system_cpu_seconds=after.ru_stime-before.ru_stime,
            OS_child_CPU_not_added_to_nested_worker_costs=True,
            outer_job_includes_final_publication_and_exit=True,
            native_instruction_overlap_claim=False,training_speedup_claim=False,
            semantic_utility_measured=False,foundation_weights_trained=False)
        durable_json(output/"SUITE.json",result)
        return result
    except BaseException as error:
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        durable_json(output/"SUITE_FAILURE.json",dict(
            schema="hepta.hcsn.state-router.process-suite-failure.v1",passed=False,source_commit=commit,
            exception=exception_record(error),sources=sources,processes=processes,
            attempted_cases=attempted,completed_case_checks=checks,unattempted_cases=CASES[len(attempted):],
            uncertain_case_work="read actual worker native prefixes; absent replies are not zero work",
            suite_wall_ns_before_failure_publication=time.perf_counter_ns()-began,
            wrapper_process_cpu_ns=time.process_time_ns()-cpu,
            OS_reaped_child_user_cpu_seconds=after.ru_utime-before.ru_utime,
            OS_reaped_child_system_cpu_seconds=after.ru_stime-before.ru_stime,
            original_five_case_status="failed; unchanged",automatic_retry=False))
        raise


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",required=True)
    parser.add_argument("--source-commit",required=True)
    parser.add_argument("--reference-archive",required=True)
    args=parser.parse_args()
    report=run(args.output,args.source_commit,args.reference_archive)
    print(json.dumps(dict(passed=report["passed"],main_native=report["actual_main_native_scalar_returns"],
        separate_probe_native=report["actual_separate_probe_native_scalar_returns"],
        independent_host_integer_checks=report["actual_independent_host_integer_checks"]),sort_keys=True))
