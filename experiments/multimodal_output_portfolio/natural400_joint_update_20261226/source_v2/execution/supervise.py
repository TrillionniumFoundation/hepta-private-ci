"""One original bounded natural400 training child; no automatic retry."""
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
    parser.add_argument("--bank-root",required=True)
    args=parser.parse_args()
    os.umask(0o077);root=args.output.resolve();root.mkdir(parents=True,exist_ok=False)
    child=None;plan=None;failure=None;errors=[];passed=False;archive=None
    execution={"child_started":False,"child_terminal":True,"child_returncode":None,
        "timed_out":False,"actual_counts_if_returned":None,"automatic_retry":False}
    try:
        hex_id(args.commit,40);hex_id(args.executor_manifest,64)
        if not Path(args.bank_root).is_absolute() or ".." in Path(args.bank_root).parts or str(Path(args.bank_root))!=args.bank_root:
            raise ValueError("Canonical original bank root argument required")
        here=Path(__file__).resolve().parent;source=here.parent
        ef=sources(here,"EXECUTOR_MANIFEST.json",args.executor_manifest)
        plan=json.loads((here/"PLAN_FIXED.json").read_bytes());policy=plan["resources"]
        sf=sources(source,"SOURCE_MANIFEST.json",plan["source_manifest"],allow_execution=True)
        pub=publication(args.publication,args.commit,plan["source_manifest"],
                        args.executor_manifest,source,here,sf,ef)
        write_bytes(root/"PUBLICATION.original.json",args.publication.read_bytes())
        snapshot=copy_members(source,root/"source",sf,"SOURCE_MANIFEST.json")
        copy_members(here,root/"executor",ef,"EXECUTOR_MANIFEST.json")
        command=[plan["python"],"-I","-B",str(snapshot/"run_first_training.py"),
            "--source-manifest",plan["source_manifest"],"--published-commit",args.commit,
            "--output",str(root/"science"),"--bank-root",args.bank_root]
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
            "old_input_paths_accepted":True,"bank_root":args.bank_root,
            "bank_manifest_sha256":plan["bank_manifest_sha256"],"automatic_retry":False,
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
        phase=result.get("phase")
        if phase not in ("restore","feasible"):raise ValueError("Returned phase")
        matrix=result.get("matrix",{})
        expected=dict(plan["expected_calls"])
        if phase=="feasible":expected["c0_reverse"]=40
        measured={**plan["expected_measured"],
                  "c0_scalar_reverses_returned":80 if phase=="feasible" else 0}
        observed={}
        counts=result.get("actual_counts",{})
        for key,row in counts.get("calls",{}).items():
            label=key.split(":",1)[1];dest=observed.setdefault(label,{k:0 for k in row})
            for k,v in row.items():dest[k]+=v
        expected_rows={label:{"requested":n,"attempted":n,"returned":n,"failed":0,"refused_before_call":0}
                       for label,n in expected.items()}
        if (result.get("passed") is not True or observed!=expected_rows
            or matrix.get("actual_call_totals")!=observed or matrix.get("mismatches")!={}
            or matrix.get("expected_calls")!=expected or matrix.get("actual_measured")!=measured
            or counts.get("measured_after_complete_retention")!=measured
            or counts.get("arithmetic")!={"batch_word_comparison_attempted":30,"batch_word_comparison_returned":30}
            or matrix.get("actual_bank_reads")!=plan["expected_bank_reads"]
            or counts.get("logging_errors")!=[] or counts.get("open_call_ids")!=[]
            or result.get("published_commit")!=args.commit or result.get("source_manifest")!=plan["source_manifest"]):
            raise ValueError("Actual complete bounded training matrix differs")
        pure=result.get("pure_qualification",{})
        saved_pure=json.loads((root/"science/PURE_GATE_RETURN_BEFORE_ASSERT.json").read_bytes())
        if (pure!=saved_pure or pure.get("passed") is not True or pure.get("groups")!=6
            or pure.get("case_names")!=plan["pure_case_names"]
            or [r.get("case") for r in pure.get("cases",[])]!=plan["pure_case_names"]
            or any(r.get("passed") is not True for r in pure["cases"])
            or any(pure.get(k)!=0 for k in ("models","bank_reads","Gaussian_draws","old_storage_qualification_replays"))):
            raise ValueError("Actual new pure gate differs")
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
            raise ValueError("Actual process/resource/archive outcome differs")
        if (before.get("runtime_job_id")!=admission.get("runtime_job_id")
            or after.get("runtime_job_id")!=before.get("runtime_job_id")
            or after.get("all_before_files_unchanged") is not True
            or len(before.get("process",{}).get("affinity",[]))!=1
            or before["process"]["affinity"]!=after.get("process",{}).get("affinity")
            or before.get("process",{}).get("nice")!=15 or after.get("process",{}).get("nice")!=15):
            raise ValueError("Actual same-process environment continuity differs")
        if (any(result.get(k)!=0 for k in ("foundation_encoder_calls","Rust_executions","HIA_calls","old_qualification_replays"))
            or any(result.get(k) is not False for k in ("eval_used_for_choice","independent_unseen_eval_claim",
                "natural_population_quality_guarantee","unbiased_gradient_claim","matched_static_training_control_run",
                "lazy_native_inference_claim"))
            or type(result.get("parameter_updates")) is not int or result["parameter_updates"] not in (0,1)
            or admission.get("bank_root")!=args.bank_root
            or admission.get("bank_manifest_sha256")!=plan["bank_manifest_sha256"]):
            raise ValueError("Returned actual scope differs")
        setup={"numpy_import_attempted":True,"numpy_import_returned":True,
               "numerical_module_import_attempted":True,"numerical_module_import_returned":True,
               "pure_gate_attempted":1,"pure_gate_returned":1,"training_attempted":1,"training_returned":1}
        if (process.get("actual_counts")!=counts or receipt.get("process")!=process
            or process.get("setup_actual")!=setup or result.get("setup_actual")!=setup
            or len(result.get("trial_summaries",[]))!=3 or len(result.get("choice",{}).get("rows",[]))!=9
            or result.get("bank",{}).get("target_reads")!=64
            or result.get("bank",{}).get("new_foundation_forwards")!=0):
            raise ValueError("Process/count/update continuity differs")
        returned={k:v["returned"] for k,v in counts["calls"].items() if v["returned"]}
        if counts.get("retained_by_role")!=returned:raise ValueError("Returned/retained mismatch")
        choice=json.loads((root/"science/CHOICE_BEFORE_EVAL.json").read_bytes())
        if (choice!=result["choice"] or record(root/"science/CHOICE_BEFORE_EVAL.json")["sha256"]!=result["choice_sha256"]
            or choice["parameter_updates"]!=result["parameter_updates"]
            or choice["eval_used_for_choice"] is not False):
            raise ValueError("Complete immutable pre-eval choice differs")
        checkpoint_rows=[("initial_checkpoint",result["checkpoints"]["initial"])]
        checkpoint_rows.extend(("trial_checkpoint"+str(i),row) for i,row in enumerate(result["checkpoints"]["trials"]))
        checkpoint_rows.extend((("accepted_training_checkpoint",result["checkpoints"]["training"]),
                                ("deployment_checkpoint",result["checkpoints"]["deployment"])))
        if len(checkpoint_rows)!=6:raise ValueError("Six complete original checkpoints required")
        for name,row in checkpoint_rows:
            if (record(root/"science/checkpoints"/(name+".npz"))!={k:row[k] for k in ("bytes","sha256")}
                or row.get("parameter_words")!=825327 or row.get("frozen_kernel_words")!=32
                or row.get("optimizer_state_words")!=0):
                raise ValueError("Original checkpoint archive identity differs")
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
            archive=preserve(root,root.parent/(root.name+".original.zip"),12<<30)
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
