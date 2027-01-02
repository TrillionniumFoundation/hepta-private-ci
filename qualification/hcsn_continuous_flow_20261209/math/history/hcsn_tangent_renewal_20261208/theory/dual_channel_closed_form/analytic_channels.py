"""Elementary frozen-boundary value and renewal-risk readouts.

Fixed D,r,c,L,a,d; derivatives are with respect to b and physical y only.
U is the exact stationary value with the matching compiled reset cost K(b).
For moving b these are frozen-family readouts, not nonstationary future values.
"""
from dataclasses import dataclass
import math

import numpy as np
from scipy.optimize import brentq


@dataclass(frozen=True)
class Parameters:
    D: float = 1.
    r: float = .3
    c: float = 1.
    L: float = 1.
    a: float = .9
    d: float = 1.755

    def validate(self):
        values=np.asarray(list(self.__dict__.values()),dtype=float)
        if not np.all(np.isfinite(values)):
            raise ValueError('All channel parameters must be finite scalars.')
        if min(self.D,self.r,self.d)<=0 or not self.a<self.L:
            raise ValueError('Require D,r,d>0 and fixed absolute reset a<L.')
        k=math.sqrt(self.r/self.D)
        if not np.isfinite(k) or k<=0 or not np.isfinite(self.r*k) or self.r*k<=0:
            raise ArithmeticError('r/D or r*k exceeds the admitted arithmetic domain.')


def _sinhc_minus_one(x):
    """Stable sinh(x)/x - 1 on |x|<=.5, including x=0."""
    z=x*x
    return z*(1/6+z*(1/120+z*(1/5040+z*(1/362880+
           z*(1/39916800+z*(1/6227020800+z/1307674368000))))))


def _sinh_minus_x(x):
    return x*_sinhc_minus_one(x)


def _geometry(boundary,p):
    p.validate();b=np.asarray(boundary,dtype=float)
    if not np.all(np.isfinite(b)) or np.any(b>=p.a):
        raise ValueError('Require finite b<a for a positive absolute reset gap.')
    k=math.sqrt(p.r/p.D);Z=p.L-b;K=k*Z
    if not np.all(np.isfinite(Z)) or not np.all(np.isfinite(K)) or np.any(K<=0):
        raise ArithmeticError('Boundary geometry exceeds the finite arithmetic domain.')
    return b,k,Z,K


def _value(boundary,y,k,K,v,w,p):
    """No large cosh/sinh; center expansion also protects small k*(L-b)."""
    den=1+np.exp(-K)
    f=(np.exp(-v)-np.exp(-w))/den
    U=(y-p.c)/p.r+f/(p.r*k)
    small=K<=1.
    if np.any(small):
        H=K[small]/2;zeta=v[small]-H
        correction=(2*np.sinh(H/2)**2-_sinhc_minus_one(zeta))/np.cosh(H)
        mean_reward=(boundary[small]+p.L)/2-p.c
        U[small]=mean_reward/p.r+zeta*correction/(p.r*k)
        f[small]=-np.sinh(zeta)/np.cosh(H)
    return U,f


def _hit(K,v,w):
    """Discounted hit transform and h-1, with a stable near-boundary branch."""
    logh=-v+np.log1p(np.exp(-2*w))-np.log1p(np.exp(-2*K))
    hminus=np.expm1(logh)
    near=v<=.5
    if np.any(near):
        vv=v[near]
        hminus[near]=2*np.sinh(vv/2)**2-np.tanh(K[near])*np.sinh(vv)
        logh[near]=np.log1p(hminus[near])
    return np.exp(logh),hminus,logh


def _continuation(k,K,v,w,p):
    """Stable C; internal K here is k*(L-b), not the reset cost."""
    e=np.expm1(-v)
    numerator=v+e-np.exp(-w)*e*e/(1+np.exp(-K))
    small=v<=.5
    if np.any(small):
        vv=v[small]
        numerator[small]=np.tanh(K[small]/2)*2*np.sinh(vv/2)**2-_sinh_minus_x(vv)
    return numerator/(p.r*k)


