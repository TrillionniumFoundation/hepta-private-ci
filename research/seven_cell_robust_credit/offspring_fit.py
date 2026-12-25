"""Prepare each source using only the A and B prefixes."""
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as F
from pathlib import Path
import json
import sys

from event_fit import Targets,choices,forward,ident
from offspring_core import Native,INPUTS,MODES,data,rate,run,score
from replay import HERE,digest,same


def fit(api,root,key):
    x,y,info=data(root,key,"fit")
    a,b=info["a"],info["b"]
    target=Targets(y)
    scale=target.loss([[v,v] for v in x],0,a)
    if scale<=0:
        raise ValueError("scale")
    selected={}
    for family,options in choices(x,info).items():
        trials=[]
        for opt in options:
            preds,costs,weights,extra=forward(api,x,info,opt)
            if extra:
                rows,frames=extra
                row=score(target,preds,rows,scale,a,b)
                row.update(states=ident([s[:4] for s in rows]),frames=frames)
            else:
                row=rate(target,preds,sum(costs[a:b-4]),scale,a,b)
            row.update(option=opt,weights=weights,prefix=ident(preds))
            trials.append(row)
        best=min(trials,key=lambda r:F(r["bill"]))
        selected[family]=dict(**best,options=ident(trials),tested=len(options))
    same(list(selected),list(MODES),"families")
    return dict(info=info,scale=str(scale),baseline=selected,counts=list(api.count))


def masks(api,root,key,record):
    x,y,info=data(root,key,"fit")
    a,b=info["a"],info["b"]
    same(info,record["info"],"source")
    target=Targets(y)
    scale=F(record["scale"])
    profile=record["baseline"]["event"]
    candidates=[]
    for mask in range(256):
        rows,pred,returned=run(api,x,profile,mask)
        row=score(target,pred,rows,scale,a,b)
        row.update(prefix=ident(pred),frames=returned,states=ident(rows))
        if mask==0:
            same(row,{k:profile[k] for k in row},"same event parent")
        candidates.append(row)
    same(api.count[4],256*(len(x)-1),"all masks")
    return dict(candidates=candidates,counts=list(api.count),digest=ident(candidates))


def worker(args):
    mode,image,extension,root,dest,key=args
    api=Native(image,extension)
    before=dest/(key+"_base.json")
    table=dest/(key+"_masks.json")
    if mode=="base":
        report=fit(api,root,key)
        out=before
    elif mode=="masks":
        report=masks(api,root,key,json.loads(before.read_bytes()))
        out=table
    else:
        raise ValueError("stage")
    with out.open("x") as f:
        json.dump(report,f,sort_keys=True,separators=(",",":"))
        f.write("\n")
    return key,digest(out)


def main(mode,image,extension,root,dest):
    dest.mkdir(exist_ok=True)
    jobs=[(mode,image,extension,root,dest,key) for key in INPUTS]
    with ProcessPoolExecutor(max_workers=4) as workers:
        records=dict(workers.map(worker,jobs))
    with (dest/(mode+".json")).open("x") as f:
        json.dump(records,f,indent=2,sort_keys=True)
        f.write("\n")
    print(mode,len(records),ident(records))


if __name__=="__main__":
    main(sys.argv[1],*(Path(p).resolve() for p in sys.argv[2:]))
