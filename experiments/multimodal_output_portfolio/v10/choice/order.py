"""Independent controlled-law recursion and finite-sample parity learning."""
from functools import lru_cache
from itertools import product
from math import exp,log
import json


def analytic(n,k,amplitude,error):
    return (1+amplitude*(1-2*error)**(k-1)/2)/2**(n-k)


def solve(n,k,amplitude,error):
    # A signed state marks each previously repaired bit with its noisy pre-repair readout.
    bits=list(product((0,1),repeat=n))
    prior=[(1+amplitude*(-1)**sum(b[:-1]))/2**n for b in bits]
    @lru_cache(None)
    def best(state):
        free=[i for i,z in enumerate(state) if z<0]
        if len(free)==n-k:
            ans=0.
            for b,p in zip(bits,prior):
                if any(b[i] for i in free):
                    continue
                for i,s in enumerate(state):
                    if s>=0:
                        p*=1-error if b[i]==s else error
                ans+=p
            return ans
        # Each child is weighted by its own full path probability.
        return max(sum(best(state[:i]+(s,)+state[i+1:]) for s in (0,1)) for i in free)
    return best((-1,)*n),best.cache_info().currsize


def wrong(t,signal):
    # Stable binomial recurrence below the midpoint plus a fair coin on ties.
    if signal==1:
        return 0. if t else .5
    p=(1.+signal)/2
    q=1.-p
    mid=t//2
    from math import lgamma
    z=exp(lgamma(t+1)-lgamma(mid+1)-lgamma(t-mid+1)+mid*log(p)+(t-mid)*log(q))
    err=z if t%2 else z/2
    for i in range(mid,0,-1):
        z*=i*q/((t-i+1)*p)
        err+=z
        if z<1e-18:
            break
    return err


def needed(signal,target=.05):
    if signal==0.:
        return None
    left,right=0,1
    while wrong(2*right+1,signal)>target:
        right*=2
    while left<right:
        m=(left+right)//2
        if wrong(2*m+1,signal)<=target:
            right=m
        else:
            left=m+1
    return 2*right+1


def run():
    cases=states=0
    biggest=0.
    for n in range(3,9):
        for k in range(2,n):
            for a,e in product((-.8,.8),(.0,.1,.35,.5)):
                v,c=solve(n,k,a,e)
                delta=abs(v-analytic(n,k,abs(a),e))
                assert delta<2.e-12
                cases+=1
                states+=c
                biggest=max(biggest,delta)
    sizes=[]
    for n,e in product((4,8,12,16),(.0,.05,.1,.15)):
        s=.8*(1-2*e)**(n-1)
        t=needed(s)
        sizes.append([n,e,s,t,wrong(t,s),wrong(t-2,s) if t>1 else None])
    # NDU exponential loss for a failed package. Compare chosen repair depth including price.
    depths=[]
    for n,error,price in product((4,8),(.05,.35),(.04,.12,.24)):
        vals=[]
        for k in range(n+1):
            p=analytic(n,k,.8,error) if 2<=k<n else (1.8/2**(n-k) if k<=1 else 1.)
            vals.append(k*price+log(p+(1-p)*exp(3.))/3.)
        depths.append([n,error,price,min(range(n+1),key=vals.__getitem__),vals])
    return dict(checks=cases,states=states,error=biggest,samples=sizes,depths=depths)


if __name__=="__main__":
    with open("result.json","w") as out:
        json.dump(run(),out,separators=(",",":"),allow_nan=False)
