"""A posteriori lower bound on readout sparsity, no target data.

All abs(activations)<=1. A terminal win entails nonnegative signed logit
and signed logit >= 2*Q_j for each legal j because tanh(x/2)<=x/2 for x>=0.
"""
from sparse_action import (np, BASE, CTX, options, descendants, possible, F,
                           Counter, allocations, orbit, json, sha256,
                           codec, actuate)
from policy import HERE, worlds
from sparse_testset import SEED, hash_file


def certificate(pred,legal,y):
    sz=F(float((2*y-1)*pred["logit"]))
    result=[]
    for counts in allocations(2,tuple(legal[1:4])+(True,)):
        best=None
        for j in range(4):
            if not legal[j]:
                continue
            excess=2*F(float(pred["q"][j]))-sz
            squared=F(25,64)*(counts[3]+(4*counts[j-1] if j else 0))
            if excess>0 and excess**2>squared+F(1,10**9):
                best=dict(allocation=counts,constraint=j,excess_squared=str(excess**2),
                          cauchy_squared=str(squared))
                break
        if best is None:
            return
        result.append(best)
    return result


def witness(i,p,pressure):
    public=next(orbit(p,pressure))
    items={}
    def hook(prefix,state,pred,leaves):
        out=options(public,state,pred,leaves,Counter(),("direct",),(2,4))
        if "direct_4" in out:
            items[prefix]=state,pred,out
    descendants(public,CTX.initial(public),(),hook,[])
    if not items:
        return
    for prefix in sorted(items,key=len):
        if any(prefix[:n] in items for n in range(len(prefix))):
            continue
        state,pred,out=items[prefix]
        if "direct_2" in out or not all(a!=-1 or public["failure_probability"]>0 for _,a in prefix):
            continue
        q,trials=out["direct_4"]
        for y in possible(q):
            cert=certificate(pred,CTX.legal(public,state),y)
            if cert and len(trials[y][0])==3:
                assert actuate(public,state,trials[y],y) is not None
                return dict(index=i,prefix=prefix,required_label=y,submit_one_probability=str(q),
                         scores=pred["q"],logit=pred["logit"],legal=CTX.legal(public,state),
                         triple=trials[y],proof=cert)


def run():
    samples=worlds.sample(SEED,2048,"act_sparse")
    out={}
    for name,stress in [("iid",False),("stress",True)]:
        for i,p in enumerate(samples):
            item=witness(i,p,stress)
            if item:
                out[name]=item
                break
    return dict(pins={f:hash_file(HERE/f) for f in ("necessity.py","sparse_action.py")},
                witnesses=out)


if __name__=="__main__":
    print(json.dumps(run(),indent=1))
