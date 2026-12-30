"""Offline arithmetic. No real authorization, input, dispatch or model execution."""
from fractions import Fraction as Q
from math import isqrt

FEE=Q(1,100)
HARM=Q(1,20)
DECAY=Q(8,9)
N=8
ZERO=(Q(0),)*(N+1)
SETUP=(FEE,)+ZERO[1:]
TERMINAL=ZERO[:-1]+(FEE,)
SCALE=10**28

def check(test,msg):
    if not test: raise ValueError(msg)

def sqrt_iv(x):
    x=Q(x)
    check(x>=0,'negative root')
    k=isqrt(x.numerator*SCALE*SCALE//x.denominator)
    if k*k*x.denominator==x.numerator*SCALE*SCALE:
        return Q(k,SCALE),Q(k,SCALE)
    return Q(k,SCALE),Q(k+1,SCALE)

def cost(q):
    """Exact root-value deterministic cost for nine linear inverse layers."""
    check(isinstance(q,(list,tuple)) and len(q)==N+1,'missing layer')
    check(all(type(x) in (int,Q) and x>=0 for x in q),'exact nonnegative cost required')
    return sum(x*DECAY**(j+1) for j,x in enumerate(q))

def terminal(p,beta=1):
    p=Q(p)
    check(0<=p<=1,'success rate')
    lo,hi=sqrt_iv(1+p*(1-p))
    return p-1-beta*(hi-1),p-1-beta*(lo-1)

def greater(a,b,n,t):
    """a/n-sqrt(1+a(n-a)/n²) minus corresponding b term > t."""
    v=t.denominator
    z=(a-b)*v-n*t.numerator
    A=(n*n+a*(n-a))*v*v
    B=(n*n+b*(n-b))*v*v
    if z<0:
        h=B-A-z*z
        return h>0 and h*h>4*z*z*A
    h=z*z+B-A
    return h>0 or h*h<4*z*z*B

def gap(a,b,n,feeA,feeB):
    """Guaranteed interval for root-value difference for given correct counts."""
    A=terminal(Q(a,n))
    B=terminal(Q(b,n))
    t=cost(feeA)-cost(feeB)
    return ((A[0]-B[1])*DECAY**9-t,(A[1]-B[0])*DECAY**9-t)

def paired(w,l,n):
    w,l=Q(w,n),Q(l,n)
    m=w-2*l
    var=w+4*l-m*m
    lo,hi=sqrt_iv(1+var/9)
    b,a=Q(1,12),Q(61,60)
    tangent=m-(var+(m-b)**2)/(6*a)-3*(a-1)**2/(2*a)
    return dict(loss=l,raw=m,risk=(m-3*(hi-1),m-3*(lo-1)),linear=tangent)

def certificate(w,l,both,neither,d,e,feeA=SETUP,feeB=ZERO):
    """Known A-only, B-only, both correct, neither; unknown disagreements, agreements.
    Every unit is equally weighted with one true label and two frozen top-1 predictions.
    Synthetic cost and risk tests only. No extrapolation beyond exactly these units.
    """
    counts=(w,l,both,neither,d,e)
    check(all(type(x)==int and x>=0 for x in counts),'invalid row counts')
    n=sum(counts)
    check(n>0,'empty roster')
    a,b=w+both,l+both
    i=e if a < b+d else 0
    j=e if a+d > b else 0
    worst=gap(a+i,b+d+i,n,feeA,feeB)
    best=gap(a+d+j,b+j,n,feeA,feeB)
    test=paired(w,l+d,n)
    plan=greater(a+i,b+d+i,n,(cost(feeA)-cost(feeB))/DECAY**9)
    harm=test['loss']<HARM
    m=test['raw']
    var=Q(w+4*(l+d),n)-m*m
    paid=m>FEE and (3+m-FEE)**2>9+var
    tangent=test['linear']>FEE
    return dict(n=n,root_plan_worst_gap=worst,root_plan_best_gap=best,
                paired_worst=test,plan_pass=plan,harm_pass=harm,risk_pass=paid,
                linear_pass=tangent,joint_pass=plan and harm and paid,
                joint_linear_pass=plan and harm and tangent)

def roster(records,feeA,feeB):
    """Each record (unique row id, frozen A prediction, frozen B prediction,
    verified label or None). Integer labels only. For finite audits, never a live policy.
    """
    seen=set()
    counts=[0]*6
    for uid,a,b,y in records:
        check(type(uid)==str and uid and uid not in seen,'invalid row id')
        seen.add(uid)
        check(type(a)==int and type(b)==int and (y is None or type(y)==int),'invalid prediction')
        k=4+int(a==b) if y is None else (2 if a==b==y else 0 if y==a else 1 if y==b else 3)
        counts[k]+=1
    return certificate(*counts,feeA=feeA,feeB=feeB)

def request_gate(same_semantics,feeA_upper,feeB_lower,owner_ok=False,complete=False):
    """Exact ordered fallback. Only a certified equivalent-output cost reduction qualifies.
    Never execute a service. Inputs must be established externally. Root heaviest
    A cost vs lightest B cost must include inspection, trial and recovery work.
    """
    if owner_ok is not True or complete is not True: return 'DENY_UNVERIFIED'
    if same_semantics is not True: return 'DENY_UNIDENTIFIED_LABEL'
    try:
        savings=cost(feeB_lower)-cost(feeA_upper)
    except (ValueError,TypeError):
        return 'DENY_UNPRICED'
    if savings<=0: return 'DENY_NO_STRICT_SAVINGS'
    return 'ONLY_EQUIVALENT_OUTPUT_COST_ELIGIBLE'
