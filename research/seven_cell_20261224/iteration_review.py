"""Aggregate replay checks without access to the original private working directory."""
from hashlib import sha256
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
STAGES=(("Experience","Dataset","Training","Evaluation","Proposal","Selection","NextUse"),
        ("Experience","Dataset","Training","Evaluation","Selection","NextUse"))


def ports(g,stage):
    return {"Experience":["init","source"] if g==1 else ["source"],"Dataset":["dataset"],
            "Training":["train"],"Evaluation":["evaluate"],"Proposal":[],"Selection":[],
            "NextUse":["consume"]}[stage]


def read(path):
    return json.loads(path.read_bytes())


def digest(raw):
    return sha256(raw).hexdigest()


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def validate(data,prior):
    check(data["plan"]=="af406e7d8c3dbb814a1d3beab9a4d4b15213707d" and
          data["entry"]==digest((HERE/"iteration_live.py").read_bytes()),"protocol")
    check(data["code"]==prior["code"] and data["original_replay"] and not data["production"],"identity")
    check(data["successful_handoffs"]==30 and data["producer_consumer_processes"]==26 and
          len(data["phases"])==13 and len(data["rejected"])==6,"count")
    calls=[]
    a,b=data["cycles"]
    check(a["adopted"] and not b["adopted"] and a["active_bundle"]==b["parent_bundle"]
          ==b["active_bundle"]!=b["candidate_bundle"] and a["selected"]==b["selected"],"two generations")
    cases=[]
    for g,steps in enumerate(STAGES,1):
        c=data["cycles"][g-1]
        previous=prior["cycles"][g-1]
        def fixed(row):
            return {k:v for k,v in row.items() if k not in ("head","fit_process_ms")}
        check(fixed(c)==fixed(previous) and c["receipts"]==len(steps),"same inputs and outputs")
        for i,stage in enumerate(steps):
            phase=data["phases"][len(cases)]
            cases.append([g,i])
            first=phase["producer"]
            last=phase["consumer"]
            check(first["generation"]==last["generation"]==g and
                  first["index"]==last["index"]==i and first["stage"]==last["stage"]==stage,
                  "order")
            check(first["receipt"]==last["receipt"] and first["phase"]=="Start" and
                  last["phase"]=="ReadBack" and last["committed"]==i+1 and first["committed"]==i,
                  "boundary")
            check(first["ports"]==ports(g,stage) and last["ports"]==[],"port calls")
            calls.extend(first["ports"])
            check(first["selected"]==(c["active_bundle"] if stage=="NextUse" else None) and
                  last["selected"]==(c["active_bundle"] if stage in ("Selection","NextUse") else None),
                  "selection only after independent stage")
            if stage=="NextUse":
                check(last["receipt"]==c["head"] and c["state"]=="UsedByNextTask","next task ack")
    check(data["duplicate_start"]==cases and len(calls)==11,"no duplicate launch")
    return dict(accepted=len(cases),stages=list(map(len,STAGES)),ports=len(calls),
                new_work_on_readback=0,duplicate_starts=len(cases),partial_copies=len(data["rejected"]),
                next_tasks=a["next_task_count"]+b["next_task_count"],
                evaluation_reads=a["evaluation_reads"]+b["evaluation_reads"],
                next_reads=a["next_reads"]+b["next_reads"],unseen_scientific_tasks=0)


if __name__=="__main__":
    print(json.dumps(validate(read(HERE/"iteration_live.json"),read(HERE/"observed.json")),
                     indent=2,sort_keys=True))
