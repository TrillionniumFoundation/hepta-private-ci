"""One authorized child and complete-prefix preservation; never a scientific retry."""
import time
STARTED=time.monotonic()
import argparse
import hashlib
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
from checked_io import report_error,write_all,write_bytes,write_json
from outer_support import checked_manifest,copy_members,preserve,record


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--role",choices=("qualify","diagnose"),required=True)
    p.add_argument("--published-commit",required=True)
    p.add_argument("--executor-manifest",required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--qualification-root",type=Path)
    p.add_argument("--qualification-manifest")
    args=p.parse_args()
    os.umask(0o077)
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    status=1;errors=[];failure=None;process=None;execution={};preservation=None
    try:
        here=Path(__file__).resolve().parent
        exec_files=checked_manifest(here,"EXECUTOR_MANIFEST.json",args.executor_manifest)
        plan=json.loads((here/"PLAN_FIXED.json").read_bytes())
        if not re.fullmatch(r"[0-9a-f]{40}",args.published_commit):
            raise ValueError("The actual full published Git commit is required")
        source=here.parent
        source_files=checked_manifest(source,"SOURCE_MANIFEST.json",plan["source_manifest"])
        snapshot=copy_members(source,out/"source_snapshot",source_files,"SOURCE_MANIFEST.json")
        copy_members(here,out/"executor_snapshot",exec_files,"EXECUTOR_MANIFEST.json")
        role=plan["roles"][args.role]
        command=[sys.executable,"-I","-S","-B",str(snapshot/"run_oracle.py"),
            "--role",args.role,"--published-commit",args.published_commit,
            "--source-manifest",plan["source_manifest"],"--output",str(out/"science")]
        if args.role=="qualify":
            if args.qualification_root is not None or args.qualification_manifest is not None:
                raise ValueError("Qualification has no retained input")
        else:
            if args.qualification_root is None or args.qualification_manifest is None:
                raise ValueError("Root-admitted complete first qualification is required")
            qual_files=checked_manifest(args.qualification_root,"FILE_MANIFEST.json",args.qualification_manifest)
            if len(qual_files)>128 or sum(x["bytes"] for x in qual_files.values())>64<<20:
                raise ValueError("Qualification retained-input cap")
            qualified=copy_members(args.qualification_root,out/"qualified_original",qual_files,"FILE_MANIFEST.json")
            data=Path(plan["original_archive"]).read_bytes()
            if {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}!=plan["original_archive_record"]:
                raise ValueError("The exact old failed archive differs")
            (out/"input").mkdir()
            write_bytes(out/"input/original_failed_run.zip",data)
            command += ["--original-archive",str(out/"input/original_failed_run.zip"),
                        "--qualification-root",str(qualified),
                        "--qualification-manifest",args.qualification_manifest]
        environment=dict(os.environ)
        for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
            environment[key]="1"
        environment["PYTHONDONTWRITEBYTECODE"]="1"
        admission={"role":args.role,"published_commit":args.published_commit,
            "source_manifest":plan["source_manifest"],"executor_manifest":args.executor_manifest,
            "source_snapshot":str(snapshot),"source_checked_before_child_import":True,
            "command":command,"automatic_retry":False,"new_model_calls":0,
            "requested_child_wait_seconds":role["child_wait_seconds"],
            "parent_io_and_scheduling_not_hard_realtime":True}
        write_json(out/"OUTER_ADMISSION.json",admission)
        with (out/"stdout.bin").open("xb",buffering=0) as stdout,(out/"stderr.bin").open("xb",buffering=0) as stderr:
            process=subprocess.Popen(command,cwd=snapshot,env=environment,stdout=stdout,stderr=stderr,start_new_session=True)
            launched=time.monotonic()
            execution={"pid":process.pid,"launched":True,"child_returncode":None,"timed_out":False,
                       "published_commit":args.published_commit,"source_manifest":plan["source_manifest"],
                       "executor_manifest":args.executor_manifest,"role":args.role}
            try:
                process.wait(timeout=role["child_wait_seconds"])
            except subprocess.TimeoutExpired:
                execution["timed_out"]=True
                try:os.killpg(process.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                process.wait()
            execution["child_returncode"]=process.returncode
            execution["popen_wait_elapsed_seconds"]=time.monotonic()-launched
            stdout.flush();os.fsync(stdout.fileno());stderr.flush();os.fsync(stderr.fileno())
        execution["science_passed"]=False
        if process.returncode!=0 or execution["timed_out"]:
            raise RuntimeError("The unique first child did not exit successfully")
        child_manifest=record(out/"science/FILE_MANIFEST.json")
        checked_manifest(out/"science","FILE_MANIFEST.json",child_manifest["sha256"])
        result=json.loads((out/"science/data/RESULT.json").read_bytes())
        child_process=json.loads((out/"science/PROCESS.json").read_bytes())
        child_admission=json.loads((out/"science/ADMISSION.json").read_bytes())
        fm=json.loads((out/"science/FILE_MANIFEST.json").read_bytes())
        if (result.get("passed") is not True or result.get("role")!=args.role
                or result.get("source_manifest")!=plan["source_manifest"]
                or result.get("published_commit")!=args.published_commit
                or child_process.get("status")!="PASSED" or child_process.get("error","missing") is not None
                or child_process.get("finalization_errors")!=[] or fm.get("finalization_errors")!=[]
                or (out/"science/FAILURE.json").exists()):
            raise ValueError("Complete child success identity/finalization")
        if child_admission.get("source_manifest")!=plan["source_manifest"] or child_admission.get("published_commit")!=args.published_commit:
            raise ValueError("Child admission source identity")
        execution.update(science_passed=True,child_manifest=child_manifest)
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
            except BaseException as e:report_error(errors,"emergency_process_cleanup",e)
        execution.update(outer_elapsed_seconds=time.monotonic()-STARTED,errors=list(errors),
                         original_failure_not_retried=True)
        try:write_json(out/"EXECUTION.json",execution)
        except BaseException as e:report_error(errors,"execution_record",e)
        try:
            preservation=preserve(out,out.with_suffix(".original.zip"),32<<20)
        except BaseException as e:report_error(errors,"independent_archive_attempt",e)
        try:write_json(out.with_suffix(".RECEIPT.json"),{"execution":execution,"failure":failure,
            "archive":preservation,"finalization_errors":list(errors),
            "candidate_success_before_receipt":status==0})
        except BaseException as e:report_error(errors,"receipt_record",e)
    complete=(status==0 and not errors and preservation is not None
              and preservation["preservation_passed"] and preservation["within_fixed_cap"])
    try:write_all(1,(json.dumps({"success":complete,"archive":preservation,"errors":errors},sort_keys=True)+"\n").encode())
    except BaseException:complete=False
    return 0 if complete else 1


if __name__=="__main__":
    sys.exit(main())
