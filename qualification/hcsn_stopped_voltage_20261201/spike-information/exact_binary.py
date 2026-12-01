"""Independently calculate the randomized minimax error for a single clock with iid repeats."""
import json
from scipy.stats import binom
from information import categories, lower

def risk(n,p0,p1):
    # Predict the nearer wall for counts above k and with probability r on the tie k.
    lo,hi=0,n
    while lo<hi:
        k=(lo+hi)//2
        if binom.cdf(k,n,p0)>=binom.sf(k,n,p1): hi=k
        else: lo=k+1
    k=lo
    a=binom.cdf(k,n,p0);b=binom.sf(k,n,p1)
    m0=binom.pmf(k,n,p0);m1=binom.pmf(k,n,p1)
    r=(a-b)/(m0+m1)
    assert 0<=r<=1
    return float(max(a-r*m0,b+r*m1)),k,float(r)
def solve(d):
    a=-.25;gap=.05
    p0=categories(d,a,[1])[0][0];p1=categories(d+gap,a,[1])[0][0]
    lower_n=lower(d,a,[1])['minimum_independent_paths']
    lo,hi=1,lower_n
    while risk(hi,p0,p1)[0]>.05:hi*=2
    while lo<hi:
        mid=(lo+hi)//2
        if risk(mid,p0,p1)[0]>.05:lo=mid+1
        else:hi=mid
    n=lo;best=risk(n,p0,p1);before=risk(n-1,p0,p1)
    assert lower_n<=n and before[0]>.05>=best[0]
    return dict(d=d,p0=p0,p1=p1,information_lower=lower_n,exact_minimum=n,at_minimum=best,one_fewer=before)
if __name__=='__main__':print(json.dumps([solve(d) for d in (.25,.75,1.5,3.,4.)],indent=2))
