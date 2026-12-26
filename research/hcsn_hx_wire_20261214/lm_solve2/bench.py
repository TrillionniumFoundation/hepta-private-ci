"""Matched CPU replay across local estimates, one Fisher step, and full BPTT."""
from local import (train, data, mixer, Path, np, sys, clock, B, T, initialize)
from time import perf_counter as wall
from fisher import fit as fisher_fit
from average import GRID, estimate
import json
import hashlib
import argparse

ROUNDS=80
HYPER=GRID[8][1:]
PREFIX=ROUNDS+3
MODES=("put","two_hits","no_put","leak","tanh")
MAIN=("local","bp","fisher","original")
OTHER=("local","bp")


def signature(starts):
    return hashlib.sha256(starts.astype("<i8",copy=False).tobytes()).hexdigest()


def sample(seed,rows):
    return np.random.default_rng(seed*173).permutation(len(rows))[:122*B].reshape(-1,B)


def timing(cpu,start):
    return [clock()-cpu,wall()-start]


def score(op,reader,p,valid,test,cpu,start):
    v,_=train.evaluate(op,reader,p,valid)
    cost=timing(cpu,start)
    z,n=train.evaluate(op,reader,p,test)
    return dict(valid=float(v.mean()),test=float(z.mean()),cpu_s=cost[0],wall_s=cost[1],
                chunks=[float(a.mean()) for a in np.array_split(z,15)],
                down=int(n) if reader!="tanh" else None)


def local_solve(op,sender,reader,rows,valid,test,seed):
    cpu,start=clock(),wall()
    p,_=estimate(op,sender,reader,rows,seed,ROUNDS,*HYPER,via_wire=True)
    rec=score(op,reader,p,valid,test,cpu,start)
    rec.update(signature=signature(sample(seed,rows)[:PREFIX]),targets=PREFIX*B*T)
    return rec


def bp(op,reader,x,rows,valid,test,seed,original=False,lr_multiplier=1.):
    cpu,start=clock(),wall()
    p=initialize(rows)
    first,second=[{k:np.zeros_like(v) for k,v in p.items()} for _ in range(2)]
    if original:
        ix=np.random.default_rng(seed*173).integers(0,len(x)-T,(122,B,1))
        trainset=x[ix+np.arange(T+1)]
    else:
        ix=sample(seed,rows)
        trainset=rows[ix]
    for step,batch in enumerate(trainset,1):
        _,_,g=train.loss(op,reader,p,batch,True)
        if lr_multiplier!=1:
            old={k:v.copy() for k,v in p.items()}
        train.update(p,g,first,second,step,610)
        if lr_multiplier!=1:
            for k in p:
                p[k][:]=old[k]+lr_multiplier*(p[k]-old[k])
        if step==PREFIX:
            prefix={k:v.copy() for k,v in p.items()}
            tc,tw=timing(cpu,start)
    rec=score(op,reader,p,valid,test,cpu,start)
    # Score the saved prefix after all timing. Add its validation cost only once.
    short=score(op,reader,prefix,valid,test,clock()-tc,wall()-tw)
    short.update(signature=signature(ix[:PREFIX]),targets=PREFIX*B*T)
    rec.update(signature=signature(ix),targets=122*B*T,prefix=short)
    return rec


def direct(op,sender,reader,rows,valid,test,sizes):
    fit=fisher_fit(op,rows,valid,test,sizes,None,sender,reader)
    return dict(valid=min(fit["valid"]),test=fit["test"],chunks=fit["chunks"],
                targets=fit["train_tokens"],cpu_s=fit["cpu_s"],wall_s=fit["wall_s"],
                down=fit["crossings"],step=fit["chosen"])


def main(args):
    x,valid,test,sizes=train.read(args.input)
    rows=data.windows(x)
    op,sender,reader=mixer(args.mode)
    p=initialize(rows)
    # Exercise both paths and BLAS before timing.
    train.loss(op,reader,p,rows[:B],True)
    estimate(op,sender,reader,rows,3,4,*HYPER,tail=2,via_wire=True)
    train.evaluate(op,reader,p,valid[:B])
    report=dict(hash=data.HASH,sizes=sizes,mode=args.mode,rounds=ROUNDS,settings=HYPER,
                params=sum(v.size for v in p.values()),test_n=len(test)*T,rows=[])
    tags=MAIN if args.mode=="put" else OTHER
    for i,seed in enumerate(train.SEEDS):
        order=tags[i%len(tags):]+tags[:i%len(tags)]
        line=dict(seed=seed,order=order)
        for method in order:
            if method=="local":
                r=local_solve(op,sender,reader,rows,valid,test,seed)
            elif method=="fisher":
                r=direct(op,sender,reader,rows,valid,test,sizes)
            else:
                r=bp(op,reader,x,rows,valid,test,seed,method=="original")
            line[method]=r
            print(args.mode,seed,method,r["valid"],r["test"],r["cpu_s"],flush=True)
        report["rows"].append(line)
        tmp=args.output.with_suffix(".part")
        tmp.write_text(json.dumps(report,allow_nan=False,indent=2)+"\n")
        tmp.replace(args.output)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input",type=Path)
    parser.add_argument("mode",choices=MODES)
    parser.add_argument("output",type=Path)
    main(parser.parse_args())
