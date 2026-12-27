"""Check the recorded model identities, exact invocation counts and tolerances."""
import json
from pathlib import Path

import base64
import numpy as np
from scope_panel import SCALES,check,design,sha,summary


def outcomes(raw):
    """Score all 576 inputs, retaining the identity of each failed case."""
    rows=np.frombuffer(raw,dtype="<f8").reshape(576,8)
    ref,seq=design()
    direct=np.linalg.norm(seq.astype(float)-ref,axis=2)
    groups=np.arange(576)%9
    all_arms={}
    official=summary(rows)["by_scope"]
    def taper(d,a,b):
        return np.minimum(1.,np.maximum(0.,(b-d)/(b-a)))/32
    r=rows[:,2:]
    for task in ("event","episode"):
        event=task=="event"
        positives=(groups>=3)&(groups<=6) if event else groups==5
        chosen=lambda d:d[:,-1] if event else np.max(d,axis=1)
        output=rows[:,0].astype(np.float32)
        delta=rows[:,1]
        edits=dict(unchanged=np.zeros_like(delta),linear=delta,
                   positive=delta.clip(0,1/32),current_only=taper(r[:,-1],.33,.39),
                   context_only=taper(np.max(r,axis=1),.33,.39),
                   tight=taper(chosen(r),.05,.2),wide=taper(chosen(r),.33,.39),
                   raw=taper(chosen(direct),.05,.2))
        masks={}
        for arm,value in edits.items():
            change=(np.add(output,value.astype(np.float32))-output).astype(float)
            wrong=np.where(positives,abs(change-1/32)>.0002,abs(change)>.00002)
            check(wrong.reshape(64,9).sum(0).tolist()==official[task]["arms"][arm]["failures_by_group"])
            masks[arm]=wrong
        all_arms[task]=masks
    return all_arms


def compare(first,current):
    changed={}
    groups={}
    for task,arms in first.items():
        delta=[(z!=current[task][k]) for k,z in arms.items()]
        changed[task]=sum(int(a.sum()) for a in delta)
        groups[task]=all(np.array_equal(a.reshape(64,9).sum(0),
                                        current[task][k].reshape(64,9).sum(0))
                         for k,a in arms.items())
    return changed,groups

HERE=Path(__file__).resolve().parent


def audit():
    def read(name):
        return json.loads((HERE/name).read_bytes())
    base=read("scope_cpu_receipts.json")
    pin=read("scope_lock.json")
    detail={}
    for i,name in enumerate(SCALES):
        record=read(f"scope_native_{i}.json")
        config=pin["models"][name]
        check(record["model"]==name and name==base[i]["scale"])
        check(record["checks"]["exact_counts"]==[4221]*4 and record["checks"]["refused"]==20)
        cases=record["profiles"]
        check([v["mode"] for v in cases]==["reference","floor24","floor31","near31","reset31"])
        check(cases[0]["output_hashes"]==base[i]["output_hashes"])
        check(cases[0]["rows_sha256"]==base[i]["rows_sha256"])
        names=set(base[i]["output_hashes"])
        check(len(names)==8)
        count=577*6*config["width"]*(24,30,38)[i]
        detail[name]={}
        for j,v in enumerate(cases):
            mode=v["mode"]
            raw=base64.b64decode((HERE/f"scope_{i}_{mode}.b64").read_bytes().strip(),validate=True)
            check(len(raw)==36864 and sha(raw)==v["rows_sha256"])
            masks=outcomes(raw)
            if j==0:
                parent=masks
            changed,groups=compare(parent,masks)
            check(groups==v["agreements"])
            check(v["payloads"]==config["payloads"])
            check(v["native_calls"]==(0 if j==0 else count))
            check(v["wall_with_load_ns"]>=v["wall_ns"]>=v["time_inside_driver_ns"])
            check(all(set(v[k])==names for k in ("output_hashes","max_abs","changed","last_history")))
            check(all(0<=v["changed"][k]<=577*6*(config["width"] if k=="hidden" else 4) for k in names))
            check(all(bool(v["changed"][k])==(v["max_abs"][k]>0) for k in names))
            check(all((v["output_hashes"][k]==cases[0]["output_hashes"][k])==
                      (v["changed"][k]==0) for k in names))
            peak=max(v["max_abs"].values())
            check(v["counts_equal"]==all(v["agreements"].values()))
            detail[name][mode]=dict(flipped=changed,calls=v["native_calls"],peak=peak,counts_equal=v["counts_equal"],
                                    within_budget=peak<=.0002,
                                    changed_heads=sum(v["changed"][k] for k in names if k!="hidden"),
                                    changed_hidden=v["changed"]["hidden"],
                                    largest_head_history=max(v["last_history"][k][0] for k in names if k!="hidden"),
                                    least_history_count=min(v["last_history"][k][1] for k in names))
    return detail


if __name__=="__main__":
    print(json.dumps(audit(),sort_keys=True,separators=(",",":"),allow_nan=False))
