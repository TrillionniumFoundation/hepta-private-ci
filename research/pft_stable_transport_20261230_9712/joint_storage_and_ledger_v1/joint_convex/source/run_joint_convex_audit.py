"""One read-only exact solve of the full feasible-kappa ideal family."""
import argparse
import json
from pathlib import Path
import resource
import sys
import time
import joint_convex_runtime as runtime


def main(args):
    args.out.mkdir(parents=True,exist_ok=False)
    started,cpu=time.perf_counter(),time.process_time()
    result={"schema":"hepta.joint-convex-readonly.public-result.v1","status":"failed","phase":"source_freeze",
        "freeze_sha256":args.freeze_sha256,"file_audit":{},
        "solver_qualification_freeze_sha256":runtime.SOLVER_PROOF_PINS["solver_source/QUALIFICATION_FREEZE_V1.json"],
        "solver_peer_review_identity_sha256":runtime.SOLVER_PROOF_PINS["peer_review/CONVEX_JOINT_REVIEW_IDENTITIES_V1.json"],"audit_calls_attempted":0,
        "audit_calls_completed":0,"new_candidates":0,"coefficient_extractions":0,
        "packet_decodes":0,"model_forwards":0,"old_scalar_reference_calls":0,
        "stored_F32_family_optimality_claimed":False,"whole_model_optimality_claimed":False,
        "logical_io_bytes":None,"physical_io_bytes":None,
        "hard_process_termination_may_leave_partial_work_unknown":True}
    before=None;private={};root=Path(__file__).parent.resolve()
    try:
        _,request,before=runtime.freeze_gate(root,args.freeze,args.freeze_sha256,args.request)
        result["request_sha256"]=before["request"]["sha256"]
        result["phase"]="imports_and_profile"
        import numpy as np
        import scipy
        import joint_convex_adapter as loader
        result["profile"]=runtime.profile_gate(np.__version__,scipy.__version__)
        result["phase"]="file_audit";result["audit_calls_attempted"]+=1
        loader.audit(request,trace=result["file_audit"],private_output=private)
        result["audit_calls_completed"]+=1
        result["status"]="bounded_complete_ideal_kappa_family"
    except BaseException as exc:
        result["error"]={"type":type(exc).__name__,"phase":result["phase"]}
    finally:
        result["source_request_bindings_unchanged"]=False
        if before is not None:
            try:
                _,_,after=runtime.freeze_gate(root,args.freeze,args.freeze_sha256,args.request)
                result["source_request_bindings_unchanged"]=before==after
                if before!=after:result["status"]="failed"
            except BaseException as exc:
                result["status"]="failed";result["late_binding_error_type"]=type(exc).__name__
        if private:
            private.update(file_audit_completed=result["file_audit"].get("completed") is True,
                source_request_bindings_unchanged=result["source_request_bindings_unchanged"],
                public_status=result["status"],request_sha256=result.get("request_sha256"),
                execution_freeze_sha256=args.freeze_sha256)
            path=args.out/"JOINT_CONVEX_WITNESS.private.json"
            runtime.save(path,private);path.chmod(0o600)
            result["private_witness"]=runtime.identity(path,8*1024**2)[1]
        usage=resource.getrusage(resource.RUSAGE_SELF)
        result["internal_cost"]={"wall_seconds":time.perf_counter()-started,
            "cpu_seconds":time.process_time()-cpu,"peak_rss_kib":usage.ru_maxrss,
            "scope":"Nested after standard-library imports; do not add to whole operator child cost."}
        runtime.save(args.out/"JOINT_CONVEX_PUBLIC_RESULTS.json",result)
    print(json.dumps({"status":result["status"],"audit_calls_completed":result["audit_calls_completed"]}))
    return result["status"]=="bounded_complete_ideal_kappa_family"


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("request","freeze","out"):parser.add_argument("--"+name,type=Path,required=True)
    parser.add_argument("--freeze-sha256",required=True)
    raise SystemExit(0 if main(parser.parse_args()) else 2)
