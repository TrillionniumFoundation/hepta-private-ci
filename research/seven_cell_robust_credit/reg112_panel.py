"""Freeze the split from public task metadata. Aggregate only the allowed count labels."""
from collections import defaultdict,Counter
from hashlib import sha256
from reg112_match import MODELS,table
from lineage_source import check,digest,wire
from functools import lru_cache
from math import isfinite
import sys,json

SALT="hepta-public-112-v1"


def split(families):
    # Whole families, largest first with a stable outcome-free tie break.
    order=sorted(families,key=lambda k:(-len(families[k]),digest([SALT,"family",k])))
    sizes=[len(families[k]) for k in order]

    @lru_cache(None)
    def solve(i,fit,select,hidden):
        if i==len(order):
            return () if fit==select==hidden==0 else None
        budgets=[fit,select,hidden]
        for j in sorted(range(3),key=lambda j:digest([SALT,"pick",i,j])):
            if sizes[i]>budgets[j]:
                continue
            left=budgets.copy()
            left[j]-=sizes[i]
            ans=solve(i+1,*left)
            if ans is not None:
                return (j,)+ans
        return None

    codes=solve(0,90,36,24)
    check(codes is not None)
    return dict(zip(order,codes,strict=True))


def inputs():
    raw=table()
    frames=defaultdict(list)
    by_task={}
    for name,(runs,diffs) in raw.items():
        if min(map(len,runs))<4 or set(diffs)-{"scaffold"}:
            continue
        ref=runs[0][0]
        source=ref["task_source"]
        check(source in ("HCAST","SWAA"))
        check(all(len({r["scaffold"] for r in group})==1 for group in runs))
        key=ref["task_family"]
        check(type(name) is str and type(key) is str)
        m=ref["human_minutes"]
        check(isfinite(m) and m>0)
        if source=="SWAA":
            check(not diffs and {len(g) for g in runs}=={6})
        else:
            frames[key].append(name)
        sample=[sorted(g,key=lambda r:digest([SALT,"run",r["run_id"]]))[:4] for g in runs]
        by_task[name]=(source,key,m,sample)
    check(len(by_task)==216 and len(frames)==66)
    dest=split(frames)
    panels=[[] for _ in range(4)]
    familyid={k:i for i,k in enumerate(sorted({r[1] for r in by_task.values()},
                                              key=lambda k:digest([SALT,"family",k])))}
    for name,(source,key,m,sample) in by_task.items():
        if source=="SWAA":
            check(key not in frames)
            panels[3].append(name)
        else:
            panels[dest[key]].append(name)
    check([len(k) for k in panels]==[90,36,24,66])
    for group in panels:
        group.sort(key=lambda k:digest([SALT,"order",k]))
    names=sum(panels,[])
    obs=[by_task[k][3] for k in names]
    ids=[[[r["run_id"] for r in g] for g in task] for task in obs]
    frame=dict(agents=MODELS,identities=digest([names,ids]),partition=[len(k) for k in panels],
               rows=[[familyid[by_task[k][1]],by_task[k][2]] for k in names])
    return frame,obs


def deliver(what):
    frame,records=inputs()
    if what=="frame":
        return frame
    check(what in ("train","reveal"))
    released=records[:126] if what=="train" else records[126:]
    def label(r):
        bit=r["score_binarized"]
        check(type(bit) in (bool,float,int) and bit in (0,1))
        return int(bit)
    return dict(frame=digest(frame),part=what,counts=[[sum(map(label,g)) for g in r] for r in released])


if __name__=="__main__":
    sys.stdout.buffer.write(wire(deliver(sys.argv[1])))
