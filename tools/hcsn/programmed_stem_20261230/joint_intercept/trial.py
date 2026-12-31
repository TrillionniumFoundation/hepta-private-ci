"""Predeclared small address sweep. Run all 38 blocks with actual emitted tensor bytes."""
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from patch import BLOCK,BIAS,GAIN,GLOBAL,init,choose,rewrite,describe,sha,need

def addresses(P,slot):
    import numpy as np
    # Each other legal or unused type gets one source and query. Layer 34 gets
    # three addresses per source including the merged query and a constant lane.
    reserve=np.flatnonzero((P<0).all(axis=0).any(axis=1))
    q=slot[0]
    k=next(int(v) for v in reserve if v!=q)
    ids=[]
    for t in range(64):
        if t==BLOCK:continue
        ids.append(t*2560+128*((11*t+3)%20)+(37*t+23)%128)
    for s in range(20):
        j=(31*s+117)%128
        while j in (q,k):j=(j+1)%128
        ids.extend([BLOCK*2560+s*128+r for r in (q,k,j)])
    need(len(ids)==123 and len(ids)==len(set(ids)))
    return np.asarray(ids,dtype="<i8")

def run(work):
    obj,registry,K,A=init(work)
    import numpy as np
    m,b,q,_,c=obj
    L,d,_=b.shape
    need((L,d)==(38,2560))
    P=2*b[BLOCK].astype("f8").reshape(20,128,28)-1
    slot=choose(P)
    ids=addresses(P,slot);n=len(ids)
    prod=K.Portable()
    stream=iter(K.tensors(obj,prod))
    counter=[0,0,0]
    def next_tensor(name):
        key,shape,_,pages=next(stream)
        need(name==key,"order")
        x=A.tensor(pages,shape)
        counter[0]+=1;counter[1]+=x.size
        if name in registry:
            need(sha(x)==registry[name],"registered tensor")
            counter[2]+=1
        return x
    def dense(x,params,key):
        return x@params[key+".weight"].T+params[key+".bias"]
    def layer(Y,h,timing):
        X=Y/np.sqrt((Y*Y).mean(1,keepdims=True)+1.e-6)
        drive=dense(X,h,"drive")
        t=.05+.95*A.logistic(dense(X,h,"time"))
        mask=A.logistic(dense(X,h,"gate"))
        if timing=="mixed":t[n:]=(((ids*73+19)%257)/128).astype("<f4")[:,None]
        elif timing!="nominal":t[n:]=float(timing)
        B=U=np.full((n,d),.5,dtype="<f4")
        for sl in (slice(0,n),slice(n,None)):
            B,U=A.step(drive[sl],t[sl],B,U)
            mask[sl]*=6*(B-.375)
        result=Y+np.float32(1/np.sqrt(L))*dense(mask,h,"out")
        need(result.dtype==np.float32 and np.isfinite(result).all(),"state")
        return result
    y=A.pairs(ids,d)@next_tensor("input_projection.weight").T+next_tensor("input_projection.bias")
    states={}
    edits={}
    for i in range(L):
        block={k+"."+p:next_tensor(f"blocks.{i}.{k}.{p}")
               for k in ("drive","time","gate","out") for p in ("weight","bias")}
        if i<BLOCK:
            y=layer(y,block,"nominal")
        elif i==BLOCK:
            before={k:sha(z) for k,z in block.items()}
            for mode,times in [("base",("nominal","2")),("center",("nominal","2")),
                 ("no_intercept",("2",)),("local",("nominal","0","2","mixed","8"))]:
                edited=rewrite(block,obj,mode,slot)
                edits[mode]=describe(block,edited)
                for timing in times:
                    states[mode+"_"+timing]=layer(y,edited,timing)
                del edited
            need(before=={k:sha(z) for k,z in block.items()},"parent mutation")
        else:
            for name,start in states.items():
                states[name]=layer(start,block,"nominal")
        del block
    heads={}
    for name in m["order"]:
        for p in ("weight","bias"):
            heads[name+"."+p]=next_tensor(f"heads.{name}.{p}")
    need(next(stream,None) is None and counter[0]==8*L+16 and counter[2]==len(registry))
    def read(Y,h):return np.hstack([dense(Y,h,k) for k in m["order"]])[n:]
    outputs={name:read(v,heads) for name,v in states.items()}
    with_bias=dict(heads)
    for key in m["order"]:with_bias[key+".bias"]=np.full(4,-GLOBAL,dtype="<f4")
    edits["head_additional"]=describe(heads,with_bias)
    for timing in ("nominal","2"):
        outputs["head_"+timing]=read(states["center_"+timing],with_bias)
    target=ids//d==BLOCK
    valid=ids<L*d
    other=valid&~target
    invalid=~valid
    active=b.reshape(-1,28)
    stats={}
    for name,s in outputs.items():
        need(s.dtype==np.float32 and np.isfinite(s).all())
        ref=outputs["base_nominal"]
        cold={}
        for arm,mask in [("target",target),("other",other),("unused",invalid)]:
            y=s[mask]
            z=ref[mask]
            record=dict(n=int(mask.sum()),values=y.size,
                        abs_max=float(abs(y).max()),abs_min=float(abs(y).min()),
                        max_change_from_parent=float(abs(y-z).max()),
                        sign_changes=int(((y>0)!=(z>0)).sum()))
            if arm!="unused":record["errors"]=int(((y>0)!=active[ids[mask]]).sum())
            cold[arm]=record
        strict=all(not cold[k]["errors"] and cold[k]["abs_min"]>.9 for k in ("target","other"))
        strict=bool(strict and cold["unused"]["abs_max"]<.01)
        stats[name]=dict(scores=sha(s),passes_prior_thresholds=strict,**cold)
    return dict(slot=list(slot),source34=sha(b[BLOCK]),activation_bias=BIAS,gain=GAIN,
                head_bias=-GLOBAL,requests=n,request_digest=sha(ids),tensors=counter[0],
                parameters=counter[1],checked_registry_matrices=counter[2],original_layers=L,
                authority=m["authority"],edits=edits,arms=stats,unused_counted_as_labels=False)

if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2,allow_nan=False))
