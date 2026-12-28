"""Compute proposal reachability and ties from query masks, without C labels."""
from collections import Counter
from pathlib import Path
import sys

import numpy as np

from disc_data import HERE,NAMES,BASES,check,load,js,h
from disc_fit import design
from disc_rule import Update
from disc_bound import arms


def groups(keys):
    buckets={}
    for j,k in enumerate(keys):
        buckets.setdefault(k,[]).append(j)
    return list(buckets.values())


def summary(masks,diff,pairs,indices):
    hits=masks[indices]
    equivalent=[(m[diff].tobytes(),int(m.sum())) for m in hits]
    # Identify any benchmark that is impossible to strictly beat.
    exclusions=[]
    for i,a in enumerate(hits):
        def count(r):
            if isinstance(r,list):
                return masks[r].sum(axis=0)
            return 20*masks[r]
        eliminated=[]
        for k,(_,b) in pairs.items():
            if k in ("first","second","third","parent","total"):
                continue
            margin=20*a-count(b)
            upper=int(-margin.sum()+16*abs(margin[diff]).sum())
            if upper<=0:
                eliminated.append(k)
        exclusions.append(eliminated)
    return dict(actions=groups([m.tobytes() for m in hits]),
                always_equal=groups(equivalent),exclusions=exclusions,
                remaining=[i for i,g in enumerate(exclusions) if not g],
                two=[i for i,g in enumerate(exclusions) if not {"operator","uniform"}.intersection(g)])


def access(folder,libs):
    frozen=load(HERE/"disc_freeze.json")
    api=Update(libs)
    reports={}
    for name in NAMES[3:]:
        item=frozen["panels"][name]
        start=item["support"]
        idx=item["choice"]["rows"][3]["exact_random"]
        source,meta=design(api,folder,name)
        check(meta==item["meta"],"public decision pins")
        masks=source[4][start:].transpose(1,2,0,3).reshape(2,132,-1).astype(np.int64)
        panel={}
        for j,base in enumerate(BASES):
            diff=np.concatenate([pair[j].cheap!=pair[j].full for pair in source[3][start:]])
            panel[base]=summary(masks[j],diff,arms(item["choice"]),idx)
        joint={k:sorted(set(panel["l1"][k])&set(panel["l2"][k])) for k in ("remaining","two")}
        reports[name]=dict(ids=idx,field_counts=sorted(Counter(idx).items()),by_base=panel,
                           matches=joint)
    check(api.report()==frozen["calls"],"local learning pins")
    return dict(frozen=h(js(frozen)),sources=reports)


if __name__=="__main__":
    sys.stdout.buffer.write(js(access(*map(Path,sys.argv[1:]))))
