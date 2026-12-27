"""Exact dyadic certificates for all subsets of 49 among 52 measured rows."""
from base import *
from fractions import Fraction as F
from itertools import combinations
from functools import lru_cache

D=1<<160


def dyadic(M):
    a=np.asarray(M)
    out=np.empty(a.shape,dtype=object)
    for i,x in enumerate(a.flat):
        p,q=float(x).as_integer_ratio()
        assert D%q==0
        out.flat[i]=p*(D//q)
    return out


def norm(M):return int(np.max(np.sum(abs(M),axis=1)))


def refine(C,H,A):
    # Residual correction rounded to the common dyadic grid. Correctness
    # uses the recomputed exact residual, not a convergence assumption.
    return C-((C@H)@A+D*D//2)//(D*D)


def adj(a,b):
    x,y,z=a
    u,v,w=b
    return y*w-z*v,z*u-x*w,x*v-y*u


def extreme(C):
    den=1;num=0;checked=0
    rows=[tuple(t)for t in C.T]
    products={(a,b):adj(rows[a],rows[b]) for a,b in combinations(range(len(rows)),2)}
    total={k:sum(map(abs,v))for k,v in products.items()}
    for i,j,k in combinations(range(len(rows)),3):
        a,b,c=rows[i]
        x,y,z=products[j,k]
        det=abs(a*x+b*y+c*z)
        assert det>0
        scale=max(total[j,k],total[i,k],total[i,j])
        if scale*den>num*det:num,den,where=scale,det,(i,j,k)
        checked+=1
    assert checked==22100
    return F(num*D,den),where,checked


def normal(H):
    sign=np.where(H[0]<0,-1.,1.)
    h=H*sign
    j=sorted(range(h.shape[1]),key=lambda i:tuple(h[:,i]))
    return np.ascontiguousarray(h[:,j],dtype=np.float64).tobytes()


@lru_cache(maxsize=32)
def certificate(payload):
    x=np.frombuffer(payload,dtype=np.float64).reshape(52,49)
    h=dyadic(x)
    A=dyadic(np.linalg.pinv(x))
    C=dyadic(np.linalg.qr(x,mode='complete')[0][:,49:].T)
    C=refine(C,h,A)
    identity=np.eye(49,dtype=object)*D**2
    a=F(norm(A),D)
    c=F(norm(C),D)
    e=F(norm(A@h-identity),D**2)
    g=F(norm(C@h),D**2)
    alpha,where,n=extreme(C)
    margin=1-e-a*alpha*g
    assert margin>0
    bound=a*(1+alpha*c)/margin
    return dict(sha=sha256(payload).hexdigest(),triples=n,largest=where,
          alpha_upper=ceil(alpha),beta_upper=ceil(bound),norm_a=float(a),norm_c=float(c),
          err_a=float(e),err_c=float(g),margin=float(margin))


def ceil(x):return -(-x.numerator//x.denominator)


def upper(x):return np.nextafter(float(x),np.inf).item()


def exclude(H,y,r):
    # A numerical left null vector is only a proposal. The strict inequality
    # below uses its exact represented binary value, as well as exact data.
    h=dyadic(H);z=dyadic(y);radius=dyadic(r)
    rows=[]
    n=len(y)
    for i in range(n):
        keep=np.arange(n)!=i
        q=np.linalg.qr(H[keep],mode='complete')[0][:,-1]
        v=dyadic(q)
        lhs=abs(v@z[keep])
        rhs=abs(v)@radius[keep]+4*sum(abs(v@h[keep]))
        if lhs<=rhs:rows.append(i)
    return rows


def verify_radius(H,y,r,coef):
    # Along any surviving outlier choice, the reference is in an interval
    # around the measured scalars. The fit need not be the exact minimizer.
    h=dyadic(H);z=dyadic(y);radius=dyadic(r);t=dyadic(coef)
    A=dyadic(np.linalg.pinv(H))
    a=norm(A)
    e=norm(A@h-np.eye(49,dtype=object)*D**2)
    assert e<D**2
    residual=abs(h@t-D*z)+D*radius
    return upper(F(a*int(residual.max()),D*(D**2-e)))
