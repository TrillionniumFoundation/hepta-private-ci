"""Continue only three unattempted faults; preserve the original failed process suite."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import sys
import time
import zipfile

from .native_renewal import durable_json, exception_record, require, require_unoptimized
from .process_reference import ARCHIVE_BYTES, ARCHIVE_SHA, frozen_bytes
from .qualify_state_router_process import measured, require_process_sources
from .run_state_router_process_suite import inspect_case, run_case
from .state_router_native_support import source_package

OLD_SOURCE = "7ffa72b513ad05dc38b872f08d0aab4eba1fbf08"
OLD_BYTES = 9046140
OLD_SHA = "80d0ac9b72d037727f2d6e2d994dc60a2f9d52d5cbbea59fad2e4f064e55bcaf"
FIXED_RUNNER_SHA = "695d520c5857acc9559495ad6a103aba8edbc26102de10f290966ff5528a28c4"
PREFIX = "tools/hcsn/direct_stem_20261227/hia_renewal/"
RUNNER = PREFIX+"run_state_router_process_suite.py"
PROTOCOL = "research/cell_federation/hcsn_state_router/PARALLEL_CONTINUATION_PROTOCOL.json"
PROTOCOL_SHA = "79510c611d5fa04a4717e87c690650ee59bcc10a47aa7ba824846ed71627748f"
FAULTS = ("missing","duplicate","timeout")
ADDED = frozenset((PREFIX+"test_process_suite_readback.py",
    "research/cell_federation/hcsn_state_router/PARALLEL_READBACK_FIX.md",
    PROTOCOL,"research/cell_federation/hcsn_state_router/PARALLEL_CONTINUATION.md",
    PREFIX+"run_state_router_process_continuation.py",PREFIX+"test_process_continuation.py"))


def original_files(path):
    raw = frozen_bytes(path,OLD_BYTES,OLD_SHA,16*1024*1024)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        require(len(entries)==102 and len({x.filename for x in entries})==102
                and sum(x.file_size for x in entries)<=64*1024*1024
                and all(not x.is_dir() and x.file_size<=32*1024*1024
                    and not Path(x.filename).is_absolute() and ".." not in Path(x.filename).parts
                    for x in entries),"original process archive bounds")
        files = {x.filename:archive.read(x) for x in entries}
    manifest = control(files,"MANIFEST.json")
    require(set(files)==set(manifest["files"])|{"MANIFEST.json"}
            and manifest["source_commit"]==OLD_SOURCE and manifest["original_suite_passed"] is False
            and manifest["main_child_passed"] is True and manifest["main_native_scalar_returns"]==512
            and manifest["separate_probe_native_scalar_returns"]==0
            and manifest["unattempted_faults"]==list(FAULTS),"original process archive inventory")
    for name,item in manifest["files"].items():
        require(len(files[name])==item["bytes"] and hashlib.sha256(files[name]).hexdigest()==item["sha256"],
                "original process member binding")
    return files


def control(files,name):
    require(len(files[name])<=1024*1024,"continuation control bound")
    return json.loads(files[name])


def read_original_main(path,root,directory):
    """Read old artifacts and source bytes; no contract/worker/model construction."""
    began,cpu = time.perf_counter_ns(),time.process_time_ns()
    files = original_files(path)
    source = control(files,"source/FROZEN_SOURCE.json")
    require(source["source_commit"]==OLD_SOURCE and len(source["files"])==64
            and hashlib.sha256(files["source/FROZEN_SOURCE.json"]).hexdigest()==
                "de44f4ab5411a13169c20039a92a4c8c6b0445f2fa6963dc151819967bab5b0b",
            "original main complete source identity")
    unchanged = {}
    for name,item in source["files"].items():
        relative = Path(name)
        require(not relative.is_absolute() and ".." not in relative.parts,"original source relative path")
        old = files["source/"+name]
        require(len(old)==item["bytes"] and hashlib.sha256(old).hexdigest()==item["sha256"],
                "original source member differs")
        if name == RUNNER:
            frozen_bytes(root/relative,12505,FIXED_RUNNER_SHA,1024*1024)
        else:
            require(frozen_bytes(root/relative,item["bytes"],item["sha256"],1024*1024)==old,
                    "original scientific or worker source changed")
            unchanged[name] = item
    require(len(unchanged)==63 and RUNNER in source["files"],"exactly one corrected old file")
    failure = control(files,"registered-v1/SUITE_FAILURE.json")
    require(failure["passed"] is False and failure["source_commit"]==OLD_SOURCE
            and failure["attempted_cases"]==[dict(index=0,fault="none")]
            and failure["completed_case_checks"]==[] and failure["unattempted_cases"]==list(FAULTS)
            and len(failure["processes"])==1
            and failure["exception"]["message"]=="process semantic and natural overlap gates",
            "original suite remains failed at original main readback")
    audit = control(files,"first-run-audit-v1/AUDIT_RESULT.json")
    require(audit["audit_passed"] is True and audit["original_suite_passed"] is False
            and audit["main_child_passed"] is True and audit["posthoc_new_native_calls"]==0
            and audit["posthoc_new_Cell_evaluations"]==0,"original complete data audit")
    directory.mkdir()
    case = "registered-v1/runs/00_main/"
    names = [name for name in files if name.startswith(case) and
             (name[len(case):]=="QUALIFICATION.json" or name[len(case):].startswith("SEMANTIC."))]
    require(len(names)==7,"complete old main report and semantic files")
    for name in names:
        with (directory/name[len(case):]).open("xb") as handle:
            handle.write(files[name]);handle.flush();os.fsync(handle.fileno())
    with (directory/"ORIGINAL_SUITE_FAILURE.json").open("xb") as handle:
        handle.write(files["registered-v1/SUITE_FAILURE.json"]);handle.flush();os.fsync(handle.fileno())
    original_process = failure["processes"][0]
    checked = inspect_case(dict(original_process,case_output=str(directory)),OLD_SOURCE)
    require(checked["logical_sha256"]=="9ed7d5cc28f154024560bf0cf46f4efed16878431584c8b2ce0acd6656185f61"
            and checked["semantic_index_sha256"]=="8f9e3a2cca05657f1531d7c8efb99039cb53aef943af19f10aa0ff7295985e86"
            and checked["worker_native_returns"]==audit["native_prefixes"],
            "old main corrected complete readback")
    result = dict(original_source_commit=OLD_SOURCE,original_suite_passed=False,original_suite_exit_code=1,
        original_main_child_passed=True,original_main_rerun=False,posthoc_data_readback=True,
        old_main_check=checked,old_main_process=original_process,
        original_source_files=source["files"],unchanged_original_source_files=unchanged,
        corrected_old_file=dict(path=RUNNER,bytes=12505,sha256=FIXED_RUNNER_SHA),
        original_archive_bytes=OLD_BYTES,original_archive_sha256=OLD_SHA,
        original_suite_failure_sha256=hashlib.sha256(files["registered-v1/SUITE_FAILURE.json"]).hexdigest(),
        original_unattempted_faults=list(FAULTS),new_native_calls=0,new_Cell_evaluations=0,
        new_reference_backend_evaluations=0,new_fixed_point_local_evaluations=0,
        posthoc_readback_wall_ns=time.perf_counter_ns()-began,
        posthoc_readback_process_cpu_ns=time.process_time_ns()-cpu,
        paths_rebased_only_for_immutable_artifact_copies=True)
    durable_json(directory/"ORIGINAL_MAIN_READBACK.json",result)
    return result


def run(output,commit,original_archive,reference_archive):
    require_unoptimized()
    root = Path(__file__).resolve().parents[4]
    output = Path(output).resolve()
    output.mkdir(parents=True,exist_ok=False)
    (output/"processes").mkdir()
    (output/"runs").mkdir()
    original_archive,reference_archive = Path(original_archive).resolve(),Path(reference_archive).resolve()
    began,cpu = time.perf_counter_ns(),time.process_time_ns()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    sources = original = None
    phases,attempted,processes,checks = {},[],[],[]
    try:
        with measured(phases,"source_and_protocol_validation"):
            sources = source_package(root,commit)
            require_process_sources(root,sources)
            raw = frozen_bytes(root/PROTOCOL,6449,PROTOCOL_SHA,1024*1024)
            require(hashlib.sha256(raw).hexdigest()==PROTOCOL_SHA,"prospective continuation protocol")
            plan = json.loads(raw)
            require([x["fault"] for x in plan["remaining_cases"]]==list(FAULTS)
                    and plan["bounds"]["maximum_new_native_scalar_invocations"]==6
                    and plan["bounds"]["new_main_runs"]==0,"fixed remaining-case budget")
            frozen_bytes(reference_archive,ARCHIVE_BYTES,ARCHIVE_SHA,8*1024*1024)
        with measured(phases,"old_main_posthoc_artifact_readback"):
            original = read_original_main(original_archive,root,output/"reused-main")
            require(set(sources["manifest"]["files"])==set(original["original_source_files"])|ADDED
                    and len(sources["manifest"]["files"])==70,"complete 64 plus six continuation source inventory")
        durable_json(output/"CONTINUATION_PLAN.json",dict(
            schema="hepta.hcsn.process-probe-continuation-plan.v1",source_commit=commit,
            source_manifest_sha256=sources["manifest_sha256"],protocol_sha256=PROTOCOL_SHA,
            original_main_source_commit=OLD_SOURCE,original_archive_sha256=OLD_SHA,
            reference_archive_sha256=ARCHIVE_SHA,original_suite_passed=False,
            main_child_previously_passed=True,remaining_faults=FAULTS,
            planned_new_native_scalar_calls=6,new_main_runs=0,new_reference_backend_evaluations=0,
            new_fixed_point_local_evaluations=0,new_independent_integer_checks=0,
            automatic_retry=False,main_overlap_not_remeasured=True))
        for index,fault in enumerate(FAULTS,1):
            attempted.append(dict(original_index=index,fault=fault))
            with measured(phases,"case_"+fault):
                process = run_case(root,output,index,fault,commit,reference_archive)
                processes.append(process)
                checks.append(inspect_case(process,commit))
        require(sum(x["actual_native_scalar_returns"] for x in checks)==6
                and sum(x["actual_independent_integer_checks"] for x in checks)==0,
                "finite remaining probe denominators")
        with measured(phases,"source_and_input_final_recheck"):
            require(source_package(root,commit)==sources,"continuation source changed")
            frozen_bytes(original_archive,OLD_BYTES,OLD_SHA,16*1024*1024)
            frozen_bytes(reference_archive,ARCHIVE_BYTES,ARCHIVE_SHA,8*1024*1024)
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        result = dict(schema="hepta.hcsn.process-probe-continuation.v1",continuation_passed=True,
            source_commit=commit,protocol_sha256=PROTOCOL_SHA,
            original_main_source_commit=OLD_SOURCE,original_suite_passed=False,original_suite_exit_code=1,
            original_main_child_passed=True,original_main_rerun=False,
            original_main_native_scalar_returns=512,original_main_independent_integer_checks=256,
            new_probe_native_scalar_returns=6,new_independent_integer_checks=0,
            new_reference_backend_evaluations=0,new_fixed_point_local_evaluations=0,
            original_main_plus_continuation_native_returns=518,
            original_main_readback=original,cases=checks,processes=processes,phase_costs=phases,
            continuation_wall_ns_before_final_publication=time.perf_counter_ns()-began,
            wrapper_process_cpu_ns=time.process_time_ns()-cpu,
            OS_reaped_child_user_cpu_seconds=after.ru_utime-before.ru_utime,
            OS_reaped_child_system_cpu_seconds=after.ru_stime-before.ru_stime,
            OS_child_CPU_not_added_to_nested_worker_costs=True,nested_timings_not_summed=True,
            outer_job_includes_final_publication_and_exit=True,automatic_retry=False,
            main_overlap_not_remeasured=True,native_instruction_overlap_claim=False,
            training_speedup_claim=False,semantic_utility_measured=False,foundation_weights_trained=False)
        durable_json(output/"CONTINUATION.json",result)
        return result
    except BaseException as error:
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        durable_json(output/"CONTINUATION_FAILURE.json",dict(
            schema="hepta.hcsn.process-probe-continuation-failure.v1",continuation_passed=False,
            source_commit=commit,protocol_sha256=PROTOCOL_SHA,exception=exception_record(error),
            sources=sources,original_main_readback=original,original_main_source_commit=OLD_SOURCE,
            original_suite_passed=False,original_suite_exit_code=1,original_main_rerun=False,
            attempted_cases=attempted,processes=processes,completed_case_checks=checks,
            unattempted_faults=FAULTS[len(attempted):],phase_costs=phases,
            new_native_returns_confirmed_in_completed_qualifications=sum(x["actual_native_scalar_returns"] for x in checks),
            failed_or_incomplete_case_work_unknown=len(attempted)>len(checks),
            incomplete_case_work="read actual worker native prefixes; absent replies are not zero work",
            continuation_wall_ns_before_failure_publication=time.perf_counter_ns()-began,
            wrapper_process_cpu_ns=time.process_time_ns()-cpu,
            OS_reaped_child_user_cpu_seconds=after.ru_utime-before.ru_utime,
            OS_reaped_child_system_cpu_seconds=after.ru_stime-before.ru_stime,
            original_main_overlap_not_remeasured=True,automatic_retry=False))
        raise


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",required=True)
    parser.add_argument("--source-commit",required=True)
    parser.add_argument("--original-archive",required=True)
    parser.add_argument("--reference-archive",required=True)
    args=parser.parse_args()
    result=run(args.output,args.source_commit,args.original_archive,args.reference_archive)
    print(json.dumps(dict(continuation_passed=result["continuation_passed"],
        original_suite_passed=False,new_native_scalar_returns=result["new_probe_native_scalar_returns"],
        original_main_native_scalar_returns=512),sort_keys=True))
