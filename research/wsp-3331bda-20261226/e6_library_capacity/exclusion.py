"""Rational exclusion of one 196-word readout covering the entire target family."""
from source import *
from math import factorial
from functools import lru_cache

FP=1<<80
C=1<<48

def upper(x):
    return -((-x.numerator)//x.denominator)

def lower(x):
    return x.numerator//x.denominator

@lru_cache(maxsize=None)
def limits(v):
    """tanh(v/2) with nonnegative rational v, by enclosing exp(v)."""
    assert v>=0
    u=min(v,F(16))
    n,d=u.numerator,16*u.denominator
    a=b=L=H=FP
    for i in range(1,19):
        a=a*n//(d*i)
        b=-((-b*n)//(d*i))
        L+=a
        H+=b
    H+=upper(F(2*FP,factorial(19)))
    for i in range(4):
        L=L*L//FP
        H=-((-H*H)//FP)
    return F(L-FP,L+FP),F(H-FP,H+FP) if v<=16 else F(1)

def dyadic(arr):
    cells=[float(v).as_integer_ratio() for v in np.ravel(arr)]
    k=max(d for a,d in cells)
    return np.array([n*(k//d) for n,d in cells],dtype=object).reshape(arr.shape),k

def emit(q):
    for i,t in enumerate(q):
        for state in t.states:
            y,valid,H,values,z=state
            for j in valid:
                if y==j or (y>=4 and j>=4):
                    continue
                yield i,state,j

def coefficient(y,j,logit):
    coeff=np.zeros(4,dtype=object)
    constant=0
    if 1<=y<=3:
        coeff[y-1]+=C
    if 1<=j<=3:
        coeff[j-1]-=C
    if y>=4:
        sign=2*y-9
        u=max(F(0),sign*logit)
        low,hi=limits(u)
        slope=(1-low*low)/2
        intercept=hi-(1-hi*hi)*u/2
        # Convex relaxation of the necessary signed-tanh comparison.
        # On sign*z' >= 0 the tangent upper bound increases after rounding up.
        coeff[3]=sign*upper(C*slope)
        constant=upper(C*intercept)
    elif j>=4:
        sign=2*j-9
        bound=abs(logit)+F(35,8)
        slope=limits(bound)[0]/bound
        coeff[3]=-sign*lower(C*slope)
    return coeff,constant

def verify(tasks,weights):
    row_info=list(emit(tasks))
    nums,W=dyadic(BASE_WORDS)
    rows=[]
    ids=set()
    scale=1
    total=0
    for k,m in weights:
        assert type(k) is int and type(m) is int and m>0 and 0<=k<len(row_info)
        i,state,j=row_info[k]
        y,valid,H,q,z=state
        assert {4,5}<=set(valid)
        assert len(H)==49 and np.max(np.abs(H))<=1
        h,d=dyadic(H)
        v=F(nums[-1]@h,d*W)
        coeff,constant=coefficient(y,j,v)
        rows.append((m,constant,coeff,h,d))
        scale=max(d,scale)
        total+=m
        ids.add(i)
    terms=np.zeros(BASE_WORDS.shape,dtype=object)
    intercept=0
    for m,c,r,h,d in rows:
        terms+=m*(scale//d)*np.outer(r,h)
        intercept+=m*c*scale
    # For every feasible candidate nominal(terms) + intercept + terms @ x >= 0.
    offset=int(np.sum(terms*nums))+intercept*W
    sq=int(np.sum(terms*terms))
    assert offset<0 and 64*offset*offset>25*W*W*sq
    # A conservative decimal separation normalized by the sum of multipliers.
    def strictly_above(z):
        e=-offset*z.denominator-z.numerator*W*scale*C*total
        return e>0 and 64*e*e>25*W*W*sq*z.denominator*z.denominator
    lo,hi=0,1<<40
    while lo+1<hi:
        k=(lo+hi)//2
        if strictly_above(F(k,1<<40)):
            lo=k
        else:
            hi=k
    assert lo>0
    return dict(rows=len(weights),tasks=len(ids),gap=str(F(lo,1<<40)),
                identities=tag(sorted(tasks[i].key for i in ids)))

def build(tasks):
    A,b,t=collect(tasks,'outer')
    assert len(A)==sum(1 for _ in emit(tasks))
    x,m=solve(A,b+2*GAP,500)
    weights=[[int(i),int(round(2**38*float(v)/float(m.sum())))] for i,v in enumerate(m) if v>0]
    weights=[p for p in weights if p[1]>0]
    result=verify(tasks,weights)
    return dict(proof=result,weights=weights)

if __name__=='__main__':
    tasks,unchanged=data()
    if sys.argv[1]=='verify':
        obj=read('exclusion.json')
        assert verify(tasks,obj['weights'])==obj['proof']
    else:
        obj=build(tasks)
    print(obj['proof'],float(F(obj['proof']['gap'])),flush=True)
    print(record('exclusion.json',obj,sys.argv[1]))
