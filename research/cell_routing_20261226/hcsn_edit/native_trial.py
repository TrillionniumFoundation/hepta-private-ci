"""Apply actual HIA solution and one-per-distinct-prefix diagnostics to the same HCSN bodies."""
from hashlib import sha256
import json
from pathlib import Path
import statistics
import sys
from time import perf_counter_ns

import torch

from native_head import Solver, synthetic, PIN
from edit_trial import data, body, head, install, features, test, h
from edit_solve import stats, solve, fold, matrices, ensure


def unique(block):
    seen=set()
    ids=[]
    for i,x in enumerate(block):
        raw=bytes(x.tolist())
        if raw not in seen:
            ids.append(i)
        seen.add(raw)
    return ids


@torch.no_grad()
def generate_all(model,block):
    prompt=block[:,:16].contiguous()
    state=None
    emitted=[]
    for _ in range(16):
        reply=model(prompt,state)
        state=reply["state"]
        prompt=reply["logits"][:,-1].argmax(-1,keepdim=True)
        emitted.append(prompt)
    out=torch.cat(emitted,dim=1)
    good=out==block[:,16:32]
    return dict(bytes=out.numel(),hits=int(good.sum()),complete=int(good.all(1).sum()),
                digest=h.io.tensor_digest([out]))


def compare(solver,row):
    a,c=matrices(row)
    def machine():
        return torch.from_numpy(solver(a.numpy(),c.numpy()))
    ops={"native":machine,"framework":lambda:torch.linalg.solve(a,c)}
    x,y=ops["native"](),ops["framework"]()
    err=float((x-y).abs().max())
    res=float((a@x-c).abs().max())
    ensure(err<=1e-9 and res<=1e-9,"accuracy")
    times={k:[] for k in ops}
    for j in range(10):
        for name in list(ops)[::1 if j%2==0 else -1]:
            start=perf_counter_ns()
            z=ops[name]()
            elapsed=perf_counter_ns()-start
            ensure(torch.equal(z,x if name=="native" else y),"timed repeat")
            times[name].append(elapsed)
    return x,y,dict(error=err,residual=res,timing=times,
                    median_ns={k:statistics.median(v) for k,v in times.items()},
                    native=h.io.tensor_digest([x]),framework=h.io.tensor_digest([y]))


def dedup(blocks,record):
    pairs=[]
    for i,t in enumerate(blocks):
        rows=unique(t)
        panel={}
        for name,arm in record["scores"].items():
            scores=arm["panels"][i]
            panel[name]=dict(nll=sum(scores["per_block_loss"][j] for j in rows)/len(rows),
                             hits=sum(scores["per_block_hits"][j] for j in rows))
        pairs.append(dict(unique=len(rows),observations=len(rows)*64,methods=panel))
    return pairs


def on_model(op,record,sources,targets):
    seed=record["seed"]
    model,_=h.io.load_baseline(h.layers,h.baseline_dir,seed,h.spec)
    original=head(model)
    ensure(body(model)==record["frozen_body"] and h.io.tensor_digest(model.state_dict())==
           record["source"],"identity")
    parts=[stats(*features(model,block)[0],original) for block in sources]
    result=[]
    measures={}
    for omit in (-1,0,1,2,3):
        sub=fold([piece for i,piece in enumerate(parts) if i!=omit])
        native,fw,summary=compare(op,sub)
        cast=(original+native).float()!=(original+fw).float()
        result.append(dict(omit=omit,weight_changes=int(cast.sum()),**summary))
        if omit!=-1:
            continue
        ensure(summary["framework"]==record["scores"]["closed"]["delta"],"original edit")
        for key,w in (("native",native),("framework",fw)):
            install(model,original+w)
            digest=h.io.tensor_digest(model.state_dict())
            scores=[]
            for i,t in enumerate(targets):
                small=t[unique(t)]
                primary=test(model,t)
                prior=record["scores"]["closed"]["panels"][i]
                if key=="framework":
                    ensure(primary=={k:prior[k] for k in primary},"task replay")
                val=test(model,small)
                scores.append(dict(full_nll=primary["nll"],full_hits=primary["hits"],
                                   distinct_nll=val["nll"],distinct_hits=val["hits"],
                                   free=generate_all(model,small)))
            measures[key]=dict(weights=digest,panels=scores)
    install(model,original)
    ensure(h.io.tensor_digest(model.state_dict())==record["source"],"restoration")
    return dict(seed=seed,cases=result,predictions=measures,identical=measures["framework"]==measures["native"],
                sensitivity=dedup(targets,record))


def main(repo,private,elf,corpus,trial,image):
    ensure(sha256(trial.read_bytes()).hexdigest()=="5e1c769df8d4a4de423376e808187ec0882ce75f4437d6fb665d03ebba72025d",
           "first run")
    reference=json.loads(trial.read_bytes())
    h.setup(repo,private,elf)
    op=Solver(image)
    tests=synthetic(op)
    sources,targets,dims=data(corpus)
    ensure(reference["data"]==dims,"projections")
    rows=[on_model(op,r,sources,targets) for r in reference["records"]]
    print(json.dumps(dict(rows=rows,tests=tests,image=PIN,body_training=False,edit_only=True),
                     allow_nan=False,sort_keys=True,separators=(",",":")))


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
