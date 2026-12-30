"""Finite-budget minimax tests and V2 guarantees. Only integer/rational calculations."""
from functools import lru_cache
from math import comb
from fractions import Fraction as F
from pathlib import Path
import json,sys,hashlib,importlib.util
from itertools import product
if not __debug__:raise RuntimeError('enable assertions')
P=Path(__file__).resolve().parent
BETS=tuple(F(1,2**i) for i in range(1,8))
ALPHA=F(1,40)
NS=(40,256,1024,4096)
EFFECTS=(F(1,50),F(1,20),F(1,10),F(1,5),F(9,1280),F(43,1280),F(92,1280))
def rational(x):
    if type(x) not in (int,F):raise TypeError('expected an integer or a Fraction')
    return F(x)
def display(x,scale=10**8):
    """Outward rational enclosure [a/scale,b/scale]."""
    return [int(x*scale//1),int(-((-x*scale)//1))]

@lru_cache(None,typed=True)
def boundary(n,alpha):
    alpha=rational(alpha)
    if type(n) is not int or n<1 or not 0<alpha<1:raise ValueError('positive integer horizon, alpha in (0,1)')
    tail=0
    unit=1<<n
    c=1
    for k in range(n,-1,-1):
        if (tail+c)*alpha.denominator>=unit*alpha.numerator:
            prob=(alpha*unit-tail)/c
            assert 0<=prob<=1 and (tail+prob*c)/unit==alpha
            return k,prob
        tail+=c
        c=c*k//(n+1-k)
    raise AssertionError

def terms(n,p):
    """Numerators over p.denominator**n; p lies strictly between zero and one."""
    a,b=p.numerator,p.denominator-p.numerator
    assert a>0 and b>0
    t=b**n
    for k in range(n+1):
        yield t
        t,r=divmod(t*(n-k)*a,(k+1)*b)
        assert r==0

def envelope(n,effect,alpha=ALPHA):
    """Randomized endpoint test power under the least favorable alternative."""
    effect=rational(effect)
    assert 0<=effect<=1
    k,q=boundary(n,alpha)
    p=(1+effect)/2
    if p==1:return F(1) if k<n else q
    if p==0:return F(0) if k>0 else q
    den=p.denominator**n
    it=terms(n,p)
    low=sum(next(it) for _ in range(k))
    return 1-(low+(1-q)*next(it))/den

def search(n,power=F(4,5),alpha=ALPHA):
    """First normalized advantage on a 1/10000 grid supporting the specified minimax power."""
    power=rational(power)
    if not 0<=power<=1:raise ValueError('invalid power')
    if envelope(n,0,alpha)>=power:return 0
    lo,hi=0,10000
    if envelope(n,F(1),alpha)<power:return None
    while lo+1<hi:
        mid=(lo+hi)//2
        if envelope(n,F(mid,10000),alpha)>=power:hi=mid
        else:lo=mid
    assert envelope(n,F(lo,10000),alpha)<power<=envelope(n,F(hi,10000),alpha)
    return hi

@lru_cache(None,typed=True)
def fixed(n,k):
    # Sum seven account capitals before division by all eight. Common denominator 128**n.
    return F(sum((128+(128>>j))**k*(128-(128>>j))**(n-k) for j in range(1,8)),128**n)
def fixed_required(n,alpha=ALPHA):
    a,b=0,n
    target=8/rational(alpha)
    if fixed(n,n)<target:return None
    while a+1<b:
        m=(a+b)//2
        if fixed(n,m)>=target:b=m
        else:a=m
    left,right=fixed(n,a),fixed(n,b)
    assert left<target<=right
    return a+(target-left)/(right-left)

def lower(n,effect,t):
    """Convex comparison to an independent binomial. Optimize an integer hinge."""
    if t is None:return F(0),None
    effect=rational(effect)
    t=rational(t)
    assert 0<=effect<=1 and 0<=t<=n
    if effect==1:return F(1),None
    p=(1+effect)/2
    den=p.denominator**n
    cdf=0
    loss=0
    best,w=F(1),None
    for k,mass in enumerate(terms(n,p)):
        loss+=cdf
        if k>t:
            # The quotient falls until the truncated conditional mean reaches t.
            numer=loss*t.denominator
            denom=den*(k*t.denominator-t.numerator)
            if numer*best.denominator<denom*best.numerator:
                best,w=F(numer,denom),k
            elif w is not None:break
        cdf+=mass
    return 1-best,w

def poly(scores):
    coef=[F(1)]
    for x in scores:
        x=rational(x)
        assert -1<=x<=1
        p=(1+x)/2
        coef=[(1-p)*a+p*b for a,b in zip(coef+[0],[0]+coef)]
    assert sum(coef)==1
    return coef
def reject(scores,alpha):
    k,q=boundary(len(scores),alpha)
    c=poly(scores)
    return sum(c[k+1:],F(0))+q*c[k]
def exact_tests():
    # Tiny, independent enumeration over adaptive policy trees with shared-score distributions.
    assert poly([0,1])==[0,F(1,2),F(1,2)]
    assert all(type(c) is F for c in poly([0,1]))
    assert envelope(20,0)==ALPHA and lower(20,1,F(19))[0]==1
    values=[F(-1),F(0),F(1)]
    checked=0
    for effect in [F(0),F(1,5),F(1,2)]:
        for n in range(1,6):
            for alpha in [ALPHA,F(1,4)]:
                board={s:reject(s,alpha) for s in product(values,repeat=n)}
                while () not in board:
                    reduced={}
                    for s in set(t[:-1] for t in board):
                        # Extreme distributions with mean exactly m.
                        u,v,w=[board[s+(x,)] for x in values]
                        a=(1-effect)*u/2+(1+effect)*w/2
                        b=(1-effect)*v+effect*w
                        assert a==b and u<=v<=w
                        reduced[s]=a
                        checked+=1
                    board=reduced
                assert board[()]==envelope(n,effect,alpha)
    for n in range(1,8):
        probs=list(terms(n,F(3,5)))
        assert sum(probs)==5**n
        for s in product(values,repeat=n):
            k=sum((1+x)/2 for x in s)
            j=int(k)
            v=fixed(n,j)
            if k!=j:v+=(k-j)*(fixed(n,j+1)-v)
            g=F(0)
            for beta in BETS:
                h=F(1)
                for x in s:h*=1+beta*x
                g+=h
            assert v<=g
            checked+=1
    return checked

def contract(path):
    src=Path(path)/'scripts/dev_clustered_usefulness.py'
    h=hashlib.sha256(src.read_bytes()).hexdigest()
    assert h=='264d9268b13783e9ee3ad4e3d66ed309f84121b4a954988ed2692e001d4db40c'
    spec=importlib.util.spec_from_file_location('power_v2',src)
    v=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=v
    spec.loader.exec_module(v)
    assert v.FIXED_BETS==BETS and v.MIXTURE_ACCOUNTS==8 and v.MAX_CLUSTERS==4096
    seq=([F(1),F(-1),F(0),F(1,2),F(1)]*8)
    c,t=(F(1),)*8,F(0)
    for i,x in enumerate(seq):
        c,t,total=v.advance_mixture_capital(c,i,t,x)
        k=(t+i+1)/2
        j=int(k)
        f=fixed(i+1,j)
        if k!=j:f+=(k-j)*(fixed(i+1,j+1)-f)
        assert total>=sum(c[:7])/8>=f/8
    return h

def main(path):
    data=dict(alpha=str(ALPHA),scale=10**8,contract=contract(path),cases=exact_tests(),budgets={})
    for n in NS:
        print('budget',n,file=sys.stderr,flush=True)
        k,q=boundary(n,ALPHA)
        t=fixed_required(n)
        rec=dict(k=k,tie=display(q),min_advantage_in_10000=search(n),
              fixed_min_score_mean=display(2*t/n-1) if t else None,alternatives={})
        for f in EFFECTS:
            upper=envelope(n,f)
            guaranteed,h=lower(n,f,t)
            assert 0<=guaranteed<=upper<=1
            rec['alternatives'][str(f)]=dict(optimal=display(upper),fixed_lower=display(guaranteed),hinge=h)
        data['budgets'][n]=rec
    return data
if __name__=='__main__':
    print(json.dumps(main(sys.argv[1]),indent=2,sort_keys=True))
