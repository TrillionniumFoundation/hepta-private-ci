"""Actual single-child supervisor for the fixed pure-QP qualification."""
import time
STARTED=time.monotonic()
import argparse
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import traceback
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from checked_io import report_error,write_all,write_json
from outer_support import checked_manifest,copy_members,preserve,record


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--published-commit",required=True)
    parser.add_argument("--executor-manifest",required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    os.umask(0o077)
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    status=1;errors=[];failure=None;process=None;execution={};preservation=None
    try:
        here=Path(__file__).resolve().parent
        ef=checked_manifest(here,"EXECUTOR_MANIFEST.json",args.executor_manifest)
        plan=json.loads((here/"PLAN_FIXED.json").read_bytes())
        if not re.fullmatch(r"[0-9a-f]{40}",args.published_commit):
            raise ValueError("An actual full published commit is required")
        source=here.parent
        sf=checked_manifest(source,"SOURCE_MANIFEST.json",plan["source_manifest"])
        snapshot=copy_members(source,out/"source_snapshot",sf,"SOURCE_MANIFEST.json")
        copy_members(here,out/"executor_snapshot",ef,"EXECUTOR_MANIFEST.json")
        command=[sys.executable,"-I","-S","-B",str(snapshot/"run_qp.py"),
            "--published-commit",args.published_commit,"--source-manifest",plan["source_manifest"],
            "--output",str(out/"science")]
        environment=dict(os.environ)
        for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
            environment[name]="1"
        environment["PYTHONDONTWRITEBYTECODE"]="1"
        admission={"role":"qualify","published_commit":args.published_commit,
            "source_manifest":plan["source_manifest"],"executor_manifest":args.executor_manifest,
            "source_checked_before_child_import":True,"command":command,
            "source_snapshot":str(snapshot),"automatic_retry":False,
            "child_wait_seconds":plan["child_wait_seconds"],
            "new_model_calls":0,"retained_data_reads":0,
            "parent_io_and_scheduling_not_hard_realtime":True}
        write_json(out/"OUTER_ADMISSION.json",admission)
        with (out/"stdout.bin").open("xb",buffering=0) as stdout,(out/"stderr.bin").open("xb",buffering=0) as stderr:
            process=subprocess.Popen(command,cwd=snapshot,env=environment,
                                     stdout=stdout,stderr=stderr,start_new_session=True)
            launched=time.monotonic()
            execution={"pid":process.pid,"launched":True,"child_returncode":None,
                "timed_out":False,"source_manifest":plan["source_manifest"],
                "executor_manifest":args.executor_manifest,"published_commit":args.published_commit}
            try:process.wait(timeout=plan["child_wait_seconds"])
            except subprocess.TimeoutExpired:
                execution["timed_out"]=True
                try:os.killpg(process.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                process.wait()
            execution["child_returncode"]=process.returncode
            execution["popen_wait_elapsed_seconds"]=time.monotonic()-launched
            stdout.flush();os.fsync(stdout.fileno());stderr.flush();os.fsync(stderr.fileno())
        execution["qualification_passed"]=False
        if process.returncode!=0 or execution["timed_out"]:
            raise RuntimeError("Unique first child failed or timed out")
        manifest=record(out/"science/FILE_MANIFEST.json")
        checked_manifest(out/"science","FILE_MANIFEST.json",manifest["sha256"])
        result=json.loads((out/"science/data/RESULT.json").read_bytes())
        cp=json.loads((out/"science/PROCESS.json").read_bytes())
        ca=json.loads((out/"science/ADMISSION.json").read_bytes())
        fm=json.loads((out/"science/FILE_MANIFEST.json").read_bytes())
        write_json(out/"CHILD_CONTROLS_READBACK.json",{"result":result,"process":cp,
            "admission":ca,"manifest":manifest,"manifest_finalization_errors":fm.get("finalization_errors")})
        if (result.get("passed") is not True or result.get("role")!="qualify"
                or result.get("source_manifest")!=plan["source_manifest"]
                or result.get("published_commit")!=args.published_commit
                or result.get("fixed_cases")!=49 or result.get("successful_column_solves")!=103
                or result.get("independent_reference_counts",{}).get("face_attempts")!=213
                or cp.get("status")!="PASSED" or cp.get("error","missing") is not None
                or cp.get("finalization_errors")!=[] or fm.get("finalization_errors")!=[]
                or (out/"science/FAILURE.json").exists()):
            raise ValueError("Complete qualification outcome or finalization differs")
        if (ca.get("source_manifest")!=plan["source_manifest"] or ca.get("published_commit")!=args.published_commit
                or ca.get("role")!="qualify" or ca.get("python_sha256")!=plan["python_sha256"]
                or ca.get("requested_limits")!=plan["child_limits"]
                or ca.get("actual_limits")!=plan["child_limits"]
                or not isinstance(ca.get("affinity"),list) or len(ca["affinity"])!=1
                or set(ca.get("thread_variables",{}).values())!={"1"}):
            raise ValueError("Actual child source/environment/limits differ")
        execution.update(qualification_passed=True,child_manifest=manifest)
        status=0
    except BaseException as exc:
        status=1
        failure={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
        try:write_json(out/"OUTER_FAILURE.json",failure)
        except BaseException as e:report_error(errors,"outer_failure_record",e)
    finally:
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid,signal.SIGKILL);process.wait()
                execution["child_returncode"]=process.returncode
            except BaseException as e:report_error(errors,"emergency_cleanup",e)
        execution.update(outer_elapsed_seconds=time.monotonic()-STARTED,
                         errors=list(errors),automatic_retry=False)
        try:write_json(out/"EXECUTION.json",execution)
        except BaseException as e:report_error(errors,"execution_record",e)
        try:preservation=preserve(out,out.with_suffix(".original.zip"),32<<20)
        except BaseException as e:report_error(errors,"independent_archive_attempt",e)
        try:write_json(out.with_suffix(".RECEIPT.json"),{"execution":execution,"failure":failure,
            "archive":preservation,"finalization_errors":list(errors),
            "candidate_success_before_receipt":status==0})
        except BaseException as e:report_error(errors,"receipt_record",e)
    complete=(status==0 and not errors and preservation is not None
              and preservation["preservation_passed"] and preservation["within_fixed_cap"])
    try:write_all(1,(json.dumps({"success":complete,"archive":preservation,
                                "errors":errors},sort_keys=True)+"\n").encode())
    except BaseException:complete=False
    return 0 if complete else 1


if __name__=="__main__":
    sys.exit(main())
