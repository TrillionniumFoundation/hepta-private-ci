"""One local launch and independent wait4 receipt for a frozen public PTQ payload.
No science module, NumPy, model, dataset, provider or account is imported here.
A durable create-only launch intent is never cleared or retried.
"""
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import subprocess
import sys
import time
import traceback

IDENTITY="wsp-public-ptq-weight-only-local-4cbd-v1"
OUTPUT=Path("/tmp/hepta_public_ptq_weight_only_local_evidence_20261201_v1")

def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def raw(path,cap,expected=None):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        a=os.fstat(fd)
        if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or a.st_size>cap:
            raise ValueError("bounded launch object")
        with os.fdopen(fd,"rb",closefd=False) as f:value=f.read(cap+1)
        b=os.fstat(fd)
        if len(value)>cap or any(getattr(a,k)!=getattr(b,k) for k in
                ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")):
            raise ValueError("launch object changed")
        if expected is not None and pin(value)!=expected:raise ValueError("launch whole identity")
        return value
    finally:os.close(fd)

def write(path,obj):
    value=(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with path.open("xb") as f:f.write(value);f.flush();os.fsync(f.fileno())
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    return pin(value)

def main():
    started=time.monotonic()
    if not sys.dont_write_bytecode:raise ValueError("local Python -B")
    plan_path,plan_sha=sys.argv[1:]
    plan_path=Path(plan_path)
    plan_raw=raw(plan_path,65536)
    if hashlib.sha256(plan_raw).hexdigest()!=plan_sha:raise ValueError("original frozen local plan")
    p=json.loads(plan_raw)
    if (p["schema"]!="hepta.ptq.local-execution-plan.v1" or p["request_id"]!=IDENTITY
            or p["status"]!="FROZEN_FOR_ONE_LOCAL_PUBLIC_PTQ_EXECUTION"
            or p["whole_cpu_seconds"]!=100 or p["whole_wall_seconds"]!=150
            or p["output"]!=str(OUTPUT)):
        raise ValueError("one local public PTQ scope")
    if pin(raw(Path(__file__).resolve(),65536))!=p["launcher"]:
        raise ValueError("local launcher source pin")
    prepared=Path(p["prepared"])
    for name,expected in p["prepared_files"].items():
        if "/" in name or "\\" in name or name in (".",".."):
            raise ValueError("fixed prepared filename")
        raw(prepared/name,2097152,expected)
    if set(p["prepared_files"])!={"payload.py","SOURCE_BUNDLE.zip","PUBLIC_INPUTS.zip",
                                     "REQUEST.original.json","ASSEMBLY.json"}:
        raise ValueError("five opaque prepared objects")
    run=prepared/"LOCAL_RUN"
    os.umask(0o077);run.mkdir(mode=0o700)
    parent_fd=os.open(prepared,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(parent_fd)
    finally:os.close(parent_fd)
    write(run/"INTENT.json",{"request_id":IDENTITY,"plan":pin(plan_raw),
          "status":"CLAIMED_BEFORE_SINGLE_LOCAL_DISPATCH","automatic_retry":False})
    record={"schema":"hepta.ptq.local-wait4.v1","request_id":IDENTITY,"plan":pin(plan_raw),
            "status":"UNKNOWN","dispatch_attempted":False,"pid":None,"reaped":False,
            "exit_code":None,"signal":None,"wait4_cpu_seconds":None,"loader_result":None,
            "qualified":False,"complete_hierarchy_cost":False}
    out=err=None
    try:
        # The payload's authenticated observer owns the only owner and science child.
        # This final wait4 includes that entire waited hierarchy, without nested addition.
        out=(run/"STDOUT.log").open("xb");err=(run/"STDERR.log").open("xb")
        record["dispatch_attempted"]=True
        child=subprocess.Popen([sys.executable,"-B",str(prepared/"payload.py")],
            stdin=subprocess.DEVNULL,stdout=out,stderr=err,close_fds=True,start_new_session=True)
        record["pid"]=child.pid
        pid,status,usage=os.wait4(child.pid,0)
        if pid!=child.pid:raise RuntimeError("original local wait4 identity")
        record["reaped"]=True;record["wait_status"]=status
        record["exit_code"]=os.WEXITSTATUS(status) if os.WIFEXITED(status) else None
        record["signal"]=os.WTERMSIG(status) if os.WIFSIGNALED(status) else None
        child.returncode=record["exit_code"] if record["signal"] is None else -record["signal"]
        record["wait4_cpu_seconds"]=usage.ru_utime+usage.ru_stime
        # OUTER_RESULT is loader-owned; no unknown science or descendant stream is read.
        result_path=OUTPUT/"OUTER_RESULT.json"
        if result_path.exists():
            body=raw(result_path,1048576)
            result=json.loads(body)
            record["loader_result"]=pin(body)
            if result.get("request_id")!=IDENTITY:raise ValueError("same local result identity")
            record["loader_status"]=result.get("status")
            record["loader_qualified"]=result.get("qualified") is True
            record["complete_hierarchy_cost"]=result.get("writer_closed") is True
        record["status"]="RETURNED"
    except BaseException:
        record["error"]=traceback.format_exc(limit=12)
    finally:
        for stream in (out,err):
            if stream is not None:
                try:stream.flush();os.fsync(stream.fileno());stream.close()
                except BaseException:
                    record.setdefault("stream_errors",[]).append(traceback.format_exc(limit=8))
    usage=resource.getrusage(resource.RUSAGE_SELF)
    record["launcher_self_cpu_seconds_before_receipt"]=usage.ru_utime+usage.ru_stime
    record["whole_cpu_seconds_before_receipt"]=(record["launcher_self_cpu_seconds_before_receipt"]+
        record["wait4_cpu_seconds"]) if record["wait4_cpu_seconds"] is not None else None
    record["whole_wall_seconds_before_receipt"]=time.monotonic()-started
    record["cost_scope"]="Launcher cumulative self + complete waited loader/owner/science once. No nested CPU addition. Final local receipt write and launcher exit remain unmeasured."
    record["qualified"]=bool(record["reaped"] and record["exit_code"]==0
        and record.get("loader_qualified") and record["complete_hierarchy_cost"]
        and "error" not in record and "stream_errors" not in record
        and record["whole_cpu_seconds_before_receipt"]<=100
        and record["whole_wall_seconds_before_receipt"]<=150)
    if record["reaped"]:
        record["status"]="COMPLETE" if record["qualified"] else "FAILED_OR_UNQUALIFIED"
    write(run/"LOCAL_WAIT4.json",record)
    print(json.dumps({"request_id":IDENTITY,"status":record["status"],"qualified":record["qualified"],
        "whole_cpu_seconds":record["whole_cpu_seconds_before_receipt"],
        "whole_wall_seconds":record["whole_wall_seconds_before_receipt"]},sort_keys=True),flush=True)
    return 0 if record["qualified"] else 1

if __name__=="__main__":raise SystemExit(main())
