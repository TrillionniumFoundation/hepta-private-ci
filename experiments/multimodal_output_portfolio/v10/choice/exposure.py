"""Shared-state versus private-state output allocations using the same two-stage loss tables."""
from belief import np,json,law,tables,OPEN,TREES,ETA
from itertools import combinations_with_replacement
from scipy.optimize import minimize


def value(p,loss,x,eta=ETA):
    z=loss.T@x
    tilted=p*np.exp(eta*z)
    return float(np.log(tilted.sum())/eta),loss@(tilted/tilted.sum())


def solve(p,loss,quadratic=False):
    # A concave utility translated to the convex loss certainty equivalent.
    d=len(loss)
    x=np.ones(d)/d
    if quadratic:
        mu=loss@p
        residual=loss-mu[:,None]
        cov=(residual*p)@residual.T
        def f(a):
            v=ETA*(cov@a)
            return float((mu+v/2)@a),mu+v
    else:
        f=lambda a:value(p,loss,a)
    result=minimize(f,x,jac=True,method="SLSQP",bounds=[(0.,1.)]*d,options={"ftol":1.e-14,"maxiter":500},
                constraints={"type":"eq","fun":lambda q:q.sum()-1,"jac":lambda q:np.ones(d)})
    x=result.x.clip(min=0.)
    x/=x.sum()
    # Within-face pairwise exchanges. Stop only after verifying a global affine lower bound.
    for _ in range(8000):
        v,g=f(x)
        gap=x@g-g.min()
        if gap<2.e-10:
            break
        buy=int(g.argmin())
        sell=int(np.where(x>1.e-13,g,-np.inf).argmax())
        direction=np.eye(d)[buy]-np.eye(d)[sell]
        lo,hi=0.,x[sell]
        if f(x+hi*direction)[1]@direction<=0:
            lo=hi
        else:
            for _ in range(38):
                mid=(lo+hi)/2
                if f(x+mid*direction)[1]@direction<=0:
                    lo=mid
                else:
                    hi=mid
        x+=lo*direction
    v,g=f(x)
    gap=x@g-g.min()
    assert abs(x.sum()-1)<1.e-10 and x.min()>=0 and gap<1.e-7
    return x,float(gap),float(v)


def run_exposure():
    p,w=law()
    _,loss=tables(w)
    mixes={n:np.array(list(combinations_with_replacement(range(len(TREES)),n)),dtype=int) for n in (1,2,4)}
    result=[]
    for prob,t in zip(p,loss,strict=True):
        x,gap,exact=solve(prob,t)
        y,err,quad=solve(prob,t,True)
        _,open_gap,pre=solve(prob,t[OPEN])
        pure=np.exp(ETA*t)@prob
        ce=lambda z:float(np.log(z)/ETA)
        def realized(a):
            return {"ce":value(prob,t,a)[0],"lottery":ce(pure@a),
                     "support":[[i,round(float(u),11)] for i,u in enumerate(a) if u>1.e-10]}
        rows={}
        for n,candidates in mixes.items():
            common=np.exp(ETA*t[candidates].mean(axis=1))@prob
            idx=int(common.argmin())
            single=np.exp((ETA/n)*t)@prob
            private=n*ce(single.min())
            rows[str(n)]=dict(shared=ce(common[idx]),shared_ids=candidates[idx].tolist(),
                independent=private,private_id=int(single.argmin()),combinations=len(candidates))
            assert exact<=ce(common[idx])+1.e-8 and private<=ce(pure.min())+1.e-8
        assert exact<=pre+1.e-8 and exact<=value(prob,t,y)[0]+1.e-8
        assert ce(pure.min())<=ce(pure@x)+1.e-9
        result.append(dict(pure=ce(pure.min()),open=pre,exact=realized(x),mean_variance=realized(y),
                quadratic_estimate=quad,uniform=value(prob,t,np.ones(len(t))/len(t))[0],
                gaps=[gap,err,open_gap],blocks=rows))
    return result


if __name__=="__main__":
    with open("result.json","w") as f:
        json.dump(run_exposure(),f,separators=(",",":"),allow_nan=False)
