"""Post-evaluation diagnostics. Reuse the frozen files. No model selection."""
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import json
import sys
import numpy as np
from threadpoolctl import threadpool_limits
from .source import get,inputs,K,D,need
from .fit import SEEDS,WIDTH,shape,ridge,merge,bias,digest,infer,stats,hidden,pack,errors
from .score import model,HERE,group,summarize,masks


def subspace(blocks):
    g,c=merge(stats(x,y) for x,y in blocks)
    cols=shape(g,ridge(g,c)[:,1:])
    return np.column_stack((cols,np.eye(D)[:,-1]))


def restrict(blocks,seed):
    u=subspace(blocks)
    x=np.vstack([a@u for a,t in blocks])
    y=np.eye(K)[np.concatenate([t for a,t in blocks])]
    rng=np.random.default_rng(seed)
    b=rng.normal(0,K**-.5,size=(K,WIDTH))
    w=rng.normal(0,(WIDTH+1)**-.5,size=(WIDTH+1,K))
    params=(b,w)
    m,v=([np.zeros_like(z) for z in params] for _ in range(2))
    step=0
    for _ in range(8):
        perm=rng.permutation(len(x))
        for start in range(0,len(perm),512):
            j=perm[start:start+512]
            _,db,dw=errors(x[j],y[j],b,w)
            step+=1
            for z,p,q,r in zip(params,m,v,(db,dw),strict=True):
                p*=.9
                p+=.1*r
                q*=.999
                q+=.001*r*r
                z-=.003*(p/(1-.9**step))/(np.sqrt(q/(1-.999**step))+1e-8)
    return u@b,w


def replace_head(blocks,b):
    return b,ridge(*merge(stats(hidden(x,b),y) for x,y in blocks))


def codes(blocks,seed):
    rng=np.random.default_rng(seed)
    def signs(n):
        return rng.choice([-1.,1.],size=(n,K,WIDTH))
    target=signs(1)[0]
    maps=[(low,high,signs(high-low+1)) for low,high in ((0,11),(11,21),(21,28),(28,32))]
    def paired(x,y):
        a=target[y].copy()
        for low,high,table in maps:
            segment=x[:,low:high]
            present=segment.sum(axis=1)
            need(np.isin(present,[0,1]).all())
            idx=np.where(present==0,high-low,segment.argmax(axis=1))
            a+=table[idx,y]
        return x.T@x,x.T@a
    g,c=merge(paired(x,y) for x,y in blocks)
    b=shape(g,ridge(g,c))
    return replace_head(blocks,b)


def replay(p,part):
    oracle,y=inputs(part,0)
    blank,_=inputs(part,0,False)
    offset=part["offset"]
    original=infer(p,oracle.astype(float))
    clear=infer(p,blank.astype(float))
    stream=np.full(len(y),-1,dtype=int)
    for i in range(max(np.diff(offset))):
        idx=offset[:-1][np.diff(offset)>i]+i
        block=blank[idx].astype(float)
        if i:
            need(np.min(stream[idx-1])>=0)
            block[np.arange(len(idx)),stream[idx-1]]=1
        stream[idx]=infer(p,block)
    need(np.min(stream)>=0)
    a,b,c=[group(y,v,offset) for v in (original,clear,stream)]
    need(np.array_equal(a[:,0],c[:,0]))
    return a,b,c


def evaluate(out):
    pins=json.loads((HERE/"fixed.json").read_bytes())
    for split,doc in [("train","train"),("test","holdout")]:
        need(json.loads((out/split/"manifest.json").read_bytes())==
             json.loads((HERE/(doc+".json")).read_bytes()))
    timings=json.loads((HERE/"timing.json").read_bytes())["fit_ns"]
    samples=[get(out,i) for i in range(16,20)]
    keep=masks(set(k for i in range(16) for k in get(out,i)["keys"]),
               [k for v in samples for k in v["keys"]])
    need(keep.sum()==4700)
    files=np.repeat(np.arange(16,20),[len(v["keys"]) for v in samples])[keep]
    blocks=pack(out,0)
    report={}
    times={}
    first=json.loads((HERE/"score.json").read_bytes())["models"]
    for seed in SEEDS:
        bp=model(out,f"all_16_{seed}_bp",pins)
        direct=model(out,f"all_16_{seed}_direct",pins)
        arms={"direct":direct,"bp":bp}
        for key,f in [("readout",lambda:replace_head(blocks,bp[0])),
                      ("restricted",lambda:restrict(blocks,seed)),
                      ("joint",lambda:codes(blocks,seed))]:
            a,b=perf_counter_ns(),process_time_ns()
            arms[key]=f()
            elapsed=[perf_counter_ns()-a,process_time_ns()-b]
            if key=="readout":
                elapsed=[x+y for x,y in zip(elapsed,timings[f"all_16_{seed}_bp"],strict=True)]
            times[f"{seed}_{key}"]=elapsed
        for key,p in arms.items():
            vectors=[replay(p,s) for s in samples]
            u,v,w=[np.vstack(col)[keep] for col in zip(*vectors,strict=True)]
            if key in ("direct","bp"):
                ref=f"all_16_{seed}_{key}"
                need(first[ref]["primary"]==summarize(u))
                need(first["mask_"+ref]["primary"]==summarize(v))
            singular=np.linalg.svd(p[0][:-1],compute_uv=False)
            report[f"{seed}_{key}"]=dict(rank=int(np.linalg.matrix_rank(p[0][:-1])),
                rank_rtol_1e_10=int(np.count_nonzero(singular>singular[0]*1e-10)),
                relative_tenth=float(singular[9]/singular[0]),
                digest=digest(p),true_history=summarize(u),blank=summarize(v),
                predicted=summarize(w),by_source=[summarize(u[files==i]) for i in range(16,20)])
    return report,times


if __name__=="__main__":
    with threadpool_limits(limits=1):
        r,t=evaluate(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(t,sort_keys=True,indent=2)+"\n")
    print(json.dumps(r,sort_keys=True,indent=2))
