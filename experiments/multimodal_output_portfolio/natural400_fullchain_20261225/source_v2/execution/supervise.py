"""New framed-retention child; unchanged scientific matrix and bounded resources."""
import time
ENTERED=time.monotonic()
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import traceback
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from checked_io import report_error,write_all,write_bytes,write_json
from outer_support import checked_manifest,copy_members,preserve,record
from natural400_identity import hex_id,sources,publication

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--commit",required=True)
    parser.add_argument("--executor-manifest",required=True)
    parser.add_argument("--publication",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    os.umask(0o077);root=args.output.resolve();root.mkdir(parents=True,exist_ok=False)
    child=None;plan=None;failure=None;errors=[];passed=False;archive=None
    execution={"child_started":False,"child_terminal":True,"child_returncode":None,
        "timed_out":False,"actual_counts_if_returned":None,"automatic_retry":False}
    try:
        hex_id(args.commit,40);hex_id(args.executor_manifest,64)
        here=Path(__file__).resolve().parent;source=here.parent
        ef=sources(here,"EXECUTOR_MANIFEST.json",args.executor_manifest)
        plan=json.loads((here/"PLAN_FIXED.json").read_bytes());policy=plan["resources"]
        sf=sources(source,"SOURCE_MANIFEST.json",plan["source_manifest"],allow_execution=True)
        pub=publication(args.publication,args.commit,plan["source_manifest"],
                        args.executor_manifest,source,here,sf,ef)
        write_bytes(root/"PUBLICATION.original.json",args.publication.read_bytes())
        snapshot=copy_members(source,root/"source",sf,"SOURCE_MANIFEST.json")
        copy_members(here,root/"executor",ef,"EXECUTOR_MANIFEST.json")
        command=[plan["python"],"-I","-B",str(snapshot/"run_first_qualification.py"),
            "--source-manifest",plan["source_manifest"],"--published-commit",args.commit,
            "--output",str(root/"science")]
        env=dict(os.environ)
        for key in plan["thread_variables"]:env[key]="1"
        env["PYTHONDONTWRITEBYTECODE"]="1"
        deadline=ENTERED+policy["outer_deadline_seconds"]
        write_json(root/"OUTER_ADMISSION.json",{
            "published_commit":args.commit,"source_manifest":plan["source_manifest"],
            "executor_manifest":args.executor_manifest,"publication":pub,
            "command":command,"policy":policy,"source_snapshot_preimport_verified":True,
            "entry_monotonic":ENTERED,"deadline_monotonic":deadline,
            "runtime_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
            "old_input_paths_accepted":False,"automatic_retry":False,
            "execution_profile":"normal authorized operator CPU; no Colab/Kaggle claim"})
        with (root/"stdout.raw").open("xb",buffering=0) as out,(root/"stderr.raw").open("xb",buffering=0) as err:
            remaining=deadline-time.monotonic()
            if remaining<=0:raise TimeoutError("Outer admission budget exhausted before launch")
            child=subprocess.Popen(command,cwd=snapshot,env=env,stdout=out,stderr=err,start_new_session=True)
            launched=time.monotonic()
            execution.update(child_started=True,child_terminal=False,pid=child.pid,
                             launched_monotonic=launched)
            write_json(root/"CHILD_STARTED.json",dict(execution))
            try:child.wait(timeout=min(policy["child_wait_seconds"],max(.001,deadline-time.monotonic())))
            except subprocess.TimeoutExpired:
                execution["timed_out"]=True
                try:os.killpg(child.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                child.wait(timeout=3)
            execution.update(child_terminal=child.poll() is not None,child_returncode=child.poll(),
                             child_wait_seconds=time.monotonic()-launched)
            out.flush();os.fsync(out.fileno());err.flush();os.fsync(err.fileno())
        if child.returncode!=0 or execution["timed_out"]:
            raise RuntimeError("First child failed/timed out; original prefix retained without retry")
        sm=record(root/"science/FILE_MANIFEST.json")
        checked_manifest(root/"science","FILE_MANIFEST.json",sm["sha256"])
        result=json.loads((root/"science/RESULT.json").read_bytes())
        process=json.loads((root/"science/PROCESS.json").read_bytes())
        admission=json.loads((root/"science/ADMISSION.json").read_bytes())
        receipt=json.loads((root/"science.RECEIPT.json").read_bytes())
        manifest=json.loads((root/"science/FILE_MANIFEST.json").read_bytes())
        before=json.loads((root/"science/ENVIRONMENT_BEFORE.json").read_bytes())
        after=json.loads((root/"science/ENVIRONMENT_AFTER.json").read_bytes())
        write_json(root/"CHILD_READBACK_BEFORE_ASSERT.json",{
            "result":result,"process":process,"admission":admission,"receipt":receipt,
            "science_file_manifest":sm})
        execution.update(science_file_manifest=sm,actual_counts_if_returned=result.get("actual_counts"))
        if (result.get("passed") is not True or result.get("fixed_fullchain_cases")!=31
                or result.get("unique_parameter_directions")!=17
                or result.get("finite_difference_comparisons")!=19
                or result.get("dynamic_complete_trees")!=39
                or result.get("static_complete_trees")!=3
                or result.get("complete_tree_vjp_calls")!=1
                or result.get("parameter_words")!=825327 or result.get("batch_size")!=2
                or result.get("fd_case_names")!=plan["fd_case_names"]
                or result.get("static_case_names")!=plan["static_case_names"]
                or result.get("refusal_case_names")!=plan["refusal_case_names"]
                or [row.get("case") for row in result.get("fd_cases",[])]!=plan["fd_case_names"]
                or [row.get("case") for row in result.get("static_cases",[])]!=plan["static_case_names"]
                or [row.get("case") for row in result.get("refusals",[])]!=plan["refusal_case_names"]
                or any(row.get("passed") is not True for key in ("fd_cases","static_cases","refusals")
                       for row in result.get(key,[]))
                or result.get("actual_call_totals")!=plan["expected_actual_call_totals"]
                or result.get("actual_counts",{}).get("arithmetic")!=plan["expected_arithmetic"]
                or result.get("actual_counts",{}).get("logging_errors")!=[]
                or result.get("actual_counts",{}).get("open_call_ids")!=[]
                or result.get("published_commit")!=args.commit
                or result.get("source_manifest")!=plan["source_manifest"]):
            raise ValueError("Actual fixed matrix/count/source result differs")
        storage=result.get("storage_gate",{})
        retained_storage=json.loads((root/"science/storage_qualification/RESULT.json").read_bytes())
        if (storage!=retained_storage or storage.get("passed") is not True
                or storage.get("case_names")!=plan["storage_case_names"] or storage.get("case_groups")!=len(plan["storage_case_names"])
                or any(row.get("passed") is not True for row in storage.get("cases",[]))):
            raise ValueError("Actual shared framed/Fraction storage qualification is not complete")
        if (admission.get("published_commit")!=args.commit
                or admission.get("source_manifest")!=plan["source_manifest"]
                or admission.get("limits",{}).get("requested_limits")!=policy["child_limits"]
                or admission.get("limits",{}).get("actual_limits")!=policy["child_limits"]
                or len(admission.get("limits",{}).get("affinity_after",[]))!=1
                or process.get("status")!="PASSED" or process.get("error","missing") is not None
                or process.get("finalization_errors")!=[] or manifest.get("inventory_errors")!=[]
                or receipt.get("passed") is not True or receipt.get("finalization_errors")!=[]
                or receipt.get("archive",{}).get("preservation_passed") is not True
                or receipt.get("archive",{}).get("within_fixed_cap") is not True
                or record(root/"science.original.zip")!=receipt["archive"]["archive_record"]
                or (root/"science/FAILURE.json").exists()):
            raise ValueError("Complete process/resource/archive outcome differs")
        if (before.get("runtime_job_id")!=admission.get("runtime_job_id")
                or after.get("runtime_job_id")!=before.get("runtime_job_id")
                or after.get("all_before_files_unchanged") is not True
                or len(before.get("process",{}).get("affinity",[]))!=1
                or before["process"]["affinity"]!=after.get("process",{}).get("affinity")
                or before.get("process",{}).get("nice")!=15
                or after.get("process",{}).get("nice")!=15):
            raise ValueError("Actual same-process environment continuity differs")
        if any(result.get(k)!=0 for k in ("foundation_encoder_calls","old_bank_reads",
                "actual_supervised_target_reads","parameter_updates","actual_reward_calls",
                "rust_executions","hia_calls","codec_calls","old_input_head_composition_qualifications_replayed")):
            raise ValueError("This frozen synthetic role cannot add external science")
        if (process.get("actual_counts")!=result["actual_counts"]
                or receipt.get("process")!=process or process.get("setup_actual")!={
                    "numpy_import_attempted":True,"numpy_import_returned":True,
                    "numerical_module_import_attempted":True,"numerical_module_import_returned":True,
                    "fixture_build_attempted":1,"fixture_build_returned":1,
                    "storage_gate_attempted":1,"storage_gate_returned":1}):
            raise ValueError("Returned process/count continuity differs")
        if (result.get("forward_batched_ticks")!=12480 or result.get("forward_sample_ticks")!=24960
                or result.get("actual_complete_head_calculations")!=822
                or result.get("actual_complete_head_blocks")!=3288
                or result.get("actual_head_block_examples")!=6576
                or len(result.get("readback_rows",[]))!=45
                or result.get("fixed_linear_critic_is_not_the_recursive_NDU_objective") is not True
                or result.get("IEEE_global_or_natural_quality_claim") is not False):
            raise ValueError("Returned complete fullchain scope differs")
        kernel_original=json.loads((root/"science/KERNEL_RESULT.original.json").read_bytes())
        relabelled=dict(kernel_original)
        old_zero=relabelled.pop("old_qualification_replays")
        for key,value in relabelled.items():
            if result.get(key)!=value:
                raise ValueError("Unchanged numerical qualifier result was altered")
        if old_zero!=0:
            raise ValueError("Original qualifier legacy replay field changed")
        if (result.get("execution_profile")!="hepta.natural400.fullchain.framed-retention.v2"
                or result.get("prior_execution_scope")!=plan["prior_execution_scope"]
                or result.get("is_fresh_complete_matrix_attempt_not_resume") is not True
                or "old_qualification_replays" in result):
            raise ValueError("Retained first failure and fresh-attempt scope differ")
        returned_by_role={k:v["returned"] for k,v in result["actual_counts"]["calls"].items() if v["returned"]}
        if result["actual_counts"].get("retained_by_role")!=returned_by_role:
            raise ValueError("Returned and acknowledged retained-role counts differ")
        passed=True
    except BaseException as caught:
        passed=False
        failure={"type":type(caught).__name__,"message":str(caught),"traceback":traceback.format_exc()}
        try:write_json(root/"OUTER_FAILURE.json",failure)
        except BaseException as e:report_error(errors,"outer_failure",e)
    finally:
        if child is not None and child.poll() is None:
            try:
                os.killpg(child.pid,signal.SIGKILL);child.wait(timeout=3)
            except BaseException as e:report_error(errors,"child_stop",e)
        execution.update(child_terminal=child is None or child.poll() is not None,
            child_returncode=None if child is None else child.poll(),
            science_passed=passed,error=failure,wall_before_archive_seconds=time.monotonic()-ENTERED,
            parent_IO_and_scheduling_not_hard_realtime=True)
        count_prefix=root/"science/ACTUAL_COUNTS.json"
        try:
            if count_prefix.is_file():
                info=record(count_prefix)
                if info["bytes"]>1048576:raise ValueError("Count prefix exceeds fixed metadata bound")
                execution["retained_count_prefix"]={"file":info,
                    "raw_value":json.loads(count_prefix.read_bytes()),
                    "prefix_is_not_a_success_claim":True}
        except BaseException as e:report_error(errors,"terminal_count_prefix",e)
        try:write_json(root/"EXECUTION.json",execution)
        except BaseException as e:report_error(errors,"execution_record",e)
        try:
            archive=preserve(root,root.parent/(root.name+".original.zip"),8<<30)
            errors.extend({"stage":"archive/"+x["stage"],"type":x["type"],"message":x["message"]}
                          for x in archive["errors"])
        except BaseException as e:
            report_error(errors,"archive_unexpected",e)
            archive={"preservation_passed":False,"within_fixed_cap":False}
        passed=(passed and failure is None and execution["child_terminal"] and not errors
                and archive["preservation_passed"] and archive["within_fixed_cap"])
        receipt={"passed":passed,"execution":execution,"archive":archive,
            "finalization_errors":list(errors),"total_wall_seconds":time.monotonic()-ENTERED,
            "actual_operator_terminal_and_complete_logs_are_still_required":True}
        try:write_json(root.parent/(root.name+".RECEIPT.json"),receipt)
        except BaseException as e:report_error(errors,"receipt_record",e);passed=False
        try:write_all(1,(json.dumps({"passed":passed,"archive":archive,
            "errors":errors,"total_wall_seconds":time.monotonic()-ENTERED},sort_keys=True)+"\n").encode())
        except BaseException as e:report_error(errors,"completion_stdout",e);passed=False
    return 0 if passed and not errors else 1

if __name__=="__main__":
    sys.exit(main())
