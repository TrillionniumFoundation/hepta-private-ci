"""Full ordered execution, one tensor at a time. No data-dependent fitting."""
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from timing import *

ARMS={
"parent":{"base":("nominal","0","2","8","mixed"),
          "table":("nominal","0","2","8","mixed"),
          "exact":("8","mixed"),"q16":("8",),"offset":("mixed",),"clamp":("16",),
          "clock_only":("8",)},
"guard":{"guard":("nominal","2","8")},
"scaled":{"scaled":("nominal","2","8")},
"anchor":{"anchor_only":("8",),"slow":("0","nominal","2","8","mixed","64"),
          "spectrum":("0","nominal","2","8","mixed","64","256")}}

def run(work,factory=weights,schedule=ARMS):
    obj,registry,K,A=init(work)
    import numpy as np
    m,b,q,_,c=obj
    L,d,_=b.shape
    P=2*b[BLOCK].astype("f8").reshape(20,128,28)-1
    slot=choose(P)
    ids=addresses(P,slot);n=len(ids)
    stream=iter(K.tensors(obj,K.Portable()))
    tally=[0,0,0]
    data=table()
    def read(name):
        f,s,_,pages=next(stream)
        need(name==f)
        a=A.tensor(pages,s)
        tally[0]+=1;tally[1]+=a.size
        if name in registry:
            need(sha(a)==registry[name],"source identity")
            tally[2]+=1
        return a
    def linear(x,k,W):
        return x@W[k+".weight"].T+W[k+".bias"]
    def layer(y,W,mode="base",timing="nominal"):
        z=y/np.sqrt((y*y).mean(1,keepdims=True)+1.e-6)
        v=linear(z,"drive",W)
        dt=.05+.95*A.logistic(linear(z,"time",W))
        mask=A.logistic(linear(z,"gate",W))
        b=a=np.full((n,d),.5,dtype="<f4")
        t=elapsed(mode,durations(dt[n:],timing,ids))
        b,a=A.step(v[:n],dt[:n],b,a)
        mask[:n]*=6*(b-.375)
        b,a=A.step(v[n:],t,b,a)
        b=output(mode,data,t,b,a)
        mask[n:]*=6*(b-.375)
        result=y+np.float32(1/np.sqrt(L))*linear(mask,"out",W)
        need(result.dtype==np.float32 and np.isfinite(result).all())
        return result
    y=A.pairs(ids,d)@read("input_projection.weight").T+read("input_projection.bias")
    states={}
    edits={}
    for i in range(L):
        block={k+"."+p:read(f"blocks.{i}.{k}.{p}")
               for k in ("drive","time","gate","out") for p in ("weight","bias")}
        if i<BLOCK:y=layer(y,block)
        elif i==BLOCK:
            for group,tests in schedule.items():
                W=factory(block,obj,K,slot,group)
                edits[group]=describe(block,W)
                for mode,times in tests.items():
                    for t in times:states[mode+"_"+t]=layer(y,W,mode,t)
                del W
        else:
            for k,x in states.items():states[k]=layer(x,block)
        del block
    heads={k+"."+p:read(f"heads.{k}.{p}") for k in m["order"] for p in ("weight","bias")}
    need(next(stream,None) is None and tally==[320,996692508,6])
    target=ids//d==BLOCK
    valid=ids<L*d
    other=valid&~target
    invalid=~valid
    rows=b.reshape(-1,28)
    raw={k:np.hstack([linear(s,j,heads) for j in m["order"]])[n:] for k,s in states.items()}
    previous=json.loads((E/"joint_intercept/DENSE.json").read_bytes())
    need(previous["request_digest"]==sha(ids))
    same={k:sha(a)==previous["arms"][k]["scores"] for k,a in raw.items() if k in previous["arms"]}
    out={}
    ref=raw["base_nominal"]
    for k,y in raw.items():
        main=stats(y[target],rows[ids[target]],ref[target])
        cross=stats(y[other],rows[ids[other]],ref[other])
        peak=float(abs(y[invalid]).max())
        protect=bool(cross["min_signed"]>.9 and peak<.01)
        out[k]=dict(target=main,other=cross,invalid_absmax=peak,
                    invalid_shift=float(abs(y[invalid]-ref[invalid]).max()),
                    amplitude_pass=main["amplitude"] and protect,
                    continuous_pass=main["continuous_005"] and protect)
    return dict(tensors_parameters_registered=tally,edits=edits,
                same_as_previous=same,requests=sha(ids),n=n,
                weights=sha(data[0]),intercept=sha(data[1]),arms=out)

if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]).resolve()),indent=2,sort_keys=True,allow_nan=False))
