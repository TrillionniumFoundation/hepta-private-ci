"""Certified branch-and-bound over the full simplex, rational verification only."""
from fractions import Fraction as F
from heapq import heappop,heappush
from itertools import count
import numpy as np
from scipy.optimize import linprog
from exact import check,unit,simple,box,ceil,Z,ONE

TOL=F(1,10**8)
LIMIT=64

def rational(y):
    # LP output suggests a feasible plan and adversary. Either is checked
    # independently of the LP's floating-point notion of feasibility.
    check(np.all(np.isfinite(y)),'nonfinite proposal')
    grid=1<<40
    nums=[max(0,int(round(float(x)*grid))) for x in y]
    s=sum(nums)
    check(s>0,'empty proposal')
    v=tuple(F(x,s) for x in nums)
    simple(v)
    return v

def combine(weights,vertices):
    simple(weights)
    return tuple(sum(w*x for w,x in zip(weights,axis,strict=True)) for axis in zip(*vertices,strict=True))

def game(a):
    """Rows are possible laws. Columns are vertices. Returns usable bounds."""
    m,n=len(a),len(a[0])
    r=np.array(a,dtype=float)
    check(r.shape==(m,n) and np.isfinite(r).all(),'shape')
    scale=1000.
    solution=linprog([0.]*n+[-1.],A_ub=np.column_stack((-scale*r,np.ones(m))),
               b_ub=np.zeros(m),A_eq=[np.r_[np.ones(n),0.]],b_eq=[1.],
               bounds=[(0,None)]*n+[(None,None)],method='highs-ds',
               options={'primal_feasibility_tolerance':1.e-9,'dual_feasibility_tolerance':1.e-9})
    check(solution.success,'LP suggestion')
    u=rational(solution.x[:-1])
    v=rational(-solution.ineqlin.marginals)
    ub=max(sum(w*a[i][j] for i,w in enumerate(v) if w) for j in range(n))
    lb=min(sum(w*x for w,x in zip(u,row,strict=True)) for row in a)
    check(lb<=ub,'game bounds')
    return u,v,ub,lb

def root(table):
    return tuple(unit(i,table.n) for i in range(table.n))

def naive(table,base):
    vertices=root(table)
    a=[[table.curve(v)(p)-base(p) for v in vertices] for p in (Z,ONE)]
    w,y,ub,lb=game(a)
    return w,box(lb,ub)

def robust(table,base,limit=LIMIT,tol=TOL):
    """Maximize min_p(J_beta(p)-J_base(p)), optionally J_base=0."""
    pending=[]
    ids=count()
    best=None
    bestbeta=None

    def inspect(beta):
        nonlocal best,bestbeta
        y,p=table.curve(beta).worst(base)
        if best is None or y>best:
            best,bestbeta=y,beta
        return y

    def add(vertices):
        curves=[table.curve(v) for v in vertices]
        points=sorted({p for c in curves for p in c.knots})
        a=[[curve(p)-base(p) for curve in curves] for p in points]
        w,y,ub,lb=game(a)
        proposal=combine(w,vertices)
        lower=inspect(proposal)
        check(lower<=ub,'uncertified point')
        for v in vertices:
            check(inspect(v)<=ub,'uncertified vertex')
        if ub>best:
            heappush(pending,(-ub,next(ids),vertices,w))

    def gap():
        return max(Z,-pending[0][0]-best) if pending else Z

    add(root(table))
    initial=best+gap()
    steps=0
    while steps<limit and gap()>tol:
        upper,k,vertices,w=heappop(pending)
        i,j=sorted(range(len(w)),key=lambda k:-w[k])[:2]
        # Split a simplex along an edge. Both children together cover it.
        if not w[j]:
            heappush(pending,(upper,k,vertices,w))
            break
        g=1<<16
        a=min(g-1,max(1,round(g*w[i]/(w[i]+w[j]))))
        u=F(a,g)
        middle=combine((u,1-u),(vertices[i],vertices[j]))
        for k in (i,j):
            new=list(vertices)
            new[k]=middle
            add(tuple(new))
        steps+=1
    bound=min(initial,best+gap())
    check(best<=bound,'parent cap')
    # In the gain case an unrounded difference can shift either way.
    # For the absolute objective the lower estimate is already conservative.
    err=table.error
    from exact import ZERO
    lower=best-(Z if base is ZERO else err)
    upper=bound+err
    return bestbeta,dict(nodes=1+2*steps,limit=limit,bracket=box(lower,upper),
                         attained=box(lower,best+err),gap_pico=ceil(upper-lower),
                         root_ub_pico=ceil(initial+err),tol_met=upper-lower<=tol)
