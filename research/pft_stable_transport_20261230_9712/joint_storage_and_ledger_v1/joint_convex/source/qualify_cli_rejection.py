"""One real through-operator CLI rejection after imports/profile, with zero NPZ calls."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import subprocess
import sys
import time
import joint_convex_runtime as runtime


def save(path,value):
    with path.open("x") as stream:json.dump(value,stream,indent=2,sort_keys=True);stream.write("\n")


def main():
    parser=argparse.ArgumentParser();parser.add_argument("--out",type=Path,required=True);args=parser.parse_args()
    root=Path(__file__).resolve().parent;args.out.mkdir(parents=True,exist_ok=False)
    before={n:runtime.identity(root/n)[1] for n in sorted(runtime.EXECUTING|set(runtime.SOLVER_PROOF_PINS))}
    self_before=runtime.identity(Path(__file__))[1]
    qualification=root/"binding_author_actual_v1/BINDING_CONTROL_RESULTS_V1.json"
    qraw,qid=runtime.identity(qualification)
    q=runtime.strict_json(qraw)
    if q["passed"] is not True or q["tests_run"]!=7:raise ValueError("binding qualification is not complete")
    request=args.out/"CLI_REJECTION_REQUEST_V1.json"
    save(request,{"schema":"deliberately.invalid.synthetic.joint.convex.request","source_roots":{},"artifacts":{},"dimensions":{}})
    freeze=args.out/"CLI_REJECTION_EXECUTION_FREEZE_V1.json"
    value={"schema":"hepta.joint-convex-readonly.freeze.v1","profile":runtime.PROFILE,
        "upstream_source_freezes":runtime.UPSTREAM_SHAS,
        "qualification":{"passed":True,"scope":"synthetic invalid-schema rejection; no actual arrays","binding_result":qid},
        "request":runtime.identity(request)[1],"files":[dict(path=n,**v) for n,v in before.items()]}
    save(freeze,value);freeze_id=runtime.identity(freeze)[1]
    usage_before=resource.getrusage(resource.RUSAGE_CHILDREN);start=time.perf_counter()
    child=subprocess.run([sys.executable,"-B",str(root/"run_joint_convex_operator.py"),
        "--request",str(request),"--freeze",str(freeze),"--freeze-sha256",freeze_id["sha256"],
        "--out",str(args.out/"operator")],cwd=root,capture_output=True,text=True,timeout=190)
    wall=time.perf_counter()-start;usage_after=resource.getrusage(resource.RUSAGE_CHILDREN)
    after={n:runtime.identity(root/n)[1] for n in sorted(runtime.EXECUTING|set(runtime.SOLVER_PROOF_PINS))}
    operator_path=args.out/"operator/JOINT_CONVEX_OPERATOR_RECEIPT.json"
    public_path=args.out/"operator/audit/JOINT_CONVEX_PUBLIC_RESULTS.json"
    receipt=runtime.strict_json(operator_path.read_bytes());public=runtime.strict_json(public_path.read_bytes())
    trace=public["file_audit"]
    passed=(child.returncode==2 and receipt["status"]=="failed" and receipt["child_start_attempted"]==1
        and receipt["child_started"]==receipt["child_reaped"]==1 and receipt["exit_code"]==2
        and public["status"]=="failed" and public["phase"]=="file_audit"
        and public["audit_calls_attempted"]==1 and public["audit_calls_completed"]==0
        and public["profile"]==runtime.PROFILE and public["source_request_bindings_unchanged"] is True
        and trace["phase_at_exit"]=="validation" and trace["status"]=="failed"
        and trace["npz_load_ledger"]==[] and trace["file_read_ledger"]==[]
        and trace["work"]["joint_solver_calls_attempted"]==0 and before==after
        and self_before==runtime.identity(Path(__file__))[1])
    report={"schema":"hepta.joint-convex-readonly.real-cli-rejection.v1","passed":passed,
        "scope":"One real operator/child, valid source and request hashes, deliberately invalid request schema; synthetic only.",
        "operator_subprocess_returncode":child.returncode,"stdout":child.stdout,"stderr":child.stderr,
        "source_before":before,"source_after":after,"control_source_before":self_before,
        "control_source_after":runtime.identity(Path(__file__))[1],"freeze":freeze_id,
        "operator_receipt":runtime.identity(operator_path)[1],"public_partial_trace":runtime.identity(public_path)[1],
        "outer_wall_seconds":wall,"outer_cpu_seconds":usage_after.ru_utime+usage_after.ru_stime-usage_before.ru_utime-usage_before.ru_stime,
        "outer_peak_child_rss_kib":usage_after.ru_maxrss,
        "cost_scope":"Whole operator subprocess including its nested child; do not add nested child receipt cost.",
        "actual_npz_loads":0,"synthetic_npz_loads":0,"file_audit_references_read":0,
        "model_forwards":0,"new_candidates":0,"optimizer_calls":0}
    save(args.out/"REAL_JOINT_CONVEX_CLI_REJECTION_CONTROL_V1.json",report)
    print(json.dumps({"passed":passed,"outer_wall_seconds":wall,"outer_cpu_seconds":report["outer_cpu_seconds"],
                     "outer_peak_child_rss_kib":usage_after.ru_maxrss}))
    return 0 if passed else 1


if __name__=="__main__":raise SystemExit(main())
