"""Development repeat with corrected gate settings. Run all 38 blocks with actual emitted tensor bytes."""
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from stabilize import revised
from patch import BLOCK,BIAS,GAIN,init,choose,describe,sha,need
from trial import addresses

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
            for mode,times in [("base",("nominal","2")),("unit",("nominal","2")),
                 ("nobias",("2",)),("guard",("nominal","0","2","mixed","8"))]:
                edited=revised(block,obj,mode,slot)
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
    projected=json.loads((D/"STABLE.json").read_bytes())
    for k,diff in projected.items():
        if edits[k]!=diff["edits"]:raise ValueError("mismatch "+k+" "+str([j for j in edits[k] if edits[k][j]!=diff["edits"][j]]))
    old=json.loads((D/"FIRST.json").read_bytes())
    for k in ("base_nominal","base_2"):
        need(sha(outputs[k])==old["arms"][k]["scores"],"parent differs")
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
                head_bias=0.,requests=n,request_digest=sha(ids),tensors=counter[0],
                parameters=counter[1],checked_registry_matrices=counter[2],original_layers=L,
                authority=m["authority"],edits=edits,arms=stats,unused_counted_as_labels=False)

if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2,allow_nan=False))
