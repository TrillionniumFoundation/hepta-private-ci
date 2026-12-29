"""One fixed two-round static8 child; original pure18 readback, never replay."""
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
from outer_support import copy_members,preserve,record
from natural400_identity import hex_id,sources,publication
from nci_success import verify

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
        if (not Path(args.bank_root).is_absolute() or ".." in Path(args.bank_root).parts
                or str(Path(args.bank_root))!=args.bank_root):
            raise ValueError("Canonical original bank path")
        here=Path(__file__).resolve().parent;source=here.parent
        ef=sources(here,"EXECUTOR_MANIFEST.json",args.executor_manifest)
        plan=json.loads((here/"PLAN_FIXED.json").read_bytes());policy=plan["resources"]
        if plan.get("schema")!="hepta.natural400.image-coordinate-real8.executor-plan.v1":
            raise ValueError("Exact fixed coordinate executor schema")
        protocol=json.loads((source/"PROTOCOL.json").read_bytes())
        if (protocol.get("schema")!="hepta.natural400.image-coordinate-real8.pilot-protocol.v1"
                or protocol.get("profile")+".result"!=plan["result_schema"]
                or protocol.get("resources")!=policy
                or protocol["input"]["bank_root"]!=plan["bank_root"]
                or protocol["input"]["bank_sha256"]!=plan["bank_manifest_sha256"]
                or protocol["input"]["binding_file"]!=plan["binding_file"]
                or protocol["input"]["binding_canonical_sha256"]!=plan["binding_canonical_sha256"]
                or protocol["input"]["selected_binding_file"]!=plan["selected_binding_file"]
                or protocol["input"]["selected_binding_canonical_sha256"]!=plan["selected_binding_canonical_sha256"]
                or protocol["input"]["pure18_binding_file"]!=plan["pure18_binding_file"]
                or protocol["input"]["current_selected_owner"]!=plan["starting_selected_owner"]):
            raise ValueError("Source protocol and executor plan differ")
        if args.bank_root!=plan["bank_root"]: raise ValueError("Fixed original bank root required")
        if (root.name!=plan["output_name"] or str(root.parent)!=plan["owned_work_root"]
                or plan["automatic_retry"] is not False):
            raise ValueError("Unique fixed output and no-retry plan")
        sf=sources(source,"SOURCE_MANIFEST.json",plan["source_manifest"],allow_execution=True)
        pub=publication(args.publication,args.commit,plan["source_manifest"],
                        args.executor_manifest,source,here,sf,ef)
        write_bytes(root/"PUBLICATION.original.json",args.publication.read_bytes())
        snapshot=copy_members(source,root/"source",sf,"SOURCE_MANIFEST.json")
        copy_members(here,root/"executor",ef,"EXECUTOR_MANIFEST.json")
        command=[plan["python"],"-I","-B",str(snapshot/"run_pilot.py"),
            "--source-manifest",plan["source_manifest"],"--published-commit",args.commit,
            "--output",str(root/"science"),"--bank-root",args.bank_root]
        env=dict(os.environ)
        for key in plan["thread_variables"]: env[key]="1"
        env["PYTHONDONTWRITEBYTECODE"]="1"
        deadline=ENTERED+policy["outer_deadline_seconds"]
        write_json(root/"OUTER_ADMISSION.json",{
            "published_commit":args.commit,"source_manifest":plan["source_manifest"],
            "executor_manifest":args.executor_manifest,"publication":pub,
            "command":command,"policy":policy,"source_snapshot_preimport_verified":True,
            "entry_monotonic":ENTERED,"deadline_monotonic":deadline,
            "runtime_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
            "bank_root":args.bank_root,"bank_manifest_sha256":plan["bank_manifest_sha256"],
            "C_binding":plan["binding_file"],"selected_binding":plan["selected_binding_file"],
            "pure18_binding":plan["pure18_binding_file"],"automatic_retry":False,
            "execution_profile":"normal authorized CPU; no cloud allocation or training claim"})
        with (root/"stdout.raw").open("xb",buffering=0) as out,(root/"stderr.raw").open("xb",buffering=0) as err:
            remaining=deadline-time.monotonic()
            if remaining<=0: raise TimeoutError("Admission/wait deadline before launch")
            child=subprocess.Popen(command,cwd=snapshot,env=env,stdout=out,stderr=err,start_new_session=True)
            launched=time.monotonic()
            execution.update(child_started=True,child_terminal=False,pid=child.pid,launched_monotonic=launched)
            write_json(root/"CHILD_STARTED.json",dict(execution))
            try: child.wait(timeout=min(policy["child_wait_seconds"],max(.001,deadline-time.monotonic())))
            except subprocess.TimeoutExpired:
                execution["timed_out"]=True
                try: os.killpg(child.pid,signal.SIGKILL)
                except ProcessLookupError: pass
                child.wait(timeout=3)
            execution.update(child_terminal=child.poll() is not None,child_returncode=child.poll(),
                             child_wait_seconds=time.monotonic()-launched)
            out.flush();os.fsync(out.fileno());err.flush();os.fsync(err.fileno())
        if child.returncode!=0 or execution["timed_out"]:
            raise RuntimeError("First pilot child failed/timed out; retained without retry")
        returned=verify(root,plan,args.commit,args.bank_root)
        write_json(root/"CHILD_READBACK_BEFORE_ASSERT.json",returned)
        execution.update(science_file_manifest=returned["science_file_manifest"],
            actual_counts_if_returned=returned["result"]["actual_counts"],
            accepted=returned["accepted"],selected_owner_identity=returned["selected_owner_identity"])
        passed=True
    except BaseException as caught:
        passed=False
        failure={"type":type(caught).__name__,"message":str(caught),"traceback":traceback.format_exc()}
        try: write_json(root/"OUTER_FAILURE.json",failure)
        except BaseException as e: report_error(errors,"outer_failure",e)
    finally:
        if child is not None and child.poll() is None:
            try: os.killpg(child.pid,signal.SIGKILL);child.wait(timeout=3)
            except BaseException as e: report_error(errors,"child_stop",e)
        execution.update(child_terminal=child is None or child.poll() is not None,
            child_returncode=None if child is None else child.poll(),science_passed=passed,
            error=failure,wall_before_archive_seconds=time.monotonic()-ENTERED,
            parent_IO_and_scheduling_not_hard_realtime=True)
        prefix=root/"science/ACTUAL_COUNTS.json"
        try:
            if prefix.is_file():
                info=record(prefix)
                if info["bytes"]>1<<20: raise ValueError("Bounded count prefix")
                execution["retained_count_prefix"]={"file":info,"raw_value":json.loads(prefix.read_bytes()),
                    "prefix_is_not_success":True}
        except BaseException as e: report_error(errors,"count_prefix",e)
        try: write_json(root/"EXECUTION.json",execution)
        except BaseException as e: report_error(errors,"execution_record",e)
        try:
            cap=plan["resources"]["outer_archive_cap"] if plan else 2<<30
            archive=preserve(root,root.parent/(root.name+".original.zip"),cap)
            errors.extend({"stage":"archive/"+x["stage"],"type":x["type"],"message":x["message"]}
                          for x in archive["errors"])
        except BaseException as e:
            report_error(errors,"archive_unexpected",e)
            archive={"preservation_passed":False,"within_fixed_cap":False}
        passed=(passed and failure is None and execution["child_terminal"] and not errors
                and archive["preservation_passed"] and archive["within_fixed_cap"])
        receipt={"passed":passed,"execution":execution,"archive":archive,
            "finalization_errors":list(errors),"total_wall_seconds":time.monotonic()-ENTERED,
            "normal_operator_terminal_and_complete_logs_still_required":True,
            "rejected_candidate_is_not_process_failure":True}
        try: write_json(root.parent/(root.name+".RECEIPT.json"),receipt)
        except BaseException as e: report_error(errors,"receipt",e);passed=False
        try: write_all(1,(json.dumps({"passed":passed,"archive":archive,"errors":errors},sort_keys=True)+"\n").encode())
        except BaseException as e: report_error(errors,"completion_stdout",e);passed=False
    return 0 if passed and not errors else 1

if __name__=="__main__": sys.exit(main())
