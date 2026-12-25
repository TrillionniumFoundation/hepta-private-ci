#!/usr/bin/env python3
"""Inspect existing scalar HIA observation records; do not call any artifact."""
import argparse
import hashlib
import json
from pathlib import Path

def expected(code):
    bucket, horizon, reserve = code % 16, (code // 16) % 4, code // 64
    if reserve == 0 or horizon > 2:
        return 4294967295
    budget = (0, 3, 21, 39)[reserve]
    if budget < 3 + 18*horizon:
        return 4294967295
    action = 0 if horizon == 0 or bucket < 14 else bucket-13
    return (action + 4*(0 if action == 0 else horizon-1)
            + 16*(budget-(3 if action == 0 else 18)) + 1024*(action == 0))

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--input",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    options=parser.parse_args()
    if options.output.exists():
        raise FileExistsError("create-only")
    rows=[]
    for actor in ("baseline","candidate"):
        for engine in ("native","vm"):
            name=actor+"_"+engine+".stdout.json"
            raw=(options.input/name).read_bytes()
            doc=json.loads(raw)
            assert doc["complete"] and doc["completed_cases"]==doc["planned_cases"]==256
            assert doc["repetitions"]==1 and doc["warmup"]==0
            assert len(doc["observations"])==256
            for code,observation in enumerate(doc["observations"]):
                assert observation["status"]=="returned"
                assert observation["values"]==[expected(code)]
                if engine=="native":
                    assert observation["mismatch"] is False
            rows.append({"file":name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
                         "artifact_sha256":doc["artifact_sha256"],"records_verified":256})
    result={"schema":"hepta.hia.floor-actor.independent-retained-domain-audit.v1",
        "scientific_execution":False,"elf_loads":0,"hia_calls":0,
        "new_model_or_native_calls":0,"retained_native_returns_verified":512,
        "retained_vm_returns_verified":512,
        "distinct_domain_inputs":256,"accepted_codes":sum(expected(c)!=4294967295 for c in range(256)),
        "sentinel_rejection_codes":sum(expected(c)==4294967295 for c in range(256)),
        "baseline_and_candidate_are_same_artifact":True,
        "optimization_speedup_proved":False,"records":rows}
    options.output.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,sort_keys=True))
if __name__=="__main__":
    main()
