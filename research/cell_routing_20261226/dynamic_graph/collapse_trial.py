"""Counterfactual replays. Serialized example slices are temporary local inputs only."""
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import sys

import torch

from edit_trial import h, data, head, body, features, install
from edit_solve import solve, stats
from split_trial import evaluate, partition, ranking, indices
from split_route import Circuit, fixed, learned, fixed_point
from collapse import reverse, steady, summarize, demand

HERE=Path(__file__).resolve().parent
PLAN="f99539913fcbd1c3983939822e65d4f72fb997c3"
SPLIT="528d85b711cfa684b2b839bbabb8318f791e148e"
SEEDS=(2963,2965,2967)
SCALES=(1,2,4,8)


def canonical(r):
    return json.dumps(r,allow_nan=False,separators=(",",":"),sort_keys=True)


def filehash(p):
    return sha256(p.read_bytes()).hexdigest()


def save(p,record):
    with p.open("x") as f:
        print(canonical(record),file=f)


def seal(t):
    return h.io.tensor_digest([t])


def weighted(coeff,bank):
    terms=[float(v)*bank[k][i] for (k,i),v in sorted(coeff.items()) if k>=0 and v]
    return torch.stack(terms).sum(0)


def distance(a,b):
    return float((a-b).abs().max())


def check_mean(model,w,inputs,targets,saved):
    fit,valid,targets2,dims=partition(inputs,targets)
    held=[None if v is None else features(model,v)[0] for v in valid]
    cache=[features(model,g)[0] for g in fit]
    anchors=[]
    log=[]
    nets={"learned":Circuit(True),"fixed":Circuit(False)}
    paths={k:[] for k in nets}
    for idx,n in enumerate(SCALES):
        stage=saved["stages"][idx]
        d=torch.stack([solve(stats(x,y,w)) for a,b in cache
                       for x,y in zip(a.chunk(n),b.chunk(n),strict=True)])
        anchors.append(d)
        rank=ranking(d,w,held)
        demand(rank==stage["ranking"] and seal(d)==stage["heads"]["local"],"fit")
        rows={}
        for key,graph in (("learned",learned(n,rank)),("fixed",fixed(n))):
            path=paths[key]
            path.append(graph)
            z,trace=nets[key].run(n,d,graph)
            demand(canonical(trace)==canonical(stage["graph"][key]) and
                   seal(z)==stage["heads"][key],"trace")
            coeff=reverse(path)
            candidate=weighted(coeff,anchors)
            target=z.mean(0)
            delta=distance(candidate,target)
            demand(delta<=1e-12,"linear mean")
            exact=steady(graph)
            q=weighted({(idx,i):v for i,v in enumerate(exact)},anchors)
            fixed_err=distance(q,fixed_point(d,graph).mean(0))
            demand(fixed_err<=1e-12,"stationary")
            same=torch.equal((w+candidate).float(),(w+target).float())
            actual=evaluate(model,w,candidate,targets2)
            different=actual!=stage["scores"][key]
            demand(not same or not different,"output")
            old=sum(v for (k,i),v in coeff.items() if k<idx)
            rows[key]=dict(diff=delta,stationary_error=fixed_err,weight_equal=same,score_equal=not different,
                           score=actual,earlier=str(old),coefficients=sha256(canonical(
                           [(k,i,str(v)) for (k,i),v in sorted(coeff.items())]).encode()).hexdigest(),
                           **summarize(exact))
        log.append(rows)
    install(model,w)
    return anchors,log


def clean_rank(model,w,keep):
    blocked={bytes(v.tolist()) for t in keep for v in t[:32]}
    held=[]
    counts=[]
    for t in keep:
        ids,c=indices(t[32:],blocked)
        counts.append(c["usable"])
        held.append(features(model,t[32:][ids])[0] if ids else None)
    return held,counts


def choose(n,ranks,key):
    graph=[]
    for g in range(3):
        if key=="fixed":
            graph.extend([((g*n+n+i)%(3*n),(g*n+2*n+i)%(3*n)) for i in range(n)])
        else:
            best=[min(range(j*n,(j+1)*n),key=lambda t:(ranks[g][t],t)) for j in range(3) if j!=g]
            graph.extend([tuple(sorted(best,key=lambda t:(ranks[g][t],t)))]*n)
    return graph


def vector_replay(z,local,graph):
    # One slot per event. Record all versions of the active state.
    if z is None:
        z=torch.zeros_like(local)
    else:
        z=z.repeat_interleave(2,dim=0)
    versions=[list(z)]
    m=len(graph)
    for s in range(12):
        for k in range(m):
            t=s*m+k
            i=(s+k)%m
            a,b=(versions[max(0,t-(t+3*i+5*j)%4)][j] for j in graph[i])
            row=versions[-1].copy()
            row[i]=.5*local[i]+.25*(a+b)
            versions.append(row)
    return torch.stack(versions[-1])


def record(n,local,rank,graphs,state,model,w,targets):
    rows={}
    for key,z in state.items():
        update=z.mean(0)
        score=evaluate(model,w,update,targets)
        rows[key]=dict(adj=graphs[key],states=seal(z),output=seal(head(model)),score=score)
    install(model,w)
    return dict(width=3*n,fit=seal(local),ranks=rank,graphs=rows)


def rebuild(model,w,bank,keep,blocks,targets):
    held,counts=clean_rank(model,w,[blocks[g] for g in keep])
    z={"fixed":None,"learned":None}
    records=[]
    for n,old in zip(SCALES,bank,strict=True):
        local=torch.cat([old.narrow(0,g*n,n) for g in keep])
        rank=ranking(local,w,held)
        graph={key:choose(n,rank,key) for key in z}
        z={key:vector_replay(t,local,graph[key]) for key,t in z.items()}
        records.append(record(n,local,rank,graph,z,model,w,targets))
    return dict(usable=counts,levels=records)


def parent(repo,private,elf,corpus,history,out):
    h.setup(repo,private,elf)
    blocks,targets,_=data(corpus)
    _,_,held,_=partition(blocks,targets)
    meta=json.loads((history/"circuit_meta.json").read_bytes())
    demand(filehash(history/"circuit_meta.json")=="ec86b26c541377ce92614c2fc77694ac34ef06def9c1b47e8bd6b05c47424631","history")
    out.mkdir(mode=0o700)
    keep_ids=[[g for g in range(4) if g!=a] for a in range(4)]
    for a,ids in enumerate(keep_ids):
        # clone each included tensor so unused storage cannot be serialized by torch.save
        bundle=([blocks[g].clone() for g in ids],[x.clone() for x in held])
        torch.save(bundle,out/f"retained_{a}.pt")
    for seed in SEEDS:
        file=history/f"circuit_{seed}.json"
        demand(filehash(file)==meta["files"][file.name],"previous raw")
        model,_=h.io.load_baseline(h.layers,h.baseline_dir,seed,h.spec)
        w=head(model)
        original=body(model)
        bank,rows=check_mean(model,w,blocks,targets,json.loads(file.read_bytes()))
        save(out/f"linear_{seed}.json",dict(seed=seed,levels=rows))
        for a,ids in enumerate(keep_ids):
            fresh=rebuild(model,w,bank,ids,blocks,held)
            save(out/f"reuse_{a}_{seed}.json",fresh)
        demand(body(model)==original and torch.equal(head(model),w),"restore")
        print("reconstructed",seed,flush=True)


if __name__=="__main__":
    parent(*map(Path,sys.argv[1:]))
