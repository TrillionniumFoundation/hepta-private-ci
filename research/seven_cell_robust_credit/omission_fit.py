"""Hold seed streams and fold sizes fixed while changing the omitted membership."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
import sklearn

from return_fit import MODELS,folds,train
from sense_prepare import HERE,check,digest,dump,pin,put
from set_value_fit import inputs

PLAN = "6a2252a0db044a1715ea1ba7464957c54bdf4068105b581c800523ec919a1c46"
SEEDS = range(901,917)
ROWS = tuple("row"+str(i) for i in range(4))
ARMS = ("pool","full","stream","component",*ROWS)
SIZES = (57,67,62,75)
NAMES = tuple(f"{s}_{m}" for s in SEEDS for m in MODELS)


def row_assignment(positive,seed,j):
    def rank(i):
        value = sha256(f"hepta-cell-row-v1|{seed}|{j}|{i}".encode()).digest()
        return value,i
    order = sorted(positive,key=rank)
    assignment = {}
    offset = 0
    for t,n in enumerate(SIZES):
        for i in order[offset:offset+n]:
            assignment[i] = t
        offset += n
    check(offset==len(order)==len(assignment),"fold sizes")
    return assignment


def fit(params):
    seed,method,a,component,out = params
    key = f"{seed}_{method}"
    packet,x = inputs(a,"A")
    y = packet["labels"]
    pos = [i for i,z in enumerate(y) if z]
    check(tuple(sum(component[i]==t for i in pos) for t in range(4))==SIZES,"positive folds")
    out = out/key
    out.mkdir(mode=0o700)
    records = {}
    def save(name,groups):
        data = dump(groups)
        put(out/name,data)
        records[name] = dict(model=pin(data),bytes=len(data),
                             nodes=sum(len(tree["steps"]) for g in groups for tree in g["forest"]),
                             pairs=sum(len(g["labels"])*len(g["forest"]) for g in groups))
        check(sum(len(g["forest"]) for g in groups)==48,"half budget")

    def block(ids,count,state,empty=False):
        values = [y[i] for i in ids]
        target = [[int(z==0)]+[0 if empty else (z>>j)&1 for j in range(12)] for z in values]
        return dict(forest=train(count,method,state,x[ids],target),labels=values)

    all_ids = list(range(len(y)))
    save("L",[block(all_ids,48,seed)])
    save("M",[block(all_ids,48,seed+10000)])
    save("G",[block(all_ids,48,seed,empty=True)])
    save("full",[block(pos,48,seed+10000)])
    hashes = {}
    for arm in ARMS[2:]:
        if arm=="stream":
            omit = {i:-1 for i in pos}
        elif arm=="component":
            omit = {i:component[i] for i in pos}
        else:
            omit = row_assignment(pos,seed,ROWS.index(arm))
        keep = [[i for i in pos if omit[i]!=t] for t in range(4)]
        if arm!="stream":
            check(tuple(len(pos)-len(g) for g in keep)==SIZES and
                  all(sum(i in g for g in keep)==3 for i in pos),"balanced assignment")
        hashes[arm] = pin(dump(keep))
        save(arm,[block(ids,12,seed+10000+1000*t) for t,ids in enumerate(keep)])
    check(len(set(hashes.values()))==len(hashes),"distinct partitions")
    return key,dict(objects=records,exposure=hashes)


def run(root,a,out):
    check(digest(HERE/"OMISSION_PLAN.md")==PLAN and
          (np.__version__,sklearn.__version__)==("2.3.5","1.8.0"),"plan and versions")
    which = folds(root)
    old = json.loads((HERE/"return_fit.json").read_bytes())
    check(digest(a)==old["a"] and pin(dump(which))==old["folds"],"same A")
    out.mkdir(mode=0o700)
    jobs = ((s,m,a,which,out) for s in SEEDS for m in MODELS)
    with ProcessPoolExecutor(max_workers=3) as pool:
        records = dict(pool.map(fit,jobs))
    check(list(records)==list(NAMES),"complete fits")
    for seed in SEEDS:
        check(records[f"{seed}_extra"]["exposure"]==records[f"{seed}_forest"]["exposure"],
              "same omissions")
    counts = {k:{field:sum(v["objects"][k][field] for v in records.values())
                 for field in ("pairs","bytes","nodes")} for k in records[NAMES[0]]["objects"]}
    return dict(plan=PLAN,source=digest(Path(__file__)),helper=digest(HERE/"return_fit.py"),
                exposed=old["a"],folds=old["folds"],objects=counts,records=records)


if __name__=="__main__":
    data = json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(",",":"))
    print(data.replace('},"', '},\n"'))
