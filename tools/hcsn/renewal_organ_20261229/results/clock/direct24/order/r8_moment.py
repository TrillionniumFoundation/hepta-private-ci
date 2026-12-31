"""Likelihood moments for adaptive Bernoulli drifts, certified by integer powers."""
from pathlib import Path
from functools import lru_cache
import math,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r7_core import need
D=10**6
S=10**9
T=10**18
def up(n,d):return -((-n)//d)
def one(p,t,k):
    # E_p[(dP_t / dP_p)^k] in units T, rounded up.
    need(0<p<D and 0<t<D and type(k)is int and k>=2,'moment')
    return up(T*t**k,D*p**(k-1))+up(T*(D-t)**k,D*(D-p)**(k-1))
@lru_cache(16384)
def worst(p,ppm,k,reverse):
    vals=[]
    for t in (p-ppm,p+ppm):vals.append(one(t,p,k)if reverse else one(p,t,k))
    return max(vals)
@lru_cache(16384)
def moment(law,ppm,k,reverse):
    name,n,p,h,sw=law
    need(type(ppm)is int and 0<=ppm<D//8,'rate')
    v=worst(p*(D//20),ppm,k,reverse)**n
    steps=n
    if h:
        need(not sw,'stochastic only')
        v*=worst(h*(D//8),ppm,k,reverse)**(n-1)
        steps+=n-1
    return up(v,T**(steps-1))
def root(n,p):
    # A floating hint does not enter acceptance.
    if not n:return 0
    a=int(math.exp(math.log(n)/p))
    if a**p>n:a-=1
    if (a+1)**p<=n:a+=1
    need(a**p<=n<(a+1)**p,'power')
    return a
def bound(P,law,ppm,k,upper):
    need(type(P)is int and 0<=P<=S,'event')
    m=moment(law,ppm,k,not upper)
    if upper:
        x=m*S*P**(k-1)
        # S-scaled upper on Q(E). Use a floor only after subtracting one.
        v=0 if not x else min(S,1+root((x-1)//T,k))
        need(v==S or v**k*T>=x,'upper')
    else:
        x=T*P**k
        v=root(x//(S*m),k-1)
        need(v**(k-1)*S*m<=x,'lower')
    return v
def choices(law,ppm,P):
    # Purely a proposal for which exact integers to examine.
    name,n,p,h,sw=law
    variance=n*400/(p*(20-p))
    if h:variance+=(n-1)*64/(h*(8-h))
    typical=math.sqrt(2*math.log(S/max(P,1))/variance)*D/max(ppm,1)
    return sorted({min(2400,max(2,int(typical*t)))for t in (.85,1.,1.15)})
def optimal(law,ppm,p,upper):
    z=[(bound(p,law,ppm,k,upper),k)for k in choices(law,ppm,p)]
    return (min(z)if upper else max(z))
def evaluate(z,law,ppm):
    # Compare to the original parent.
    lower,kr=optimal(law,ppm,z['repair'][0],False)
    loss,kl=optimal(law,ppm,z['damage'][1],True)
    old,ko=optimal(law,ppm,z['old'][0],False)
    fail,kf=optimal(law,ppm,S-z['old'][0],True)
    parent=max(old,S-fail)
    net=lower-loss
    threshold=S//20 if law[0]in ('static','long')else 0
    margin=parent-100*loss
    return dict(ppm=ppm,net=net,old=parent,damage=loss,repair=lower,
                conditional=up(S*loss,max(1,parent)),orders=[kr,kl,ko,kf],
                margin=margin,passed=bool(net>threshold and margin>0))
def search(z,law,upper=10000):
    lo=0;hi=upper
    while hi-lo>1:
        m=(lo+hi)//2
        if evaluate(z,law,m)['passed']:lo=m
        else:hi=m
    q=evaluate(z,law,lo)
    need(q['passed'],'no radius')
    return q
