"""Compare one fixed adaptive plan with every preselected set under a noise interval."""
from reveal import *
# BEGIN
from math import exp,sqrt,log
DESIGN=.02
PRICE=.02

def bounds(steps=4):
    # No empirical fits. This grid is only for enclosing whole intervals.
    grid=np.linspace(.016,.024,steps+1)
    p,w=law()
    _,loss=tables(w)
    out=[]
    for prob,t in zip(p,loss):
        nominal=price(stops(prob,t,[DESIGN]),PRICE)
        upper=exp(ETA*(t.max()+4*PRICE))
        delta=np.max(np.diff(grid))
        slack=120*(upper-1.)*delta**2
        diffs=[]
        for e in grid:
            base=price(stops(prob,t,[e]),PRICE)["static"]
            v,dist,_=replay(prob,t,e,nominal,PRICE)
            diffs.append(float(base-v))
        guaranteed=min(diffs)-slack-1.e-10
        lower=log(1.+guaranteed/upper)/ETA if guaranteed>0 else None
        breaks=[]
        for e in (.02,.10,.20,.35,.50):
            v,m,_=replay(prob,t,e,nominal,PRICE)
            # No public observation. Use a private comparator from the nominal model.
            if not breaks:
                private=price(stops(prob,t,[DESIGN]),PRICE,0)
            cost=replay(prob,t,e,private,PRICE)[0]
            breaks.append([e,log(v/cost)/ETA,float(m@np.arange(5))])
        out.append(dict(grid_difference=diffs,curvature_penalty=slack,
                        moment_lower=guaranteed,ce_lower=lower,vs_frozen_private=breaks,
                        plan=nominal))
    return dict(grid=grid.tolist(),design=DESIGN,price=PRICE,rows=out)
# END

def activation(n,alpha=.05):
    # Exact one-sided binomial tails for an independent public pilot, one
    # disagreement indicator per pair. Split alpha across both endpoints.
    from scipy.stats import binom
    def q(e):
        return 2*e*(1-e)
    a,b=q(.016),q(.024)
    left=int(binom.isf(alpha/2,n,a))+1
    right=int(binom.ppf(alpha/2,n,b))-1
    if left>right:
        return [n,None,0.]
    assert binom.sf(left-1,n,a)<=alpha/2+1e-12 and binom.cdf(right,n,b)<=alpha/2+1e-12
    return [n,[left,right],float(binom.cdf(right,n,q(.02))-binom.cdf(left-1,n,q(.02)))]

if __name__=="__main__":
    result=bounds(int(sys.argv[1]) if len(sys.argv)>1 else 4)
    result["pilot"]=[activation(n) for n in (1000,2500,5000,10000,20000)]
    print(json.dumps(result,indent=2,allow_nan=False))
