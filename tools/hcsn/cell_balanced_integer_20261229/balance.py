"""Integer controller for a fixed homogeneous four-process finite NDU profile."""
import math
from math import expm1, fsum, log, cosh, tanh, sqrt

UNIFORM = (.25,)*4


def require(test,why):
    if not test:
        raise ValueError(why)


def guard(context,k,law=UNIFORM):
    b,p,c = context
    require(type(k)==int and 1<=k<=32,'units')
    require(.25<=b<=2 and .2<=p<=.8 and 0<=c<=1 and 51*b/160<log(2),'fixed domain')
    require(tuple(law)==UNIFORM,'uniform targets')
    require(.3*sqrt((4/min(p,1-p)-1)/2)<1,'moment monotonicity')


def h_inv(y):
    x = y/1.2
    for _ in range(9):
        e = 1.2*x+.075*log(cosh(x))-y
        if abs(e)<2e-15:
            return x
        x -= e/(1.2+.075*tanh(x))
    raise ArithmeticError('root')


def actions(counts,extra):
    return (tuple(counts),)+tuple(tuple(n if i==j else 0 for i in range(4)) for j,n in enumerate(extra))


def utility(context,k,q,law=UNIFORM):
    """Fixed complete innovation expressed as a variance. Supports negative-control laws."""
    b,p,c = context
    a = 51*b/160
    unit = b*c/k
    output = lambda j: expm1(-a*j/k)/expm1(-a)
    def terminal(x,j):
        return -fsum((output(n)-(i==j))**2 for i,n in enumerate(x))
    x = q[0]
    stop = [terminal(x,j) for j in range(4)]
    late = [h_inv(terminal([r+s for r,s in zip(x,y)],j)-unit*sum(y)) for j,y in enumerate(q[1:])]
    probs = [t*z for t in (p,1-p) for z in law]
    successors = stop+late
    m = fsum(w*u for w,u in zip(probs,successors))
    variance = fsum(w*(u-m)**2 for w,u in zip(probs,successors))
    return h_inv(m-unit*sum(x)-.3*variance/(1+sqrt(1+2*variance)))


def solve(context,k,law=UNIFORM):
    guard(context,k,law)
    b,p,c = context
    a = 51*b/160
    g = [expm1(-a*j/k)/expm1(-a) for j in range(k+1)]
    peak = max(range(k+1),key=lambda j:-(1-g[j])**2-b*c*j/k)
    rows = []
    scores = []
    for m in range(k+1):
        base,r = divmod(m,4)
        x = tuple(base+int(i<r) for i in range(4))
        extra = tuple(max(0,min(k-m,peak-z)) for z in x)
        q = actions(x,extra)
        rows.append(q)
        scores.append(utility(context,k,q))
    j = max(range(k+1),key=scores.__getitem__)
    return dict(rows=rows,values=scores,index=j,selected=rows[j],value=scores[j])


def controls():
    invalid = [((.25,.199,0),1,UNIFORM),((1,.801,0),1,UNIFORM),((2.5,.5,.25),3,UNIFORM),
               ((1,.4,-.01),3,UNIFORM),((1,.4,0),0,UNIFORM),((1,.4,0),33,UNIFORM),
               ((1,.4,0),True,UNIFORM),((1,.4,0),2,(.7,.1,.1,.1))]
    n = 0
    for c,k,law in invalid:
        try:
            solve(c,k,law)
        except ValueError:
            n += 1
    # Keep minimum event probability .05 and break only uniformity.
    skew = (.7,.1,.1,.1)
    c = (1.,.5,0.)
    balanced = max(utility(c,4,q,skew) for q in solve(c,4)['rows'])
    unbalanced = max(utility(c,4,actions((m,0,0,0),(4-m,)*4),skew) for m in range(5))
    # Violating alpha < log(2) can reverse the sign of off-target curvature.
    f = lambda i: -(expm1(-.95*i/32)/expm1(-.95))**2
    return dict(guard_cases=len(invalid),guard_rejected=n,skew_best_balanced=balanced,
                skew_best_concentrated=unbalanced,skew_gain=unbalanced-balanced,
                outside_alpha=.95,off_target_second_difference=f(32)-2*f(31)+f(30))
