"""Keep the original predicted length and apply one monotone correction per output coordinate."""
from collections import Counter
from itertools import product
import json
import os
from pathlib import Path
import random
import sys

from nlu_source import HERE,check,digest,dump
from quarter_bare import mapped
from trace_source import rows

RANK="4f795f50afa8061a97b9854e1f04f8f2c931905e546e79b088128534066b3069"
GUARD="7637bacf0671b8e53caeb9835d87172768e7a03bb47ffb7493339eae23f2e74a"
UNIT=1<<24
LIMIT=128<<20
POLICIES=("safe","exact_safe")
VALUES=("original","64","16","4","1")


def verify(fn):
    def test(x,a,b):
        expected=x*a+b*UNIT if x<=UNIT and a<=LIMIT and b<=2*LIMIT else (1<<64)-1
        check(fn(x,a,b)==expected,"rank boundaries")
    rng=random.Random(793)
    def edge(v):
        return (0,1,v//2,v-1,v,v+1,(1<<64)-1)
    for item in product(edge(UNIT),edge(LIMIT),edge(2*LIMIT)):
        test(*item)
    for _ in range(10000):
        test(rng.randrange(UNIT+1),rng.randrange(LIMIT+1),rng.randrange(2*LIMIT+1))
    return 10343


def issue(fn,gate,root,folder,d,phase,output):
    head=HERE/("label_"+d+"_fit.json")
    model=json.loads(head.read_bytes())
    record=HERE/f"nlu_{d}_{phase}_orders.json"
    upstream=json.loads(record.read_bytes())
    prior=root/f"nlu_{d}_{phase}.bin"
    info=json.loads((HERE/f"nlu_{d}_a.json").read_bytes())
    check(model["prior"]==upstream["fit"]==digest(HERE/f"nlu_{d}_a.json") and upstream["proposals"]==digest(prior),
          "unchanged probabilities")
    check(model["code"]==digest(HERE/"label_fit.py") and model["parameters"]==digest(folder/"calibration")
          and model["plan"]==digest(HERE/"LABEL_PLAN.md") and model["library"]==RANK,"calibration")
    parameters=json.loads((folder/"calibration").read_bytes())
    stats=Counter()
    stats["checks"]=verify(fn)
    labels=info["labels"]
    sensitive=labels.index(info["sensitive"])
    def mask(seq):
        return sum(1<<i for i in seq)
    with output.open("xb") as file:
        for j,(i,v,answers) in enumerate(rows(prior)):
            check(i==j and len(v)==len(labels),"position")
            base=sorted(labels.index(k) for k in answers["base"])
            keep=len(base)>1
            legal=[t for t in range(len(v)) if t!=sensitive or sensitive in base]
            def order(scores):
                return sorted(legal,key=lambda u:(-scores[u],u))
            orders={"original":order(v)}
            predictions={}
            for name in VALUES:
                if name!="original":
                    values=[]
                    for x,(a,b) in zip(v,parameters[name]["fixed"],strict=True):
                        z=fn(x,a,b)
                        check(z==x*a+b*UNIT,"native result")
                        stats["calls"]+=1
                        values.append(z)
                    orders[name]=order(values)
                    floating=order([a*x/UNIT+b for x,(a,b) in zip(v,parameters[name]["raw"],strict=True)])
                    stats["float_order_changes"]+=int(floating!=orders[name])
                actions={}
                for policy in POLICIES:
                    old=sorted(labels.index(k) for k in answers[policy])
                    k=len(old)
                    new=base if keep else sorted(orders[name][:k])
                    if name=="original":
                        check(new==old,"original action")
                    elif not keep:
                        stats["float_set_changes"]+=int(sorted(floating[:k])!=new)
                    code=gate(mask(base),mask(new),1<<sensitive)
                    check(len(new)==k and code==1+2*int(k>1),"same count and legal set")
                    stats["guards"]+=1
                    actions[policy]=new
                predictions[name]=actions
            file.write(dump([i,base,orders,predictions]))
    return dict(plan=model["plan"],source=digest(Path(__file__)),calibration=digest(head),guard=GUARD,
                rank=RANK,basis=digest(record),phase=phase,domain=d,operations=stats,record=digest(output))


if __name__=="__main__":
    fds=[]
    try:
        fn=mapped(Path(sys.argv[1]),RANK,"label",fds)["label_rank"]
        gate=mapped(Path(sys.argv[2]),GUARD,"nlu",fds)["nlu_allowed"]
        q=issue(fn,gate,*map(Path,sys.argv[3:5]),*sys.argv[5:7],Path(sys.argv[7]))
        print(json.dumps(q,sort_keys=True,indent=2))
    finally:
        for fd in fds:
            os.close(fd)
