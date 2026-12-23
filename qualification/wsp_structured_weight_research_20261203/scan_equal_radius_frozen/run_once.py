"""Single local child owner; no provider requests and no automatic retries."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time


def dump(path, value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+"\n")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_result_json(path):
    if not path.exists():
        return None,{"type":"MISSING_FILE","message":path.name}
    try:
        return json.loads(path.read_text()),None
    except (OSError,ValueError) as error:
        return None,{"type":type(error).__name__,"message":str(error)}


def source_pin(path,root):
    return {"path":str(path.relative_to(root)),"bytes":path.stat().st_size,"sha256":sha(path)}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--root",type=Path,default=Path(__file__).resolve().parent)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    root,out=args.root.resolve(),args.out.resolve()
    plan=json.loads((root/"PROTOCOL_FROZEN.json").read_text())
    assert plan["status"]=="FROZEN_AFTER_PARENT_REVIEW"
    for item in plan["source_pins"]:
        path=root/item["path"]
        assert path.stat().st_size==item["bytes"] and sha(path)==item["sha256"]
    out.mkdir(parents=True,exist_ok=False)
    dump(out/"RUN_STARTED.json",{"protocol_sha256":sha(root/"PROTOCOL_FROZEN.json"),
         "source_sha256":sha(root/"compare.py"),"owner_sha256":sha(Path(__file__)),
         "single_attempt":True,"network_requests":0,"provider_requests":0})
    env=dict(os.environ)
    for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        env[key]="1"
    budget=plan["budgets"]
    def child_limits():
        # RLIMIT_CPU is a last-resort guard; exact waited CPU is checked after exit.
        soft=math.ceil(budget["child_cpu_seconds"])+1
        resource.setrlimit(resource.RLIMIT_CPU,(soft,soft+1))
    usage0=resource.getrusage(resource.RUSAGE_CHILDREN)
    wall0=time.monotonic()
    killed=False
    with (out/"stdout.txt").open("wb") as stdout,(out/"stderr.txt").open("wb") as stderr:
        proc=subprocess.Popen([sys.executable,str(root/"compare.py"),"--root",str(root),"--out",str(out)],
             stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,env=env,start_new_session=True,
             preexec_fn=child_limits)
        try:
            code=proc.wait(timeout=budget["watchdog_wall_seconds"])
        except subprocess.TimeoutExpired:
            killed=True
            os.killpg(proc.pid,signal.SIGKILL)
            code=proc.wait()
    wall=time.monotonic()-wall0
    usage1=resource.getrusage(resource.RUSAGE_CHILDREN)
    child_cpu=usage1.ru_utime+usage1.ru_stime-usage0.ru_utime-usage0.ru_stime
    result_path=out/"RESULT.json"
    result,parse_error=read_result_json(result_path)
    child_complete,child_complete_parse_error=read_result_json(out/"CHILD_COMPLETE_COST.json")
    commit,commit_parse_error=read_result_json(out/"CANDIDATE_COMMIT.json")
    record=result if isinstance(result,dict) else {}
    complete_record=child_complete if isinstance(child_complete,dict) else {}
    commit_record=commit if isinstance(commit,dict) else {}
    counts=record.get("counts") if isinstance(record.get("counts"),dict) else {}
    metadata=record.get("metadata") if isinstance(record.get("metadata"),dict) else {}
    expected=plan["expected_complete_counts"]
    actual_result_sha=sha(result_path) if result_path.exists() else None
    checks={
        "child_exit_zero":code==0,
        "watchdog_not_triggered":not killed,
        "no_failure_artifact":not (out/"FAILURE.json").exists(),
        "result_valid_object":isinstance(result,dict) and parse_error is None,
        "result_complete_status":record.get("status")=="COMPLETED_WITH_ALL_OUTCOMES",
        "child_complete_cost_valid_object":isinstance(child_complete,dict) and child_complete_parse_error is None,
        "child_complete_binds_result":actual_result_sha is not None and complete_record.get("result_sha256")==actual_result_sha,
        "result_protocol_matches_current_file":record.get("protocol")==source_pin(root/"PROTOCOL_FROZEN.json",root),
        "result_source_matches_current_file":record.get("source")==source_pin(root/"compare.py",root),
        "all19_heads_reported":record.get("all_primary_candidates_reported")==expected["primary_heads"] and len(metadata)==expected["primary_heads"],
        "all1200_optimizer_steps":counts.get("optimizer_steps")==expected["optimizer_steps"],
        "all3633_forward_rows":counts.get("official_forward_rows")==expected["official_forward_rows"],
        "zero_precommit_test_decodes":counts.get("test_decodes_before_commit")==0,
        "candidate_commit_valid":isinstance(commit,dict) and commit_parse_error is None,
        "candidate_commit_binds_result":isinstance(commit,dict) and record.get("candidate_commit_sha256")==sha(out/"CANDIDATE_COMMIT.json"),
        "commit_zero_precommit_test_decodes":commit_record.get("test_decodes_before_commit")==0,
    }
    complete=all(checks.values())
    phases=record.get("phase_costs") if isinstance(record.get("phase_costs"),dict) else {}
    optimization=phases.get("all_four_optimizer_trajectories_inclusive")
    optimizer_cpu=optimization.get("cpu_seconds") if isinstance(optimization,dict) else None
    optimizer_valid=isinstance(optimizer_cpu,(int,float)) and math.isfinite(optimizer_cpu) and optimizer_cpu>=0
    within=(complete and child_cpu<=budget["child_cpu_seconds"] and wall<=budget["child_wall_seconds"]
            and optimizer_valid and optimizer_cpu<=budget["all_optimizer_cpu_seconds"])
    manifest=[]
    for path in sorted(out.iterdir()):
        if path.is_file():
            manifest.append({"path":path.name,"bytes":path.stat().st_size,"sha256":sha(path)})
    dump(out/"OUTPUT_MANIFEST_BEFORE_OWNER_RECEIPT.json",manifest)
    owner_usage=resource.getrusage(resource.RUSAGE_SELF)
    owner_cpu=owner_usage.ru_utime+owner_usage.ru_stime
    receipt={"status":"COMPLETE_WITHIN_BUDGET" if within else "FAILED_OR_INCOMPLETE_OR_OVER_BUDGET",
        "complete_child_result":complete,"within_all_frozen_budgets":bool(within),"child_exit":code,
        "watchdog_killed":killed,"waited_child_cpu_seconds":child_cpu,"waited_child_wall_seconds":wall,
        "result_parse_error":parse_error,
        "child_complete_cost_parse_error":child_complete_parse_error,
        "candidate_commit_parse_error":commit_parse_error,
        "completion_checks":checks,
        "reported_inclusive_optimizer_cpu_seconds":optimizer_cpu,
        "owner_full_cpu_at_final_receipt_seconds":owner_cpu,
        "combined_cpu_at_final_receipt_seconds":child_cpu+owner_cpu,
        "result_sha256":sha(result_path) if result_path.exists() else None,
        "final_cost_serialization_not_in_owner_snapshot":True,
        "budget_semantics":"125s watchdog is not a 120s acceptance extension; RLIMIT guard is not a 60 CPU budget extension.",
        "attempts":1,"provider_requests":0,"no_retry":True}
    dump(out/"COMPLETE_COST.json",receipt)
    print(json.dumps(receipt),flush=True)
    return 0 if within else 2


if __name__=="__main__":
    raise SystemExit(main())
