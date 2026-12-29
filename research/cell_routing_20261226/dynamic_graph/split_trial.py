"""Split equal numbers of examples into progressively more frozen-head Cells."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import torch
from torch.nn import functional as F

from edit_trial import h, data, head, body, install, features, test
from edit_solve import solve, stats, train
from split_route import Circuit, fixed, learned
from version_bound import require

PLAN="4c8cf9909876c9c326760b6a920e92a1c4764d17"
SIZES=(1,2,4,8)


def indices(t,blocked):
    keys=[bytes(x.tolist()) for x in t]
    used=set()
    ids=[]
    for i,key in enumerate(keys):
        if key in blocked or key in used:
            continue
        ids.append(i)
        used.add(key)
    return ids,dict(total=len(keys),distinct=len(set(keys)),fit_matches=sum(k in blocked for k in keys),
                    usable=len(ids))


def partition(blocks,target):
    rows=[g[:32] for g in blocks]
    require(all(len(t)==48 for t in blocks),"count")
    source=[{bytes(x.tolist()) for x in g} for g in rows]
    occupied=set().union(*source)
    valid=[indices(g[32:],occupied) for g in blocks]
    val=[g[32:][i] if i else None for g,(i,_) in zip(blocks,valid,strict=True)]
    test_ids=[indices(t,occupied)[0] for t in target]
    require(list(map(len,test_ids))==[11,13],"test")
    targets=[t[i] for t,i in zip(target,test_ids,strict=True)]
    return rows,val,targets,dict(training_distinct=len(occupied),
                                  overlap=[[len(x&y) for y in source] for x in source],
                                  validation=[v for _,v in valid],target_distinct=list(map(len,test_ids)))


@torch.no_grad()
def evaluate(model,w,d,targets):
    install(model,w+d)
    scores=[]
    for t in targets:
        q=test(model,t)
        scores.append([q["nll"],q["hits"]])
    return scores


@torch.no_grad()
def ranking(d,w,valid):
    scores=[]
    for g,held in enumerate(valid):
        if held is None:
            scores.append([0.]*len(d))
            continue
        x,y=held
        row=[float(F.cross_entropy(x@(w+step),y)) for step in d]
        scores.append(row)
    return scores


def trial(seed,inputs,held,targets):
    model,_=h.io.load_baseline(h.layers,h.baseline_dir,seed,h.spec)
    w=head(model)
    anchor=body(model)
    fitted=[features(model,g)[0] for g in inputs]
    valid=[None if h0 is None else features(model,h0)[0] for h0 in held]
    x,y=[torch.cat(v) for v in zip(*fitted,strict=True)]
    baseline={"original":torch.zeros_like(w),"pooled":solve(stats(x,y,w)),"adam8":train(x,y,w,"adam8")}
    prior={k:evaluate(model,w,d,targets) for k,d in baseline.items()}
    nets={"fixed":Circuit(False),"learned":Circuit(True)}
    stages=[]
    for count in SIZES:
        anchors=torch.stack([solve(stats(a,b,w)) for x0,y0 in fitted
                             for a,b in zip(x0.chunk(count),y0.chunk(count),strict=True)])
        ranking_rows=ranking(anchors,w,valid)
        graph={"learned":learned(count,ranking_rows),"fixed":fixed(count)}
        outputs={"local":anchors}
        trace={}
        for key,net in nets.items():
            outputs[key],trace[key]=net.run(count,anchors,graph[key])
        scores={k:evaluate(model,w,d.mean(0),targets) for k,d in outputs.items()}
        members={k:[evaluate(model,w,v,targets) for v in d] for k,d in outputs.items()}
        stages.append(dict(width=4*count,scores=scores,members=members,graph=trace,ranking=ranking_rows,
                           heads={k:h.io.tensor_digest([d]) for k,d in outputs.items()}))
    install(model,w)
    require(body(model)==anchor and torch.equal(head(model),w),"reset")
    return dict(seed=seed,prior=prior,stages=stages,revoke={k:n.revoke_first() for k,n in nets.items()})


def main(repo,private,elf,corpus,out):
    h.setup(repo,private,elf)
    source,targets,scope=data(corpus)
    fit,hold,targets,dims=partition(source,targets)
    out.mkdir(mode=0o700)
    paths={}
    for seed in h.spec["seeds"]:
        r=trial(seed,fit,hold,targets)
        p=out/f"circuit_{seed}.json"
        with p.open("x") as handle:
            print(json.dumps(r,sort_keys=True,separators=(",",":"),allow_nan=False),file=handle)
        paths[p.name]=sha256(p.read_bytes()).hexdigest()
        print("ready",seed,p.stat().st_size,flush=True)
    files=["version_bound.py","split_route.py","split_trial.py","split_review.py","SPLIT_PLAN.md",
           "edit_solve.py","edit_trial.py","shared_tokens.py","carry_host.py","transfer_input.py",
           "transfer_sources.json","transfer_collect.py"]
    meta=dict(plan=PLAN,inputs=scope,split=dims,files=paths,independent_owners=0,network=False,
              pins={k:sha256((Path(__file__).resolve().parent/k).read_bytes()).hexdigest() for k in files})
    with (out/"circuit_meta.json").open("x") as handle:
        print(json.dumps(meta,sort_keys=True,separators=(",",":"),allow_nan=False),file=handle)


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
