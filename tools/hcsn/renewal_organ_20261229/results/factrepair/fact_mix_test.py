"""Exhaust all ten-slot widths and stopping depths. Supply a matching dual witness."""
from pathlib import Path
from fractions import Fraction as F
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fact_repair import Paths,LIMIT,check
from fact_branch import Branch
from fact_mix import Mixed,profile,paid

def proof(w,h):
    k,d,prob,r=profile(w,h)
    def ratio(n,j):return F(paid(n,j,h),min(n,h))
    extrema=[max(ratio(i,j) for i in range(1,w+1)) for j in range(1,w+2)]
    check(min(extrema)==extrema[k-1]==d,'deterministic')
    check(min(prob.values())>=0 and sum(prob.values())==1,'primal')
    costs=[sum(q*ratio(i,j) for j,q in prob.items()) for i in range(1,w+1)]
    check(max(costs)==r,'expected worst')
    # A matching distribution on adversarial stopping depths. Min expected
    # competitive ratio over all deterministic thresholds equals the primal.
    if w<=h or h==1:dual={1:F(1)}
    else:
        J=min(h-1,w-h)
        # In raw-cost units let b_w=1. For each k<J indifferent between
        # buying at k and k+1 gives (h-1)b_k = sum_{i>k} b_i.
        # k=J compares to J+1. No support is required at h if w>=2h.
        b={w:F(1),J:F(1,h-1)}
        for i in range(J-1,0,-1):b[i]=sum(b.values())/(h-1)
        t=sum(min(i,h)*v for i,v in b.items())
        dual={i:v*min(i,h)/t for i,v in b.items()}
    check(min(dual.values())>=0 and sum(dual.values())==1,'dual mass')
    lower=[sum(q*ratio(i,j) for i,q in dual.items()) for j in range(1,w+2)]
    check(min(lower)==r,'dual')
    return dict(threshold=k,deterministic=d,randomized=r,probability=prob,dual=dual)

def synthetic(width,h):
    # All slots occupied. Number of distinct requests is hidden by a self-loop.
    p='r'
    jobs={0:(0,(p,)*width)}
    known={(p,i):i for i in range(width,10)}
    tested=0
    for n in range(1,width+1):
        b=Branch.seed([(p,i,i+1 if i<n-1 else i,'s') for i in range(10)])
        for trial in range(4):
            mix=Mixed(b.formula,b.page,h,known,randomized=trial!=0,seed=1234+trial)
            c=Paths.capture(jobs,mix,known=known)
            check(c.answer(0)==n-1,'repeated path')
            z=mix.invoice()
            k=mix.limits[p,0]
            check(z['paid']==paid(n,k,h) and z['offline_optimum']==min(n,h)
                  and z['distinct']==n==c.stats['reader_calls'],'billing')
            tested+=1
    return tested

def main():
    total=depths=checks=0
    table={}
    for w in range(1,11):
        for h in range(1,13):
            q=proof(w,h)
            if w==10:table[h]=q
            total+=1;depths+=w*(w+1)
            checks+=synthetic(w,h)
    tail=Branch.seed([(0,LIMIT-1,LIMIT-1,'self')])
    mix=Mixed(tail.formula,tail.page,8)
    check(mix(0,LIMIT-1)==LIMIT-1 and mix.invoice()['paid']==1,'tail')
    return dict(width_price_cases=total,depth_threshold_pairs=depths,
                synthetic_replays=checks,tail_pages=True,width_ten=table)

if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=1,default=str))