def _boundary_data(b,k,K,p):
    zeros=np.zeros_like(b)
    Ub,_=_value(b,b,k,K,zeros,K,p)
    va=k*(p.a-b);wa=np.full_like(b,k*(p.L-p.a))
    Ua,_=_value(b,np.full_like(b,p.a),k,K,va,wa,p)
    ha,_,logha=_hit(K,va,wa)
    s=math.exp(-p.r*p.d)
    denominator=-np.expm1(-p.r*p.d+logha)
    if np.any(denominator<=0) or not np.all(np.isfinite(denominator)):
        raise ArithmeticError('Renewal denominator is unresolved or nonpositive.')
    sechK=2*np.exp(-K)/(1+np.exp(-2*K))
    A=1/(p.r*(1+sechK))
    Ca=_continuation(k,K,va,wa,p)
    # Equivalent to s*Ua-Ub without cancellation when r is very small.
    cost=Ca+np.expm1(-p.r*p.d)*Ua
    return {'U_at_b':Ub,'U_at_a':Ua,'h_at_a':ha,
            'renewal_denominator':denominator,'A':A,
            'K':cost,'K_db':-A*denominator}


def evaluate(boundary,physical_y,p=Parameters()):
    """Broadcasting value/risk arrays with fixed-physical-y b and y derivatives.

    Output channels: U, C=U-U(b), h, N. Derivatives are in dictionaries
    output['db'][channel], output['dy'][channel], output['dyy'][channel].
    The b derivative follows the compiled family K=K(b), not a fixed-K policy.
    """
    b0=np.asarray(boundary,dtype=float);y0=np.asarray(physical_y,dtype=float)
    b,y=np.broadcast_arrays(b0,y0)
    shape=b.shape;b=b.ravel().copy();y=y.ravel().copy()
    b,k,Z,K=_geometry(b,p)
    if not np.all(np.isfinite(y)) or np.any(y<b) or np.any(y>p.L):
        raise ValueError('Physical evaluation sites must lie in [b,L].')
    v=k*(y-b);w=k*(p.L-y)
    U,f=_value(b,y,k,K,v,w,p)
    C=_continuation(k,K,v,w,p)
    h,hminus,logh=_hit(K,v,w)
    data=_boundary_data(b,k,K,p);den=data['renewal_denominator'];A=data['A']
    N=h/den
    uy=(-np.expm1(-v))*(-np.expm1(-w))/(p.r*(1+np.exp(-K)))
    hy=-k*h*np.tanh(w)
    hb=h*k*np.tanh(K)
    db={'U':A*h,'C':A*hminus,'h':hb,'N':(hb/den)/den}
    dy={'U':uy,'C':uy,'h':hy,'N':hy/den}
    dyy={'U':k*f/p.r,'C':k*f/p.r,'h':k*k*h,'N':k*k*N}
    result={'U':U,'C':C,'h':h,'N':N,'log_h':logh,
            'physical_y':y,'boundary':b,**data}
    arrays=list(result.values())+list(db.values())+list(dy.values())+list(dyy.values())
    if any(not np.all(np.isfinite(x)) for x in arrays):
        raise ArithmeticError('Channel evaluation exceeds finite arithmetic domain.')
    # Small negative values are not clipped: a failure must remain visible.
    if np.any(C<0) or np.any(h<0) or np.any(h>1+8*np.finfo(float).eps):
        raise ArithmeticError('Continuation/hit range failed the arithmetic-domain check.')
    result={key:value.reshape(shape) for key,value in result.items()}
    result['db']={key:value.reshape(shape) for key,value in db.items()}
    result['dy']={key:value.reshape(shape) for key,value in dy.items()}
    result['dyy']={key:value.reshape(shape) for key,value in dyy.items()}
    return result


def evaluate_ale(boundary,reference_x,p=Parameters()):
    """Broadcast b[...,None] and x to grid sites; x is fixed for db_ale."""
    b,x=np.broadcast_arrays(np.asarray(boundary,dtype=float),np.asarray(reference_x,dtype=float))
    if not np.all(np.isfinite(x)) or np.any(x<0) or np.any(x>1):
        raise ValueError('ALE reference sites must be in [0,1].')
    y=(1-x)*b+x*p.L
    result=evaluate(b,y,p)
    result['reference_x']=x
    result['db_ale']={name:result['db'][name]+(1-x)*result['dy'][name]
                      for name in ['U','C','h','N']}
    result['dx']={name:(p.L-b)*result['dy'][name] for name in ['U','C','h','N']}
    return result


