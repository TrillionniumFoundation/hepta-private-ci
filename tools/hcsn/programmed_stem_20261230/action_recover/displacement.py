"""Post-hoc budget diagnosis on already-scored data. No scoring changes."""
import argparse
import json
from evaluate import HERE,locked
from basis import collect,marked
from partition import field,check
from holdout import source
from run import action


def diagnose(path):
    report=json.loads((HERE/"HELDOUT.json").read_bytes())
    check(report["freeze"]==locked(),"lock")
    displaced=[]
    for row in source(path,True):
        # Only rows with more than 64 nodes can lose a previously covered target.
        if field(row["messages"],"screen_description").count("is_clickable: true")<=64:
            continue
        view,items,_=collect(row["messages"])
        both=[b for b,s,k,t in items if s<=1]
        old=[b for b,s,k,t in items if s==0]
        if len(both)<=64:
            continue
        _,point,_=action(field(row["messages"],"assistant"))
        if not point:
            continue
        idx=next((j for j,b in enumerate(old[:64]) if marked(b,point,view.bounds,5)),None)
        if idx is not None and not any(marked(b,point,view.bounds,5) for b in both[:64]):
            rank=both.index(old[idx])+1
            check(rank>64,"displacement")
            displaced.append(dict(old_candidates=len(old),expanded_candidates=len(both),
                                 old_rank=idx+1,expanded_rank=rank,inserted_before=rank-idx-1))
    check(len(displaced)==report["groups"]["all"]["recall"]["cap64_5"]["lost"],"lost count")
    return dict(posthoc=True,displaced=displaced)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("holdout")
    print(json.dumps(diagnose(p.parse_args().holdout),indent=2))
