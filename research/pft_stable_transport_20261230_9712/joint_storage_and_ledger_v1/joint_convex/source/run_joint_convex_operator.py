"""One bounded exact joint-solve child; no retry, baseline rerun, or new weights."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import joint_convex_runtime as runtime

MEMBERS={"analytic":{"C","D","original_selected_head"},"coefficients":{"a0","a1","v","w"}}
SUCCESS={"bounded_complete_ideal_kappa_family"}


def restrict():
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    for kind,key in ((resource.RLIMIT_AS,"memory_bytes"),(resource.RLIMIT_FSIZE,"file_bytes"),
                     (resource.RLIMIT_CPU,"cpu_seconds")):
        resource.setrlimit(kind,(runtime.PROFILE[key],runtime.PROFILE[key]))


def bound_result(value,args,request_sha):
    audit=value["file_audit"];output=audit["output"];ledger=audit["npz_load_ledger"]
    witness=args.out/"audit"/"JOINT_CONVEX_WITNESS.private.json"
    witness_id=runtime.identity(witness,8*1024**2)[1]
    return (value["schema"]=="hepta.joint-convex-readonly.public-result.v1"
        and value["status"]=="bounded_complete_ideal_kappa_family"
        and value["freeze_sha256"]==args.freeze_sha256 and value["request_sha256"]==request_sha
        and value["source_request_bindings_unchanged"] is True
        and value["solver_qualification_freeze_sha256"]==runtime.SOLVER_PROOF_PINS["solver_source/QUALIFICATION_FREEZE_V1.json"]
        and value["solver_peer_review_identity_sha256"]==runtime.SOLVER_PROOF_PINS["peer_review/CONVEX_JOINT_REVIEW_IDENTITIES_V1.json"]
        and value["audit_calls_attempted"]==value["audit_calls_completed"]==1
        and audit["status"]=="completed" and audit["completed"] is True and audit["post_binding_completed"] is True
        and audit["used_arrays_unchanged"] is True and audit["joint_solver_trace"]["completed"] is True
        and output["schema"]=="hepta.convex-joint-scalar.v1"
        and output["domain"]["full_positive_domain_covered"] is True
        and output["all_feasible_kappa"] is True and output["stored_weight_global_optimality"] is False
        and audit["all_kappa_ideal_lower"]==output["global_lower"]
        and output["work"]["segments_completed"]==1
        and len(ledger)==2 and [r["role"] for r in ledger]==list(MEMBERS)
        and sum(len(r["members_completed"]) for r in ledger)==7
        and all(set(r["members_completed"])==MEMBERS[r["role"]] and all(r[k] is True for k in
            ("attempted","np_load_invoked","np_load_returned","completed","used_identities_qualified")) for r in ledger)
        and audit["work"]["joint_solver_calls_attempted"]==audit["work"]["joint_solver_calls_completed"]==1
        and all(audit[k]==0 for k in ("input_archive_reads","candidate_npz_reads","candidate_constructions",
            "actual_weight_training_calls","model_forwards","packet_decodes","old_scalar_reference_calls"))
        and value["private_witness"]==witness_id)


def main(args):
    root=Path(__file__).parent.resolve();args.out.mkdir(parents=True,exist_ok=False)
    before,started=resource.getrusage(resource.RUSAGE_CHILDREN),time.monotonic()
    receipt={"schema":"hepta.joint-convex-readonly.operator.v1","status":"failed",
        "freeze_sha256":args.freeze_sha256,"child_start_attempted":0,"child_started":0,
        "child_reaped":0,"exit_code":None,"timed_out":False,"operator_error":None,
        "profile":dict(runtime.PROFILE),"new_candidates":0,"model_forwards":0,"old_scalar_reference_calls":0,
        "logical_io_bytes":None,"physical_io_bytes":None}
    stdout,stderr=args.out/"child.stdout.log",args.out/"child.stderr.log"
    bindings,child=None,None
    try:
        _,_,bindings=runtime.freeze_gate(root,args.freeze,args.freeze_sha256,args.request)
        receipt["request_sha256"]=bindings["request"]["sha256"]
        command=[sys.executable,"-B",str(root/"run_joint_convex_audit.py"),
            "--request",str(args.request.resolve()),"--freeze",str(args.freeze.resolve()),
            "--freeze-sha256",args.freeze_sha256,"--out",str((args.out/"audit").resolve())]
        env=dict(os.environ,OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",
                 NUMEXPR_NUM_THREADS="1",PYTHONDONTWRITEBYTECODE="1")
        with stdout.open("xb") as out,stderr.open("xb") as err:
            stdout.chmod(0o600);stderr.chmod(0o600);receipt["child_start_attempted"]=1
            child=subprocess.Popen(command,stdout=out,stderr=err,cwd=root,env=env,preexec_fn=restrict)
            receipt["child_started"]=1
            try:receipt["exit_code"]=child.wait(timeout=runtime.PROFILE["wall_seconds"])
            except subprocess.TimeoutExpired:
                receipt["timed_out"]=True;child.kill();receipt["exit_code"]=child.wait()
            receipt["child_reaped"]=1
    except BaseException as exc:
        receipt["operator_error"]={"type":type(exc).__name__}
    finally:
        if child is not None and not receipt["child_reaped"]:
            try:
                if child.poll() is None:child.kill()
                receipt["exit_code"]=child.wait();receipt["child_reaped"]=1
            except BaseException as exc:receipt["cleanup_error_type"]=type(exc).__name__
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt.update(wall_seconds=time.monotonic()-started,user_cpu_seconds=after.ru_utime-before.ru_utime,
        system_cpu_seconds=after.ru_stime-before.ru_stime,peak_child_rss_kib=after.ru_maxrss,
        source_request_bindings_unchanged=False,
        cost_scope="Entire child including imports, two selective NPZ decodes, exact Gram/lines, one full ideal-family solve, hashes and serialization; no weight candidate or reference solve.",
        log_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (stdout,stderr) if p.exists()})
    if bindings is not None:
        try:
            _,_,last=runtime.freeze_gate(root,args.freeze,args.freeze_sha256,args.request)
            receipt["source_request_bindings_unchanged"]=bindings==last
        except BaseException as exc:receipt["late_binding_error_type"]=type(exc).__name__
    public=args.out/"audit"/"JOINT_CONVEX_PUBLIC_RESULTS.json"
    receipt["child_result_available"]=public.is_file();receipt["partial_child_work_unknown"]=not public.is_file()
    if public.is_file():
        try:
            raw,identity=runtime.identity(public);value=runtime.strict_json(raw)
            receipt["child_result_identity"]=identity;receipt["child_result_status"]=value["status"]
            receipt["child_result_bound_complete"]=bound_result(value,args,receipt.get("request_sha256"))
        except BaseException as exc:receipt["child_result_read_error_type"]=type(exc).__name__
    if (receipt["exit_code"]==0 and receipt["child_reaped"]==1 and not receipt["timed_out"]
            and receipt["operator_error"] is None and receipt["source_request_bindings_unchanged"]
            and receipt.get("child_result_status") in SUCCESS and receipt.get("child_result_bound_complete") is True):
        receipt["status"]="completed"
    runtime.save(args.out/"JOINT_CONVEX_OPERATOR_RECEIPT.json",receipt)
    print(json.dumps({"status":receipt["status"],"child_started":receipt["child_started"],
                      "exit_code":receipt["exit_code"],"timed_out":receipt["timed_out"]}))
    return receipt["status"]=="completed"


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("request","freeze","out"):parser.add_argument("--"+name,type=Path,required=True)
    parser.add_argument("--freeze-sha256",required=True)
    raise SystemExit(0 if main(parser.parse_args()) else 2)
