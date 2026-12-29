"""Integer certificates for small Dirichlet(1/2) finite-row confidence sets."""
from fractions import Fraction as F
from math import prod, nextafter, inf
from functools import lru_cache

U=1<<96

def need(ok,what):
    if not ok:raise ValueError(what)

def floor(a):
    return a.numerator//a.denominator

def ceil(a):
    return -floor(-a)

@lru_cache(None)
def exponential(t):
    """Outward integer bounds for U exp(-t) on [0,16]."""
    t=F(t)
    need(0<=t<=16,'span')
    term=F(1)
    total=term
    for i in range(1,37):
        term*=(-t)/(32*i)
        total+=term
    lo=floor((total-term)*U)
    hi=ceil(total*U)
    for _ in range(5):
        lo=lo*lo//U
        hi=(hi*hi+U-1)//U
    need(0<lo<=hi<=U,'exponential')
    return lo,hi

@lru_cache(maxsize=256)
def series(x):
    """Bounds on log(1/x) for 1/2 <= x <= 1."""
    need(F(1,2)<=x<=1,'series')
    u=(1-x)/(1+x)
    power=u
    v=F(0)
    for j in range(36):
        v+=2*power/(2*j+1)
        power*=u*u
    return v,v+2*power/(73*(1-u*u))

def neglog(v):
    need(0<v<=1,'log')
    k=0
    while v<F(1,2):
        k+=1
        v*=2
    a,b=series(v)
    c,d=series(F(1,2))
    return a+k*c,b+k*d

def likelihood(ks,alpha,rows):
    n=sum(ks)
    numer=prod(prod(range(1,2*k,2))for k in ks)
    denom=prod(len(ks)+2*j for j in range(n))
    return alpha*F(numer,denom*rows)

def equation(ks,c,K):
    """Construct a rational law and a supporting upper bound. Costs are integers."""
    n=sum(ks)
    G=n*U
    seen=[i for i,k in enumerate(ks)if k]
    peak=max(c)
    empirical=[k*U for k in ks]
    threshold=ceil(K*(G**n))
    def feasible(q):
        return prod(q[i]**ks[i] for i in seen)>=threshold
    need(feasible(empirical),'empirical')
    def round_mass(raw):
        size=sum(raw)
        q=[(x*G)//size for x in raw]
        q[max(seen,key=lambda i:raw[i])]+=G-sum(q)
        return q
    def proposal(lam):
        # Reciprocal law on the observed support. Round with integer arithmetic.
        raw=[0]*len(c)
        for i in seen:
            raw[i]=ks[i]*U**4//(lam-c[i])
        return round_mass(raw)
    if min(c[i] for i in seen)==peak:
        return dict(lam=peak,t=0,q=empirical)
    if peak>max(c[i]for i in seen) and feasible(proposal(peak)):
        q0=proposal(peak)
        pos=c.index(peak)
        def mix(w):
            q=[x*w//G for x in q0]
            q[pos]=G-sum(q)
            return q
        a,b=0,G
        while a+1<b:
            m=(a+b)//2
            if feasible(mix(m)):b=m
            else:a=m
        q=mix(b)
        lam=peak
    else:
        low=peak
        high=peak+U
        while not feasible(proposal(high)):
            high+=high-peak
            need(high-peak<1<<170,'search span')
        while low+1<high:
            m=(low+high)//2
            if feasible(proposal(m)):high=m
            else:low=m
        lam=high
        q=proposal(lam)
    # Weighted AM-GM certificate. Only the final integer inequalities are trusted.
    cap=K.numerator*n**n*prod((lam-c[i])**ks[i]for i in seen)
    factor=K.denominator*prod(ks[i]**ks[i] for i in seen)
    a,b=0,lam-min(c)+1
    while a+1<b:
        mid=(a+b)//2
        if mid**n*factor<=cap:a=mid
        else:b=mid
    return dict(q=q,lam=lam,t=a)

def verify(ks,c,K,w):
    n=sum(ks)
    G=n*U
    q=w['q']
    lam=w['lam'];t=w['t']
    need(len(q)==len(ks)==len(c) and all(type(a)is int and a>=0 for a in q) and sum(q)==G,'simplex')
    need(type(lam)is int and type(t)is int and lam>=max(c) and t>=0,'dual')
    seen=[i for i,k in enumerate(ks) if k]
    need(K.denominator*prod(q[i]**ks[i] for i in seen)>=K.numerator*G**n,'primal')
    need(K.denominator*t**n*prod(ks[i]**ks[i] for i in seen)
         <=K.numerator*n**n*prod((lam-c[i])**ks[i] for i in seen),'support inequality')
    return q,min(lam-t,max(c))

def outward(v,up):
    z=float(v)
    if (F(z)<v if up else F(z)>v):
        z=nextafter(z,inf if up else -inf)
    need(F(z)>=v if up else F(z)<=v,'conversion')
    return z

def certify(counts,payoff,eta,rows,alpha,proof=None):
    ks=list(counts)
    need(1<=len(ks)==len(payoff)<=8 and all(type(k)is int and k>=0 for k in ks)
         and 1<=sum(ks)<=256 and type(rows)is int and 1<=rows<=2**24,'counts')
    x=list(map(F,payoff))
    eta=F(eta);alpha=F(alpha)
    need(F(1,256)<=eta<=16 and F(1,2**32)<=alpha<1 and all(abs(z)<=2**20 for z in x),'input')
    anchor=min(x)
    K=likelihood(ks,alpha,rows)
    L,H=zip(*(exponential(eta*(v-anchor))for v in x))
    upper=list(H)
    lower=[-l for l in L]
    if proof is None:proof=[equation(ks,c,K)for c in [upper,lower]]
    need(len(proof)==2,'two directions')
    q,a=verify(ks,upper,K,proof[0])
    r,b=verify(ks,lower,K,proof[1])
    def dot(q,c):
        return F(sum(m*v for m,v in zip(q,c)),sum(q)*U)
    def bound(lo,hi):
        need(0<lo<=hi<=1,'moment')
        low=anchor+neglog(hi)[0]/eta
        high=anchor+neglog(lo)[1]/eta
        return [outward(max(low,min(x)),False),outward(min(high,max(x)),True)]
    ans=dict(lower=bound(dot(q,L),F(a,U)),upper=bound(F(-b,U),dot(r,H)),
             nominal=bound(dot(ks,L),dot(ks,H)))
    need(all(a<=b for a,b in ans.values()),'enclosures')
    return ans,proof
