"""Validate the polynomial signs and produce exact-rational finite time probability bounds."""
from pathlib import Path
from fractions import Fraction as F
from math import factorial,ceil
import json
from verify_poly import original,barrier,noises,poly

HERE=Path(__file__).resolve().parent
R=F('.014')
digits=10**85

def floor85(a):
    return F((a*digits).__floor__(),digits)

def ceil85(a):
    return -floor85(-a)

def cdf(a,high):
    """Bound 1-exp(-a) by alternating Taylor truncation with signed remainder."""
    x=ceil85(a) if high else floor85(a)
    assert 0<=x<15
    n=101 if high else 100
    v=F(1)
    s=F(0)
    for k in range(1,n+1):
        v=v*x/k
        s+=v if k%2 else -v
    return ceil85(s) if high else floor85(s)

def exp_bound(case,T):
    lam=F(case['rate'])
    c=F(case['c'])
    x=T*lam
    if case['mode']=='lower':
        inv=sum(x**i/factorial(i) for i in range(160))
        return max(0,1-1/(c*inv))
    return 1-(1-cdf(x,True))/c


def cir(sigma,T):
    # Truncate the positive increasing series from below.
    d=noises(sigma)
    level=F('.6')
    a=level/(d*F('1.94'))
    total=a
    for n in range(1,120):
        a*=F('.0054')*n*level/((n+1)*d*(F('1.94')+F('5.35')*n/2))
        total+=a
    return min(F(1),F(T)/total)

def stopped_series(k,low,sigma,radius=R):
    # a_n R^(2n) and upper envelope of the survivor moments.
    z=radius**2/sigma**2
    nmax=max(70,ceil(3*k*z)+20)
    a=z
    M=F(0)
    H=F(0)
    for n in range(1,nmax+1):
        M+=a
        H+=min(a,(k/low)**(n-1)/(2*low*n))
        a*=2*n*k*z/((n+1)*(2*n+1))
    # a is the first neglected term. All later ratios are below 1/2.
    assert k*z/(nmax+2)<F(1,2)
    return floor85(M),ceil85(M+2*a),ceil85(H+2*a)

def reinforced(sigma,T,k0,k1):
    minM,_,S0=stopped_series(k0,k0,sigma)
    _,maxM,S1=stopped_series(k1,k0,sigma)
    lo=(cdf(T/maxM,False)-S1/minM)/(1-S1/minM)
    assert S1<minM and S0<minM
    hi=cdf(T/(minM-S0),True)
    return lo,hi,minM,maxM,S0,S1


def text(x,upper=False):
    # Decimal strings with 10 significant digits, rounded outwards.
    assert x>=0
    if x==0:return '0'
    power=0
    while x>=10:x/=10;power+=1
    while x<1:x*=10;power-=1
    u=(x*10**9).__ceil__() if upper else (x*10**9).__floor__()
    return f'{u//10**9}.{u%10**9:09d}e{power}'

def report():
    d=json.loads((HERE/'drift.json').read_text())
    p=json.loads((HERE/'polynomials.json').read_text())
    k0,k1=(F(n,10**15) for n in d['rate'])
    assert k0>2 and k1<F('2.004')
    assert F(max(d['scale'])+sum(max(map(abs,u[0])) for u in d['series']),10**15)<F('.25')
    for i,j,k in p['normal']:
        assert i+j>=2
    check=original(p)
    blocks=[]
    T=F(600)
    for case in p['barriers']:
        b=barrier(case)
        bound=exp_bound(case,T)
        assert 0<bound<1
        row=dict(sigma=case['sigma'],mode=case['mode'],degree=max(i+j for i,j,k in case['terms']),
                 bernstein_boxes=b,rate=case['rate'],c=case['c'],
                 probability=text(bound,case['mode']=='upper'))
        if case['mode']=='lower':
            row['survival_upper']=text(1-bound,True)
            # Noncentral initial condition from the native four-class write.
            x0=F('.09')/(7*R)
            vals=poly(case['terms'])
            Y0=sum(abs(z)*x0**i for (i,j),z in vals.items() if not j)
            row['low_write_survival_upper']=text(min(F(1),Y0*(1-bound)),True)
        blocks.append(row)
    rates=[]
    for s in ['.002','.004','.0055','.006','.0065','.007','.008']:
        lo,hi,lowM,highM,S0,S1=reinforced(F(s),T,k0,k1)
        assert 0<lo<hi<1
        _,initial,_=stopped_series(k0,k0,F(s),F('.09')/7)
        low_write_upper=min(F(1),(T+initial)/lowM)
        rates.append(dict(sigma=s,low_write_exit_upper=text(low_write_upper,True),lower=text(lo),upper=text(hi,True),min_mean=text(lowM),
                          max_mean=text(highM,True),survivor_budget=text(S1,True)))
    hold=[]
    for s in ['.002','.004']:
        t=F(618)
        low,high,minM,_,_,_=reinforced(F(s),t,k0,k1)
        initial=stopped_series(k0,k0,F(s),F('.09')/7)[1]
        upper=(t+initial)/minM
        hold.append(dict(sigma=s,reinforced_center_lower=text(low),reinforced_center_upper=text(high,True),
                         reinforced_low_write_upper=text(upper,True),
                         any_of_three_low_upper=text(min(1,3*upper),True)))
    rough={s:text(cir(s,T),True) for s in ['.0001','.00015','.0002','.0003','.0004','.0008','.002','.004']}
    return dict(time=int(T),radius=float(R),normal_boxes=check,original_series_upper=rough,
                original_polynomial=blocks,reinforced=rates,read_at_618=hold)

if __name__=='__main__':
    print(json.dumps(report(),indent=2,allow_nan=False))
