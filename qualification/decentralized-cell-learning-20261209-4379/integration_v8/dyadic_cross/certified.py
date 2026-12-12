"""Prove binary64 rounding for a floating solve with exact dyadic residual updates."""
from math import nextafter,isfinite,inf
import numpy as np
import integer as it

def centers(K,D):
    n,rem=divmod(K[7][7],D*D)
    assert not rem and n>0
    sums=[a//D for a in K[7][:7]]
    assert all(v*D==a for v,a in zip(sums,K[7][:7],strict=True))
    return n,sums,max(n*D,it.ceil_norm(sums))
def abs_error(r,den,D,center,reg):
    # Uniform coefficient error only. No prediction is checked in this proof.
    n,sums,m=center
    p,q=reg.as_integer_ratio()
    assert p>0
    u=it.ceil_norm([n*D*x-h*r[7] for x,h in zip(r[:7],sums,strict=True)])
    return abs(r[7])*n*D*D*p+m*u*q,n*n*D*D*den*p
def inside(p,q,e,b):
    # Sufficient symmetric radius, using the smaller of the two neighbour spacings.
    for z in p:
        w=z/q
        if not isfinite(w):return False
        a,d=w.as_integer_ratio()
        x=abs(w)
        gap=x-nextafter(x,0.) if x else nextafter(0.,inf)
        m,n=gap.as_integer_ratio()
        if 2*n*(abs(a*q-z*d)*b+e*d*q)>=m*b*q*d:return False
    return True
def residual(M,D,p,q):
    return [sum(a*b for a,b in zip(row[:8],p,strict=True))-q*row[8] for row in M],D*D*q
def checked(K,D,reg,max_iter=3,trace=None,replay=None):
    M=it.system(K,D,reg)
    if reg>0:
        H,b=it.rounded(K,D,reg)
        center=centers(K,D)
        try:
            def proposal(rhs,index):
                value=it.solve64(H,rhs) if replay is None else np.frombuffer(bytes.fromhex(replay[index]),dtype='<f8')
                if trace is not None:trace.append(value.astype('<f8').tobytes().hex())
                return it.exact_vector(value)
            p,q=proposal(b,0)
            r,den=residual(M,D,p,q)
            for step in range(1,max_iter+1):
                u,v=proposal(np.array([x/den for x in r],dtype=np.float64),step)
                A=max(q,v)
                p=[x*(A//q)-y*(A//v) for x,y in zip(p,u,strict=True)]
                q=A
                r,den=residual(M,D,p,q)
                e,d=abs_error(r,den,D,center,reg)
                if inside(p,q,e,d):
                    return np.array([x/q for x in p]),step
        except (np.linalg.LinAlgError,ArithmeticError,ValueError):pass
    return it.bareiss(M)[0],0