def compile_boundary(boundary,p=Parameters(),require_positive_cost=True):
    """Directly compile target b to reset cost; no iterative fit is performed."""
    original=np.asarray(boundary,dtype=float);b,k,Z,K=_geometry(original.ravel(),p)
    out=_boundary_data(b,k,K,p)
    if require_positive_cost and np.any(out['K']<=0):
        raise ValueError('Target yields nonpositive reset cost; outside this admitted positive-cost model.')
    out['boundary_cost_derivative']=1/out['K_db']
    if any(not np.all(np.isfinite(v)) for v in out.values()):
        raise ArithmeticError('Compiled cost or gradient exceeds finite arithmetic domain.')
    return {name:val.reshape(original.shape) for name,val in out.items()}


def solve_boundary_for_cost(cost,bracket,p=Parameters()):
    """Invert the monotone analytic compiler on a supplied admissible bracket."""
    value=float(cost)
    if not np.isfinite(value) or value<=0:raise ValueError('Positive finite reset cost required.')
    if len(bracket)!=2 or not np.isfinite(bracket).all() or not bracket[0]<bracket[1]<p.a:
        raise ValueError('Provide a finite increasing boundary bracket below reset.')
    fn=lambda b:float(compile_boundary(b,p,require_positive_cost=False)['K'])-value
    left=fn(bracket[0]);right=fn(bracket[1])
    if left*right>0:raise ValueError('Reset cost is not bracketed.')
    return brentq(fn,*bracket,xtol=5e-14,rtol=1e-13)


def _readout_terms(boundary,x,masses,p,channels):
    mass=np.asarray(masses,dtype=float)
    if mass.ndim<1 or not np.all(np.isfinite(mass)) or np.any(mass<0):
        raise ValueError('Masses need a last cell axis and must be finite nonnegative cell masses.')
    if not channels or any(name not in ['U','C','h','N'] for name in channels):
        raise ValueError('Choose one or more of U,C,h,N.')
    b=np.broadcast_to(np.asarray(boundary,dtype=float),mass.shape[:-1])
    xx=np.broadcast_to(np.asarray(x,dtype=float),mass.shape)
    result=evaluate_ale(b[...,None],xx,p)
    values=np.stack([result[name] for name in channels],axis=-1)
    db=np.stack([result['db_ale'][name] for name in channels],axis=-1)
    dx=np.stack([result['dx'][name] for name in channels],axis=-1)
    return mass,b,values,db,dx


def mass_readout(boundary,x,masses,p=Parameters(),channels=('C','h')):
    """Unnormalized active-cell-mass readout; no extra dx and no refractory mix."""
    mass,b,values,db,dx=_readout_terms(boundary,x,masses,p,channels)
    return np.sum(mass[...,None]*values,axis=-2)


def mass_readout_jvp(boundary,x,masses,delta_boundary,delta_masses,p=Parameters(),
                     channels=('C','h'),delta_x=None):
    """Full active readout tangent, including mass and moving-site terms."""
    mass,b,values,db,dx=_readout_terms(boundary,x,masses,p,channels)
    dm=np.broadcast_to(np.asarray(delta_masses,dtype=float),mass.shape)
    dbound=np.broadcast_to(np.asarray(delta_boundary,dtype=float),b.shape)
    if not np.all(np.isfinite(dm)) or not np.all(np.isfinite(dbound)):
        raise ValueError('Readout tangents must be finite.')
    tangent=dm[...,None]*values+mass[...,None]*db*dbound[...,None,None]
    if delta_x is not None:
        dxx=np.broadcast_to(np.asarray(delta_x,dtype=float),mass.shape)
        if not np.all(np.isfinite(dxx)):raise ValueError('Site tangents must be finite.')
        tangent+=mass[...,None]*dx*dxx[...,None]
    return np.sum(tangent,axis=-2)
