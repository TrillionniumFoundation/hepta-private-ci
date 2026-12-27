"""Compare frozen cloud execution with an actual fresh local replay."""
import hashlib
import json
from pathlib import Path
import sys

TIMES={"cpu_seconds_including_reference","wall_seconds_including_reference",
       "training_cpu_seconds_including_reference","training_wall_seconds_including_reference",
       "total_child_cpu_seconds","total_child_wall_seconds"}

def stable(value):
    if isinstance(value,dict):
        return {k:stable(v) for k,v in value.items() if k not in TIMES}
    if isinstance(value,list):
        return [stable(v) for v in value]
    return value

def main():
    cloud,replay=map(Path,sys.argv[1:])
    payload=replay/"hepta_t3_payload"
    exact=["PROTOCOL.json","SOURCE_LOCK.json","results/EXACT_CHECKS.json",
           "results/TRAINING_INPUTS.json","results/ASSESSMENT_INPUTS.json",
           "results/TRAINING_CURVES.jsonl","results/NATIVE_RECEIPT.json"]
    rows=[]
    for name in exact:
        a=(cloud/name).read_bytes(); b=(payload/name).read_bytes()
        rows.append({"path":name,"comparison":"exact_bytes","equal":a==b,
                     "cloud_sha256":hashlib.sha256(a).hexdigest(),
                     "replay_sha256":hashlib.sha256(b).hexdigest()})
    for name in ["results/FIT_RESULTS.json","results/RESULT.json"]:
        a=json.loads((cloud/name).read_text()); b=json.loads((payload/name).read_text())
        rows.append({"path":name,"comparison":"json_except_declared_timing_fields",
                     "equal":stable(a)==stable(b)})
    cloud_env=json.loads((cloud/"results/CHILD_ENVIRONMENT.json").read_text())
    replay_env=json.loads((payload/"results/CHILD_ENVIRONMENT.json").read_text())
    rows.append({"path":"results/CHILD_ENVIRONMENT.json","comparison":"actual_child_limits",
                 "equal":cloud_env["limits"]==replay_env["limits"]})
    execution=json.loads((replay/"t3-CLOUD_EXECUTION.json").read_text())
    success=execution["successful_child"] and execution["exit_code"]==0 and not execution["timeout"]
    report={"schema":"hepta.cell.T3.replay-comparison.v1","all_passed":success and all(r["equal"] for r in rows),
       "rows":rows,"ignored_timing_field_names":sorted(TIMES),"replay_execution":execution,
       "replay_invocation":json.loads((replay/"REPLAY_INVOCATION.json").read_text()),
       "cloud_python":cloud_env["python"],"replay_python":replay_env["python"],
       "source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
       "scope":"Repeat of the same frozen synthetic development experiment, not independent confirmation."}
    print(json.dumps(report,sort_keys=True,indent=2))
    raise SystemExit(0 if report["all_passed"] else 1)

if __name__=="__main__":
    main()
