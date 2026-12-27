"""Solve a constrained common-information problem with an expected message cap."""
from reveal import *
# BEGIN

def knot(book,x,static):
    y=price(book,x,linear=True)
    if static:
        a=y["mask"].bit_count()
        return (a,y["static"]-x*a,{"mask":y["mask"],"start":y["static_start"]})
    return y["traffic"],y["value"]-x*y["traffic"],{"start":y["start"],"tree":y["tree"]}

def envelope(book,cap,static=False,tol=2e-11):
    # Minimize the moment, subject to E[N] <= cap. Draw between at most two
    # complete policies, independently of the latent state and measurement noise.
    if not 0<=cap<=4:
        raise ValueError("expected cap")
    high=knot(book,0.,static)
    if high[0]<=cap:
        return dict(ce=float(np.log(high[1])/ETA),rate=high[0],gap=0.,price=0.,
                    mix=[[1.,high[2]]])
    low=knot(book,32.,static)
    # Every deterministic nonempty public tree has at least one message.
    assert low[0]==0.
    for _ in range(100):
        x=(low[1]-high[1])/(high[0]-low[0])
        assert x>=-1e-12
        x=max(x,0.)
        next_k=knot(book,x,static)
        alpha=(cap-low[0])/(high[0]-low[0])
        upper=low[1]*(1-alpha)+high[1]*alpha
        lower=next_k[1]+x*(next_k[0]-cap)
        assert upper>=lower-3e-12
        if upper-lower<tol:
            weights=[[1-alpha,low[2]],[alpha,high[2]]]
            return dict(ce=float(np.log(upper)/ETA),rate=float(cap),price=x,
                        gap=max(0.,float(np.log(upper/lower)/ETA)),mix=weights)
        if next_k[0]>cap:
            high=next_k
        else:
            low=next_k
    raise ArithmeticError("envelope failed")

def check_mixture(p,t,e,plan):
    rate=total=0.
    for w,path in plan["mix"]:
        v,mass,_=replay(p,t,e,path)
        rate+=w*(mass@np.arange(5))
        total+=w*v
    assert abs(np.log(total)/ETA-plan["ce"])<1e-11 and abs(rate-plan["rate"])<1e-11

def quotas(schedule=(0.,.02,.10,.20,.35,.50),caps=(.5,1.,1.5,2.,2.5,3.)):
    laws,w=law()
    _,loss=tables(w)
    results=[]
    gap=0.
    for p,t in zip(laws,loss):
        group=[]
        for e in schedule:
            record=stops(p,t,[e])
            row=[]
            for q in caps:
                dyn=envelope(record,q)
                static=envelope(record,q,True)
                hard=price(record,0.,int(q))
                check_mixture(p,t,e,dyn)
                gap=max(gap,dyn["gap"],static["gap"])
                assert dyn["ce"]<=min(static["ce"],np.log(hard["value"])/ETA)+1e-10
                row.append([dyn["ce"],static["ce"],np.log(hard["value"])/ETA,
                            np.log(hard["static"])/ETA,dyn["rate"],static["rate"]])
            group.append(row)
        results.append(group)
    x=np.array(results)
    return {"noise":list(schedule),"quota":list(caps),"max_gap":float(gap),
            "mean":x.mean(0).round(11).tolist(),
            "better":(x[:,:,:,0]+1e-9<x[:,:,:,1]).sum(0).tolist(),
            "better_hard":(x[:,:,:,2]+1e-9<x[:,:,:,3]).sum(0).tolist()}
# END
