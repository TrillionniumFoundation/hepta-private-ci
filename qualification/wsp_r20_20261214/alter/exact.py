"""Exact dyadic residual lower bound with the cached hidden features frozen."""
from constrained import solve_ball
from alter import Path, Protocol, np, norm, sys, json
from fractions import Fraction as F

T=1<<128
def integer(x):
    n,d=float(x).as_integer_ratio()
    assert T%d==0
    return n*(T//d)

def dot(u,v):
    return sum(a*b for a,b in zip(u,v,strict=True))

def issue(p):
    # Independent recomputation obtains a test direction, multiplier and feasible F32 row.
    # The exact check never relies on the accuracy or optimality of this solve.
    a=p.a
    D=p.layers[0].D[0]
    X=a.Hcur-a.Hcur.mean(1,keepdims=True)
    GG=[]
    for b in (False,True):
        Y=X[p.test&(p.flag==b)].reshape(-1,768)
        GG.append((Y.T@Y)/(2*norm(Y@D)**2))
    x,lam=solve_ball(GG[0]+GG[1],GG[1]@D,a.r3)
    value=(x*(1.-1.e-9/a.r3)+a.p)/a.B3
    _,raw=p.preview({3:value[None]})
    assert raw['budget']
    B3=F(float(a.B3))
    prior=list(map(lambda v:F(float(v)),a.p))
    target=list(map(lambda v:F(float(v)),a.l))
    Dint=[int(T*(v-w)) for v,w in zip(target,prior)]
    assert all(F(n,T)==v-w for n,v,w in zip(Dint,target,prior))
    direct=[B3*F(float(v))-w for v,w in zip(value.astype('<f4'),prior)]
    Kint=[int(T*v) for v in direct]
    assert all(F(n,T)==v for n,v in zip(Kint,direct))
    return Dint,[round(F(float(v))*T) for v in x],Kint,F(float(lam)),raw['hash']

def folded(H,d,u,k):
    """Apply 7I - 11^T within each state. Its square equals seven times itself."""
    denom=loss=upper=0
    grad=[0]*len(d)
    for h in H:
        rows=[list(map(integer,line)) for line in h]
        def proj(v):
            z=[dot(row,v) for row in rows]
            total=sum(z)
            return [7*q-total for q in z]
        b,r,w=proj(d),proj(u),proj(k)
        denom+=dot(b,b)
        loss+=dot(r,r)
        upper+=dot(w,w)
        for col,values in enumerate(zip(*rows,strict=True)):
            grad[col]+=7*dot(r,values)
    assert loss==dot(grad,u) and denom>0
    return denom,loss,upper,grad

def verify(root):
    p=Protocol(root,False)
    d,u,k,lam,digest=issue(p)
    assert lam>0
    H=p.a.Hcur
    q=F(float(p.a.r3))
    assert F(dot(k,k),T*T)<=q*q
    base=bound=F(0)
    residual=[lam*F(i,T) for i in u]
    for b in (False,True):
        delta=[i-int(b)*j for i,j in zip(u,d)]
        witness=[i-int(b)*j for i,j in zip(k,d)]
        den,loss,val,g=folded(H[p.test&(p.flag==b)],d,delta,witness)
        base+=F(loss,2*den)
        bound+=F(val,2*den)
        residual=[v+F(T*i,2*den) for v,i in zip(residual,g,strict=True)]
    lower=base+lam*(F(dot(u,u),T*T)-q*q)-dot(residual,residual)/lam
    assert lower<=bound<F(1,4) and bound-lower<F(1,10**8)
    s=10**12
    return dict(denominator=s,lower_floor=int(lower*s),upper_ceil=int(bound*s)+1,
                hash=digest,raw_unit_bits=128,dual_lambda=float(lam),inverses=p.undone,
                max_possible_improvement_vs_half_percent=float(100*(1-4*lower)))
if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    print(json.dumps(verify(Path(sys.argv[1])),indent=1,allow_nan=False))
