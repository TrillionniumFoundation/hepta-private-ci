"""Unique normal-ROG pure executor. This file is not an execution authorization."""
import argparse
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time
import traceback
import zipfile
ENTERED=time.monotonic()
EXECUTOR=Path(__file__).resolve().parent
sys.path.insert(0,str(EXECUTOR))
from qualified_io import put_json,write_all,regular_bytes,digest,file_index,copy_members
from admission import load_json,environment,source_admission,publication,runtime_job

def main():
    parser=argparse.ArgumentParser()
    for name in ("commit","executor-manifest","publication-receipt","output"):
        parser.add_argument("--"+name,required=True)
    args=parser.parse_args()
    plan=load_json(EXECUTOR/"PLAN_FIXED.json");l=plan["limits"]
    work=Path(plan["owned_work_root"]);output=Path(args.output)
    if EXECUTOR!=work/plan["executor_directory"] or output!=work/plan["output_directory"]:
        raise ValueError("Fixed owned source/output locations required")
    output.mkdir()  # Existing output is never renamed or reused.
    source=work/plan["source_directory"];source_sha=plan["source_manifest_sha256"]
    errors=[];primary=None;job=None;env=None;proc=None;streams=[]
    child_code=None;child_status="not_started";child_attempts=0;inner=None
    archive_identity=None;manifest_identity=None;owner_after=None
    deadline=ENTERED+l["outer_seconds"]
    identity={"profile":plan["profile"],"source_manifest":source_sha,
        "executor_manifest":args.executor_manifest,"commit":args.commit}
    def err(error):
        return {"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()}
    def note(phase,error):
        errors.append({"phase":phase,**err(error)})
        try:
            sys.stderr.write(json.dumps(errors[-1],sort_keys=True)+"\n");sys.stderr.flush()
        except BaseException:
            pass
    def attempt(name,value):
        try:
            return put_json(output/name,value,l["control_file_bytes"])
        except BaseException as error:
            note(name,error);return None
    try:
        attempt("OPERATOR_ARGUMENTS.json",{"argv":sys.argv,**identity})
        if errors:
            raise OSError("Original operator argument retention failed")
        env=environment(plan);job=env["runtime_job_id"];identity["runtime_job_id"]=job
        if shutil.disk_usage(work).free<l["free_bytes"]:
            raise OSError("Fixed free-space admission failed")
        science_members=source_admission(source,"SOURCE_MANIFEST.json",source_sha)
        executor_members=source_admission(EXECUTOR,"EXECUTOR_MANIFEST.json",args.executor_manifest)
        _,pubraw,pubid=publication(args.publication_receipt,args.commit,source_sha,args.executor_manifest)
        write_all(output/"ROOT_PUBLICATION.json",pubraw,l["control_file_bytes"])
        copy_members(source,output/"source_snapshot",science_members)
        copy_members(EXECUTOR,output/"executor_snapshot",executor_members)
        attempt("ADMISSION.json",{**identity,"environment":env,"root_publication":pubid,
            "source_members":science_members,"executor_members":executor_members,
            "remaining_outer_seconds":deadline-time.monotonic(),"zero_auto_retry":True})
        if errors:
            raise OSError("Source/admission retention failed")
        command=[plan["python"]["executable"],"-I","-S","-B",
            str(output/"executor_snapshot"/"run_qualification.py"),
            "--source",str(output/"source_snapshot"),"--output",str(output/"science"),
            "--source-manifest",source_sha,"--executor-manifest",args.executor_manifest,
            "--commit",args.commit,"--job",job]
        attempt("CHILD_INTENT.json",{**identity,"command":command,
            "planned_attempt":1,"start_new_session":True,"wait_seconds":l["child_wait_seconds"],
            "absolute_outer_deadline_from_entry_seconds":l["outer_seconds"]})
        if errors:
            raise OSError("Child intent retention failed")
        stdout=(output/"child.stdout").open("xb",buffering=0);streams.append(stdout)
        stderr=(output/"child.stderr").open("xb",buffering=0);streams.append(stderr)
        if runtime_job()!=job:
            raise ValueError("Runtime owner changed before child start")
        remaining=deadline-time.monotonic()
        if remaining<=0:
            raise TimeoutError("Outer deadline expired before unique Popen")
        child_attempts=1
        proc=subprocess.Popen(command,cwd=output,stdin=subprocess.DEVNULL,
            stdout=stdout,stderr=stderr,start_new_session=True)
        child_status="running"
        try:
            child_code=proc.wait(timeout=min(l["child_wait_seconds"],max(0.001,deadline-time.monotonic())))
            child_status="returned"
        except subprocess.TimeoutExpired:
            child_status="timeout"
            os.killpg(proc.pid,signal.SIGKILL)
            child_code=proc.wait(timeout=5)
            raise TimeoutError("Unique child wait/outer boundary; original group terminated")
        if child_code!=0:
            raise RuntimeError("Unique child exited with code "+str(child_code))
    except BaseException as error:
        primary=err(error)
    finally:
        if proc is not None and proc.poll() is None:
            try:
                os.killpg(proc.pid,signal.SIGKILL);child_code=proc.wait(timeout=5)
                child_status="terminated_after_outer_failure"
            except BaseException as error:
                child_status="unknown_after_termination_attempt";note("own_child_termination",error)
        for index,stream in enumerate(streams):
            try:
                stream.flush();os.fsync(stream.fileno())
            except BaseException as error:
                note("stream_fsync_"+str(index),error)
            try:
                stream.close()
            except BaseException as error:
                note("stream_close_"+str(index),error)
        attempt("CHILD_STATUS.json",{**identity,"attempted":child_attempts,
            "pid":None if proc is None else proc.pid,"status":child_status,
            "exit_code":child_code,"retry_count":0})
    if primary is None and not errors and child_code==0:
        try:
            sys.path.insert(0,str(output/"source_snapshot"))
            from success import verify_inner
            inner=verify_inner(output/"science",plan,source_sha,args.executor_manifest,args.commit,job)
        except BaseException as error:
            primary=err(error)
    try:
        owner_after=runtime_job()
        if job is not None and owner_after!=job:
            raise ValueError("Runtime owner changed at outer finalization")
    except BaseException as error:
        note("owner_after",error)
    if primary is not None:
        attempt("OUTER_FAILURE.json",{**identity,"error":primary,"inner_verified":inner,
            "child_status":child_status,"child_exit_code":child_code})
    attempt("EXECUTION.json",{**identity,"child_attempted":child_attempts,"child_exit_code":child_code,
        "child_status":child_status,"inner_verification":inner,
        "error":primary,"finalization_errors":list(errors),"environment":env,
        "runtime_job_before":job,"runtime_job_after":owner_after,
        "wall_seconds":time.monotonic()-ENTERED,"retry_count":0,
        "parent_io_not_hard_real_time":True})
    # Collection, manifest writing, archive and receipt are independent attempts.
    try:
        members=file_index(output,("FILE_MANIFEST.json","OUTER_RECEIPT.json"))
        manifest_identity=attempt("FILE_MANIFEST.json",{
            "schema":"risk.visible-f64-endpoint.outer-manifest.v1",**identity,
            "files":members,"finalization_errors":list(errors)})
    except BaseException as error:
        note("outer_manifest_collection",error)
    archive=output.with_name(output.name+".original.zip")
    try:
        members=file_index(output,("OUTER_RECEIPT.json",))
        if sum(x["bytes"] for x in members.values())+1024*len(members)+65536>l["archive_bytes"]:
            raise ValueError("Complete uncompressed archive preflight exceeds fixed 64 MiB")
        with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_STORED,allowZip64=False) as saved:
            for name,record in sorted(members.items()):
                raw=regular_bytes(output/name,67108864)
                if {"bytes":len(raw),"sha256":digest(raw)}!=record:
                    raise ValueError("Archive input changed")
                saved.writestr(name,raw)
        with archive.open("rb") as stream:
            os.fsync(stream.fileno())
        raw=regular_bytes(archive,l["archive_bytes"])
        with zipfile.ZipFile(archive,"r") as saved:
            if sorted(saved.namelist())!=sorted(members) or saved.testzip() is not None:
                raise ValueError("Complete archive membership/CRC failed")
            for name,record in members.items():
                value=saved.read(name)
                if {"bytes":len(value),"sha256":digest(value)}!=record:
                    raise ValueError("Archive member differs from original")
        archive_identity={"path":str(archive),"bytes":len(raw),"sha256":digest(raw),
            "members":len(members),"full_crc_and_member_sha_verified":True}
    except BaseException as error:
        note("preserve_complete_prefix_archive",error)
    passed=primary is None and not errors and child_code==0 and inner is not None and archive_identity is not None and manifest_identity is not None
    receipt={"schema":"risk.visible-f64-endpoint.outer-receipt.v1",**identity,
        "passed":passed,"child_exit_code":child_code,"child_status":child_status,
        "inner_verified":inner,"archive":archive_identity,"file_manifest":manifest_identity,
        "error":primary,"finalization_errors":list(errors),"retry_count":0,
        "wall_seconds_including_archive":time.monotonic()-ENTERED,
        "requires_external_normal_h_terminal":True}
    attempt("OUTER_RECEIPT.json",receipt)
    passed=passed and not errors
    try:
        print(json.dumps({"passed":passed,"child_exit_code":child_code,
            "archive":archive_identity,"error":primary,"finalization_errors":errors},sort_keys=True),flush=True)
    except BaseException:
        return 1
    return 0 if passed else 1

if __name__=="__main__":
    raise SystemExit(main())
