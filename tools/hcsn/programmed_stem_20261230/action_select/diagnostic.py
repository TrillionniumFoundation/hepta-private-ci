"""A fixed-model diagnostic. Recompute and verify the original prediction seal before analysis."""
from collections import defaultdict,Counter
from pathlib import Path
from fetch import HERE,check
from decode import prefixes,records,episode,label,observation,window,inside,near
from selector import ARMS,extract
from mask import current,history,with_dev,phrase
from evaluate import locked,predict,identity
import argparse,json


def one(rows,pick):
    _,boxes,frame,choices=rows
    j=choices[ARMS.index(pick)]
    return j,(boxes[j] if j>=0 else None),frame


def score(b,frame,p):
    if b is None:
        return 0,0
    hit=p is not None and inside(b,p)
    tight=hit and near(b,p,frame)
    return (1 if hit else -4),(1 if tight else -4)


def add(counter,u,v):
    counter.update(rows=1,selected=int(u!=0),hit=int(u>0),errors=int(u<0),
                   center_hits=int(v>0),utility=u,strict5=v)


def analyze(root,split):
    filename="HOLDOUT.json" if split=="hold" else "DEVELOPMENT.json"
    scored=json.loads((HERE/filename).read_bytes())
    check(scored["lock"]==locked(),"method")
    meta,info,allrows,calls,seal=predict(root,split)
    check(meta==scored["files"] and seal==scored["seal"] and info==scored["info"] and
          calls==scored["hia_calls"],"same physical predictions")
    ref=history(root)
    if split=="hold":
        with_dev(root,ref)
    detail=defaultdict(Counter)
    object_relation=defaultdict(Counter)
    overlap={k:defaultdict(Counter) for k in ("direct_exact","direct_span","direct_object")}
    task=defaultdict(list)
    for path,stats in prefixes(root,split):
        for raw in records(path,stats):
            ep=episode(raw,True)
            key=current(ep)
            rows=allrows.pop(key)
            if any(ref.reasons(key)) or not rows:
                continue
            by_task={k:[0,0] for k in ARMS}
            previous=None
            for i,r in enumerate(rows):
                goal,cmd,tree=observation(ep,i)
                check(identity(goal,cmd,tree)==r[0],"same step")
                frame,items=window(tree)
                check(tuple(t.rect for t in items)==r[1] and frame==r[2],"same boxes")
                ev=extract(cmd,frame,items)
                matches=sum(obj for f,a,s,obj in ev)
                repeated=previous==phrase(cmd)
                previous=phrase(cmd)
                p=label(ep,i)
                out={}
                for arm in ARMS:
                    j,b,f=one(r,arm)
                    u,v=score(b,f,p)
                    out[arm]=(j,u,v)
                    by_task[arm][0]+=u
                    by_task[arm][1]+=v
                j,u,v=out["main"]
                for k in ("combined",f"shard_{stats['shard']}","first" if i==0 else "later",
                          "repeated" if repeated else "fresh"):
                    add(detail[k],u,v)
                add(object_relation["unique" if matches==1 else "multiple" if matches>1 else "none"],u,v)
                for arm,groups in overlap.items():
                    k,s,t=out[arm]
                    if j==k:
                        section="both_stay" if j<0 else "same_pick"
                    elif j<0:
                        section="rule_only"
                    elif k<0:
                        section="model_only"
                    else:
                        section="different"
                    add(groups[section+"_model"],u,v)
                    add(groups[section+"_rule"],s,t)
            for arm,pair in by_task.items():
                task[arm].append(pair)
    check(not allrows,"coverage")
    result=scored["groups"]["strict"]
    sensitivity={}
    for arm,vals in task.items():
        base=result["arms"][arm]
        u=sum(a for a,b in vals)
        tight=sum(b for a,b in vals)
        check(len(vals)==result["counts"]["tasks"],"episodes")
        check(u==base["utility4"] and tight==u-5*(base["hit"]-base["near"]),"risk")
        sensitivity[arm]=dict(utility=u,strict5=tight,
            positive_tasks=sum(a>0 for a,b in vals),negative_tasks=sum(a<0 for a,b in vals),
            worst_drop_one=u-max(a for a,b in vals),worst_drop_one_strict5=tight-max(b for a,b in vals),
            correct_to_wrong_for_nonpositive=max(0,(u+4)//5))
    n=result["counts"]["rows"]
    check(detail["combined"]["rows"]==n==sum(r["rows"] for r in object_relation.values()),"parts")
    for groups in overlap.values():
        check(2*n==sum(r["rows"] for r in groups.values()),"overlap")
    return dict(seal=seal,split=split,strict=detail,command_and_object=object_relation,
                comparisons=overlap,sensitivity=sensitivity)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("split",choices=("dev","hold"))
    a=p.parse_args()
    print(json.dumps(analyze(a.root,a.split),indent=2))
