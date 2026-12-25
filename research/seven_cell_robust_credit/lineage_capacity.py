"""Mechanism diagnostic only. Deliberately gives the readout selector future labels."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from lineage import get, read, slots
from lineage_audit import predictions
from replay import digest,same


def evaluate(group,root,actions):
    lock=read("lineage_"+group+"_lock.json")
    same(digest(actions),lock["mask"],"mask")
    rules=read("lineage_F_scores.json")["programs"]
    first,second,reset=[rules[k]["choice"] for k in ("inherited","second","reset")]
    member=first if group=="E" else second
    targets=[0] if group=="E" else [first,reset]
    groups=[[],[]]
    for name,starts in json.loads(actions.read_bytes()).items():
        seq,meta=get(root,group,name)
        for j,item in enumerate(starts):
            values={int(k):predictions(seq,meta["b"],v)[1] for k,v in item["candidates"].items()}
            chosen={int(k):values[v] for k,v in item["chosen"].items()}
            # The best of every selected rule, best inside selected shortlist,
            # and full inventory minimum are different relaxed decisions.
            current=chosen[member]
            options=dict(as_selected=current,any_rule=min(chosen.values()),
                         same_slots=min(values[t] for t in [-1,*slots(member)]),
                         union=min(values.values()))
            target=[chosen[k] for k in targets]
            groups[j].append((options,target))
    report=[]
    for rows in groups:
        result={}
        for key in ("as_selected","any_rule","same_slots","union"):
            diffs=[[v[key]-ref[i] for v,ref in rows] for i in range(len(targets))]
            checks=[]
            for d in diffs:
                wins=sum(v<0 for v in d)
                checks.append(dict(wins=wins, ties=sum(v==0 for v in d),mean=float(sum(d)/len(d)),
                    worst=float(max(d)),passes=wins>=4 and sum(d)<0 and max(d)<=F(1,100)))
            result[key]=dict(average=float(sum(v[key] for v,_ in rows)/len(rows)),controls=checks)
        report.append(result)
    return dict(controls=targets,starts=report)


if __name__=="__main__":
    root,e,f=map(Path,sys.argv[1:])
    print(json.dumps({"E":evaluate("E",root,e),"F":evaluate("F",root,f)},indent=2,sort_keys=True))
