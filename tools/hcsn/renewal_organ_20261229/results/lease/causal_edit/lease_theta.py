"""Certify arbitrary-history scalar lowpass error against the reciprocal law.
Integer intervals including all binary64 constants, except decimal.exp, used
with excess precision and explicit outward rounding. No special-function oracle.
"""
import decimal
from fractions import Fraction as F
from math import isqrt
from functools import lru_cache
import numpy as np
from lease_setup import need
L=80
S=10**L
C=decimal.Context(prec=198)
X=decimal.Context(prec=101)
def ceil(a,b):
    return -((-a)//b)
def exact(x):
    a,b=float(x).as_integer_ratio()
    need(S%b==0,'binary parameter underflows proof scale')
    return a*(S//b)
def atan(n):
    return sum((F((-1)**i,(2*i+1)*n**(2*i+1)) for i in range(80)),F(0)), F(1,161*n**161)
p1,u1=atan(5)
p2,u2=atan(239)
pl=16*p1-4*(p2+u2)
pu=16*(p1+u1)-4*p2
P=pl.numerator*S//pl.denominator
need(P+2>=pu*S,'pi enclosure')
def exp_floor(k):
    # k / S^2 exact. For k >=0 permit only argument <=40.
    if k<=-200*S*S:return 0,1
    need(k<=40*S*S and abs(k)<10**197,'exp domain')
    a=C.scaleb(decimal.Decimal(k),-2*L)
    b=int(C.scaleb(X.exp(a),L))
    # At 101 significant digits, even exp(40)<1e18 incurs <1 ulp of 10^-80.
    return max(0,b-1),b+2
def law(t):
    # return interval for K(t) and 1/sqrt(pi*t)
    inv=isqrt(S**4//((P+2)*t)),isqrt(S**4//(P*t))+1
    if t<40*S:
        # K(t)=e^t-2 sqrt(t/pi) sum_{j>=0} (2t)^j/(2j+1)!!
        low=hi=a=b=S
        j=0
        while True:
            j+=1
            den=(2*j+1)*S
            a=a*2*t//den;b=ceil(b*2*t,den)
            if 4*t<=den and b<=100:
                hi+=2*b
                break
            low+=a;hi+=b
        e,f=exp_floor(t*S)
        return (e-ceil(2*t*inv[1]*hi,S*S),f-2*t*inv[0]*low//(S*S)),inv
    # Stieltjes expansion: adjacent partial sums bracket the true value.
    low=hi=a=b=S
    for j in range(1,41):
        a=a*(2*j-1)*S//(2*t);b=ceil(b*(2*j-1)*S,2*t)
        if j==40:hi+=b
        elif j%2:low-=b;hi-=a
        else:low+=a;hi+=b
    return (low*inv[0]//S,ceil(hi*inv[1],S)),inv
def fmt(i):
    sign='-' if i<0 else ''
    return sign+str(abs(i)//S)+'.'+str(abs(i)%S).zfill(L)
def certify(m):
    rates=[exact(x) for x in m.rates]
    wt=[exact(x) for x in m.memory_weights]
    mass=sum(wt)
    # term at lag 0 has finite weight and finite rate
    first=S//2**20
    last=S*2**20
    need(all(r>0 for r in rates+wt) and mass<2*S and min(rates)*last>=150*S*S
         and max(rates)<7000*S and sum(r*w for r,w in zip(rates,wt))<100*S*S,'tail')
    # large-lag ratio bound 20000*144*t^(3/2) exp(-r_min*t) < 1.
    need(20000*144*2**30<2**150,'tail ratio')
    @lru_cache(None)
    def sample(t):
        (k,K),(u,U)=law(t)
        fl=fh=pl=ph=pph=0
        for r,w in zip(rates,wt):
            a,b=exp_floor(-t*r)
            fl+=w*a;fh+=w*b
            pl+=w*a*r;ph+=w*b*r
            pph+=w*b*r**3
        fl//=S;fh=ceil(fh,S)
        pl//=S*S;ph=ceil(ph,S*S)
        # Density difference p-p15 and a bound on both second derivatives.
        curvature=max(ceil(3*U*S*S,4*t*t),ceil(pph,S**4))
        return (k,K,fl,fh,u-K-ph,U-k-pl,curvature)
    def cdf(t):
        # survival residual K - K_f
        if t==0:return S-mass,S-mass
        if t is None:return 0,0
        k,K,fl,fh,*_=sample(t)
        return k-fh,K-fl
    pieces=[]
    def put(sign,a,b):
        if pieces and pieces[-1][0]==sign:
            need(a==pieces[-1][2],'cover')
            pieces[-1]=(sign,pieces[-1][1],b)
        else:pieces.append((sign,a,b))
    def check(a,b,depth):
        left=sample(a);right=sample(b)
        err=ceil(left[6]*(b-a)**2,8*S*S)
        if min(left[4],right[4])>=err:put(1,a,b)
        elif max(left[5],right[5])<=-err:put(-1,a,b)
        elif depth>=30:
            put(0,a,b)
        else:
            mid=(a+b)//2
            need(a<mid<b,'precision')
            check(a,mid,depth+1);check(mid,b,depth+1)
    put(1,0,first)
    for i in range(40):
        check(first<<i,first<<(i+1),0)
    put(1,last,None)
    lower=upper=0
    uncertain=[]
    chosen=[]
    # bounded input 0 or 1. Constant 1/2 prehistory. Maximize (K-law minus finite).
    for sign,a,b in pieces:
        l,h=cdf(a)
        j,k=cdf(b)
        lo,hi=l-k,h-j
        lower+=max(0,lo,-hi)
        if sign:
            upper+=max(abs(lo),abs(hi))
        else:
            A=sample(a);B=sample(b)
            # Integral absolute difference <= width * sup(abs(diff)).
            err=ceil(A[6]*(b-a)**2,8*S*S)
            sup=max(abs(x) for x in (A[4],A[5],B[4],B[5]))+err
            upper+=ceil((b-a)*sup,S)
            uncertain.append([a/S,b/S])
        if b is not None:chosen.append((a,b,1 if lo+hi>=0 else 0))
    # Both bias from rounded mass and shape mismatch are counted.
    lower=(lower+abs(S-mass))//2;upper=ceil(upper+abs(S-mass),2)
    need(0<=upper-lower<=S//10**13,'precision of variation bound')
    need(upper*10**9<10754800*S,'certificate')
    # Prehistory in actual finite trace is fixed to 1/2.
    # Truncate the attainable trajectory at lag 2^20, split any very long event.
    cut=last
    radii=[(0 if a==0 else a,min(b,cut),v) for a,b,v in chosen if a<cut]
    need(radii[-1][1]==cut or pieces[-1][1]<cut,'coverage')
    if radii[-1][1]<cut:radii.append((radii[-1][1],cut,1))
    coarse=[]
    for a,b,v in radii:
        if coarse and coarse[-1][2]==v:coarse[-1]=(coarse[-1][0],b,v)
        else:coarse.append((a,b,v))
    # Diagnostics supplied to independent HIA simulation below
    return dict(endpoints=sample.cache_info().currsize,indeterminate_intervals=uncertain,
                mass_defect=fmt(mass-S),absolute_error_supremum_lower=fmt(lower),
                absolute_error_supremum_upper=fmt(upper)),coarse
def drive(m,n):
    info,coarse=certify(m)
    state=np.full(15,.5)
    zero=np.zeros(15)
    before=n.calls

    ref_lo=ref_hi=S
    steps=[]
    for a,b,v in reversed(coarse):
        # Real convolution over the exact dyadic schedule
        ka,KA=(S,S) if not a else law(a)[0]
        kb,KB=law(b)[0]
        sign=2*v-1
        ref_lo+=min(sign*(ka-KB),sign*(KA-kb))
        ref_hi+=max(sign*(ka-KB),sign*(KA-kb))
        d=(b-a)/S
        ds=[d] if d<=1e6 else [d/2,d/2]
        need(sum(exact(x) for x in ds)==b-a,'exact binary64 schedule')
        for dt in ds:
            value=np.full(15,v,dtype=float)
            coeff=dict(db=np.exp(-dt*m.rates),g=-np.expm1(-dt*m.rates),rb=zero,da=zero,ra=zero)
            state,_=n.step(state,value,coeff)
            steps.append(dict(value=v,elapsed=dt))
    f=float(state@m.memory_weights)
    info.update(history_lag=2**20,schedule=steps,actual_hia=f,reference=[ref_lo/(2*S),ref_hi/(2*S)],
                hia_calls=n.calls-before,diagnostic_abs_error=abs(f-(ref_lo+ref_hi)/(4*S)))
    need(.0104<info['diagnostic_abs_error']<.01076,'diagnostic trajectory')
    return info
