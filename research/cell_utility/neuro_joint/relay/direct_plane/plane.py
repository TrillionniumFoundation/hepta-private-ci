"""Two lexical columns, one additional projected reply, exact post-rounding guard."""
from fractions import Fraction as F

import numpy as np

from ..direct_history.wire import pack,unpack
from ..direct_schur.exact import P,exact_parameters,history_change,norm
from ..direct_schur.project import matrix,model
from ..model import check


RANDOM = np.random.Generator(np.random.PCG64(174031)).choice([-1.,1.],256)/16.


def dot(x,y):
    a,u = exact_parameters(x)
    b,v = exact_parameters(y)
    return F(sum(i*j for i,j in zip(a,b,strict=True)),u*v)


def interaction(rows,v,z):
    a,e = rows.residual(model(np.zeros(P),v,1.),False)
    b,f = rows.residual(model(np.zeros(P),z,1.),False)
    return F(sum(i*j for i,j in zip(a,b,strict=True)),1<<(e+f))


def installed(v,z,coeff):
    beta,x,y = coeff
    w = model(beta,v,x)
    w[65:] += y*z
    return w


def representable(v,z,x,y):
    # Products of finite binary32 values are exact as binary64.
    # Exactness of the subsequent addition is checked, never presumed.
    if not all(np.isfinite(q).all() and np.array_equal(q,np.asarray(q,dtype="<f4"))
               for q in (v,z,x,y)):
        return False
    a,b = x*v,y*z
    return all(F(float(i))+F(float(j))==F(float(k)) for i,j,k in zip(a,b,a+b,strict=True))


def interval(state,gram,old,new,center,radius):
    b,q = matrix(state)
    base,first = old
    beta,x,y = new
    s,t,u = gram
    f,a,c = map(lambda v:F(float(v)),(first,x,y))
    initial = [F(float(k)) for k in base]
    update = [F(float(k)) for k in beta]
    constant = history_change(b,q,base,beta)
    constant += 4*((a*a-f*f)*s+2*a*c*t+c*c*u)
    weights = [2*(a*j-f*i) for i,j in zip(initial,update,strict=True)]
    weights.extend([-2*(a-f),a*a-f*f])
    weights.extend(2*c*j for j in update)
    weights.extend([-2*c,c*c,2*a*c])
    value = constant+sum(k*m for k,m in zip(weights,center,strict=True))
    error = sum(abs(k)*r for k,r in zip(weights,radius,strict=True))
    return value-error,value+error


def propose(state,gram,terms):
    b,q = matrix(state)
    m = P+2
    values = np.asarray(terms,float)
    check(len(values)==2*m+1 and np.isfinite(values).all(),"terms")
    s,t,u = gram
    if s*u<=t*t:
        return None,"dependent"
    c = np.column_stack((values[:P],values[m:m+P]))
    target = values[[P,m+P]]
    rr = np.asarray([[s,t],[t,u]],float)
    h = np.array([[values[P+1],values[-1]],[values[-1],values[m+P+1]]])+4.*rr
    try:
        solution = np.linalg.solve(b,np.column_stack((q,c)))
        base,slopes = solution[:,0],solution[:,1:]
        reduced = h-c.T@slopes
        reduced = .5*(reduced+reduced.T)
        if not np.isfinite(reduced).all():
            return None,"nonfinite"
        factor = np.linalg.cholesky(reduced)
        coeff = np.linalg.solve(factor.T,np.linalg.solve(factor,target-c.T@base))
    except np.linalg.LinAlgError:
        return None,"pivot"
    if not np.isfinite(coeff).all() or max(abs(coeff))>np.finfo(np.float32).max:
        return None,"nonfinite"
    x,y = map(float,coeff.astype("<f4"))
    fitted = base-slopes@[x,y]
    if not np.isfinite(fitted).all() or max(abs(fitted))>np.finfo(np.float32).max:
        return None,"history"
    return (unpack(pack(fitted,8),P,8),x,y),"solved"


def guarded(state,v,z,old,center,radius):
    gram = norm(v),dot(v,z),norm(z)
    new,reason = propose(state,gram,center)
    if new is None:
        return (*old,0.),None,reason,None
    if not representable(v,z,*new[1:]):
        return (*old,0.),new,"sum",None
    bounds = interval(state,gram,old,new,center,radius)
    if bounds[1]<0:
        return new,new,"accepted",bounds
    return (*old,0.),new,"uncertain",bounds
