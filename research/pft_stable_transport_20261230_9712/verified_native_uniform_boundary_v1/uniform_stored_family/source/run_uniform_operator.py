"""Foreground single-attempt, one-CPU/512-MiB/180-s read-only audit operator."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

import uniform_runtime as runtime


def restrict():
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    for kind,key in ((resource.RLIMIT_AS,"memory_bytes"),(resource.RLIMIT_FSIZE,"file_bytes"),
                     (resource.RLIMIT_CPU,"cpu_seconds")):
        resource.setrlimit(kind,(runtime.PROFILE[key],runtime.PROFILE[key]))


def main(args):
    root=Path(__file__).parent.resolve()
    args.out.mkdir(parents=True,exist_ok=False)
    before,started=resource.getrusage(resource.RUSAGE_CHILDREN),time.monotonic()
    receipt={"schema":"hepta.uniform-storage.operator.v1","status":"failed",
        "freeze_sha256":args.freeze_sha256,"child_start_attempted":0,"child_started":0,
        "child_reaped":0,"exit_code":None,"timed_out":False,"operator_error":None,
        "profile":dict(runtime.PROFILE),"new_candidates":0,"model_forwards":0,
        "logical_io_bytes":None,"physical_io_bytes":None}
    stdout,stderr=args.out/"child.stdout.log",args.out/"child.stderr.log"
    bindings,child=None,None
    try:
        _,_,bindings=runtime.freeze_gate(root,args.freeze,args.freeze_sha256,args.request)
        receipt["request_sha256"]=bindings["request"]["sha256"]
        command=[sys.executable,"-B",str(root/"run_uniform_audit.py"),
            "--request",str(args.request.resolve()),"--freeze",str(args.freeze.resolve()),
            "--freeze-sha256",args.freeze_sha256,"--out",str((args.out/"audit").resolve())]
        env=dict(os.environ,OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",
                 NUMEXPR_NUM_THREADS="1",PYTHONDONTWRITEBYTECODE="1")
        with stdout.open("xb") as out,stderr.open("xb") as err:
            stdout.chmod(0o600); stderr.chmod(0o600)
            receipt["child_start_attempted"]=1
            child=subprocess.Popen(command,stdout=out,stderr=err,cwd=root,env=env,preexec_fn=restrict)
            receipt["child_started"]=1
            try:
                receipt["exit_code"]=child.wait(timeout=runtime.PROFILE["wall_seconds"])
            except subprocess.TimeoutExpired:
                receipt["timed_out"]=True
                child.kill()
                receipt["exit_code"]=child.wait()
            receipt["child_reaped"]=1
    except BaseException as exc:
        receipt["operator_error"]={"type":type(exc).__name__}
    finally:
        if child is not None and not receipt["child_reaped"]:
            try:
                if child.poll() is None: child.kill()
                receipt["exit_code"]=child.wait()
                receipt["child_reaped"]=1
            except BaseException as exc:
                receipt["cleanup_error_type"]=type(exc).__name__
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt.update(wall_seconds=time.monotonic()-started,user_cpu_seconds=after.ru_utime-before.ru_utime,
        system_cpu_seconds=after.ru_stime-before.ru_stime,peak_child_rss_kib=after.ru_maxrss,
        source_request_bindings_unchanged=False,
        cost_scope="Entire child including imports, three selective NPZ decodes, exact geometry, uniform family bound, hashes and serialization; no candidate construction.",
        log_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (stdout,stderr) if p.exists()})
    if bindings is not None:
        try:
            _,_,last=runtime.freeze_gate(root,args.freeze,args.freeze_sha256,args.request)
            receipt["source_request_bindings_unchanged"]=bindings==last
        except BaseException as exc:
            receipt["late_binding_error_type"]=type(exc).__name__
    public=args.out/"audit"/"UNIFORM_STORAGE_PUBLIC_RESULTS.json"
    receipt["child_result_available"]=public.is_file()
    receipt["partial_child_work_unknown"]=not public.is_file()
    if public.is_file():
        try:
            raw,identity=runtime.identity(public)
            value=runtime.strict_json(raw)
            receipt["child_result_identity"]=identity
            receipt["child_result_status"]=value["status"]
            ledger=value["file_audit"]["npz_load_ledger"]
            receipt["child_result_bound_complete"]=(
                value["schema"]=="hepta.uniform-storage.public-result.v1"
                and value["freeze_sha256"]==args.freeze_sha256
                and value["request_sha256"]==receipt.get("request_sha256")
                and value["source_request_bindings_unchanged"] is True
                and value["audit_calls_attempted"]==value["audit_calls_completed"]==1
                and value["file_audit"]["completed"] is True
                and value["file_audit"]["post_binding_completed"] is True
                and len(ledger)==3 and [r["role"] for r in ledger]==["input","analytic","coefficients"]
                and sum(len(r["members_completed"]) for r in ledger)==10
                and value["file_audit"]["work"]["uniform_calls_attempted"]==value["file_audit"]["work"]["uniform_calls_completed"]==1
                and all(r["attempted"] is True and r["np_load_invoked"] is True and r["np_load_returned"] is True
                        and r["completed"] is True and r["used_identities_qualified"] is True for r in ledger))
        except BaseException as exc:
            receipt["child_result_read_error_type"]=type(exc).__name__
    if (receipt["exit_code"]==0 and receipt["child_reaped"]==1 and not receipt["timed_out"]
            and receipt["operator_error"] is None and receipt["source_request_bindings_unchanged"]
            and receipt.get("child_result_status")=="bounded_frozen_storage_family"
            and receipt.get("child_result_bound_complete") is True):
        receipt["status"]="completed"
    runtime.save(args.out/"UNIFORM_STORAGE_OPERATOR_RECEIPT.json",receipt)
    print(json.dumps({"status":receipt["status"],"child_started":receipt["child_started"],
                      "exit_code":receipt["exit_code"],"timed_out":receipt["timed_out"]}))
    return receipt["status"]=="completed"


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("request","freeze","out"):
        parser.add_argument("--"+name,type=Path,required=True)
    parser.add_argument("--freeze-sha256",required=True)
    raise SystemExit(0 if main(parser.parse_args()) else 2)
