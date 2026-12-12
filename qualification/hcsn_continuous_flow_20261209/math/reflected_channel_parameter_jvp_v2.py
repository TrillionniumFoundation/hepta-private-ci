"""Complete first-order physical-parameter chain for reflected reset channels.

Zero drift, upper reflection, matched reset cost. These are frozen-family
readouts, not nonstationary future values or moving double-absorbing-wall
fluxes. All numerical JVPs below use analytic forward-mode arithmetic.
"""
from dataclasses import dataclass
from fractions import Fraction
import math

import numpy as np


PARAMETERS=("D","r","c","L","a","d")
CHANNELS=("U","C","h","N")
DIMENSION=8


@dataclass(frozen=True)
class Parameters:
    D: float=1.
    r: float=.3
    c: float=1.
    L: float=1.
    a: float=.9
    d: float=1.755

    def validate(self):
        if not all(math.isfinite(getattr(self,name)) for name in PARAMETERS):
            raise ValueError("Parameters must be finite scalars")
        if min(self.D,self.r,self.d)<=0 or not self.a<self.L:
            raise ValueError("Require D,r,d>0 and a<L")
        k=math.sqrt(self.r/self.D)
        if not math.isfinite(k) or k<=0:
            raise ArithmeticError("Unresolved k=sqrt(r/D)")


@dataclass
class Jet:
    value: np.ndarray
    tangent: np.ndarray

    @classmethod
    def constant(cls,value):
        value=np.asarray(value,dtype=float)
        return cls(value,np.zeros(value.shape+(DIMENSION,)))

    @classmethod
    def variable(cls,value,index):
        out=cls.constant(value)
        out.tangent[...,index]=1.
        return out

    def other(self,value):
        return value if isinstance(value,Jet) else self.constant(value)

    def __add__(self,value):
        other=self.other(value)
        return Jet(self.value+other.value,self.tangent+other.tangent)
    __radd__=__add__

    def __neg__(self):
        return Jet(-self.value,-self.tangent)

    def __sub__(self,value):
        return self+-self.other(value)

    def __rsub__(self,value):
        return self.other(value)+-self

    def __mul__(self,value):
        other=self.other(value)
        return Jet(self.value*other.value,
                   self.tangent*other.value[...,None]+other.tangent*self.value[...,None])
    __rmul__=__mul__

    def __truediv__(self,value):
        other=self.other(value)
        result=self.value/other.value
        return Jet(result,(self.tangent-result[...,None]*other.tangent)/other.value[...,None])

    def __rtruediv__(self,value):
        return self.other(value)/self

    def __pow__(self,power):
        if not isinstance(power,int) or power<0:
            raise ValueError("Only nonnegative integer powers")
        out=self.constant(1.)
        for _ in range(power):
            out=out*self
        return out

    def exp(self):
        out=np.exp(self.value)
        return Jet(out,out[...,None]*self.tangent)

    def expm1(self):
        return Jet(np.expm1(self.value),np.exp(self.value)[...,None]*self.tangent)

    def log1p(self):
        return Jet(np.log1p(self.value),self.tangent/(1+self.value)[...,None])

    def sqrt(self):
        out=np.sqrt(self.value)
        return Jet(out,self.tangent/(2*out)[...,None])

    def sinh(self):
        return Jet(np.sinh(self.value),np.cosh(self.value)[...,None]*self.tangent)

    def cosh(self):
        return Jet(np.cosh(self.value),np.sinh(self.value)[...,None]*self.tangent)

    def tanh(self):
        value=np.tanh(self.value)
        # Stable sech^2, including large arguments where 1-tanh^2 rounds to 0.
        ex=np.exp(-2*np.abs(self.value))
        derivative=4*ex/(1+ex)**2
        return Jet(value,derivative[...,None]*self.tangent)


def choose(mask,left,right):
    left=left if isinstance(left,Jet) else Jet.constant(left)
    right=right if isinstance(right,Jet) else Jet.constant(right)
    return Jet(np.where(mask,left.value,right.value),
               np.where(np.asarray(mask)[...,None],left.tangent,right.tangent))


def polynomial(x,coefficients):
    out=Jet.constant(coefficients[-1])
    for coefficient in reversed(coefficients[:-1]):
        out=out*x+coefficient
    return out


def compensated_linear(*terms):
    """Faithful linear-coordinate value; analytic linear tangent."""
    terms=tuple(term if isinstance(term,Jet) else Jet.constant(term) for term in terms)
    arrays=np.broadcast_arrays(*(term.value for term in terms))
    shape=arrays[0].shape
    value=np.fromiter((math.fsum(parts) for parts in zip(*(v.ravel() for v in arrays))),
                      dtype=float,count=arrays[0].size).reshape(shape)
    tangent=sum((term.tangent for term in terms),np.zeros(DIMENSION))
    return Jet(value,tangent)


def _tanhc_coefficients():
    values=[Fraction(1)]
    for n in range(1,21):
        values.append(-sum(values[j]*values[n-1-j] for j in range(n))/Fraction(2*n+1))
    return tuple(map(float,values))


TANHC_COEFFICIENTS=_tanhc_coefficients()
C2_COEFFICIENTS=tuple(2/math.factorial(2*n+2) for n in range(13))
S3_COEFFICIENTS=tuple(6/math.factorial(2*n+3) for n in range(13))
EXPREL_COEFFICIENTS=tuple(1/math.factorial(n+1) for n in range(20))


def tanhc(x):
    small=np.abs(x.value)<=.5
    xs=choose(small,x,0.)
    # The unused direct branch has a safe nonzero denominator.
    xd=choose(small,1.,x)
    return choose(small,polynomial(xs*xs,TANHC_COEFFICIENTS),xd.tanh()/xd)


def exprel(x):
    small=np.abs(x.value)<=.5
    xs=choose(small,x,0.)
    xd=choose(small,1.,x)
    return choose(small,polynomial(xs,EXPREL_COEFFICIENTS),xd.expm1()/xd)


def c2_small(x):
    return polynomial(x*x,C2_COEFFICIENTS)


def s3_small(x):
    return polynomial(x*x,S3_COEFFICIENTS)


def parameter_jets(p):
    p.validate()
    return {name:Jet.variable(getattr(p,name),i) for i,name in enumerate(PARAMETERS)}


def site_parts(b,y,p,gap=None,upper_gap=None,centered=None):
    Z=p["L"]-b
    k=(p["r"]/p["D"]).sqrt()
    gap=y-b if gap is None else gap
    upper_gap=p["L"]-y if upper_gap is None else upper_gap
    theta=k*Z
    v,w=k*gap,k*upper_gap
    midpoint_reward=compensated_linear(b/2,p["L"]/2,-p["c"])
    centered=(compensated_linear(y,-b/2,-p["L"]/2)
              if centered is None else centered)
    den=1+(-theta).exp()
    f=((-v).exp()-(-w).exp())/den
    small_center=np.abs((k*centered).value)<=.5
    zcenter=choose(small_center,k*centered,0.)
    sinh_center=zcenter*(1+zcenter*zcenter/6*s3_small(zcenter))
    f_center=-2*(-theta/2).exp()*sinh_center/den
    f=choose(small_center,f_center,f)
    correction=(centered+f/k)/p["r"]
    small=theta.value<=1.
    H=choose(small,theta/2,0.)
    t=choose(small,centered,0.)
    zeta=k*t
    centered_correction=(t/p["D"]*(Z*Z/8*c2_small(H)
                          -t*t/6*s3_small(zeta))/H.cosh())
    correction=choose(small,centered_correction,correction)
    U=midpoint_reward/p["r"]+correction
    # Stable mathematical first partials, rather than cancellation of the
    # affine and correction paths at a wall or in an exponentially small tail.
    ub=((-v).exp()*(1+(-2*w).exp())/(p["r"]*den*den)).value
    ul=((-w).exp()*(1+(-2*v).exp())/(p["r"]*den*den)).value
    ul_delta=((-w).exp()*(-v).expm1()**2/(p["r"]*den*den)).value
    uy=(( -(-v).expm1())*(-(-w).expm1())/(p["r"]*den)).value
    ud,ur=U.tangent[...,0].copy(),U.tangent[...,1].copy()
    U=Jet(U.value,
          ud[...,None]*p["D"].tangent+ur[...,None]*p["r"].tangent
          +(-1/p["r"].value)[...,None]*p["c"].tangent
          +ub[...,None]*b.tangent+ul[...,None]*p["L"].tangent
          +uy[...,None]*y.tangent)
    e=(-v).expm1()
    C=(v+e-(-w).exp()*e*e/den)/(p["r"]*k)
    near=v.value<=.5
    q=choose(near,gap,0.)
    vv=k*q
    C_near=(Z*q*q/(4*p["D"])*tanhc(theta/2)*c2_small(vv)
            -q*q*q/(6*p["D"])*s3_small(vv))
    C=choose(near,C_near,C)
    logh=-v+(-2*w).exp().log1p()-(-2*theta).exp().log1p()
    hminus=2*(vv/2).sinh()**2-theta.tanh()*vv.sinh()
    logh=choose(near,hminus.log1p(),logh)
    return dict(U=U,C=C,h=logh.exp(),log_h=logh,correction=correction,
                midpoint_reward=midpoint_reward,k=k,theta=theta,
                physical_partials=dict(b=ub,L=ul,y=uy,L_delta_from_lower=ul_delta))


def family_parts(b,p):
    lower=site_parts(b,b,p)
    reset=site_parts(b,p["a"],p)
    rd=p["r"]*p["d"]
    rho=-(-rd+reset["log_h"]).expm1()
    K=(reset["C"]-p["d"]*exprel(-rd)*reset["midpoint_reward"]
       +(-rd).expm1()*reset["correction"])
    kd,kr=K.tangent[...,0].copy(),K.tangent[...,1].copy()
    s=(-rd).exp().value
    kb=-lower["physical_partials"]["b"]*rho.value
    kL=((-rd).expm1().value*lower["physical_partials"]["L"]
        +s*reset["physical_partials"]["L_delta_from_lower"])
    ka=s*reset["physical_partials"]["y"]
    kc=(p["d"]*exprel(-rd)).value
    kdelay=-s*(reset["midpoint_reward"]+p["r"]*reset["correction"]).value
    K=Jet(K.value,
          kd[...,None]*p["D"].tangent+kr[...,None]*p["r"].tangent
          +kc[...,None]*p["c"].tangent+kL[...,None]*p["L"].tangent
          +ka[...,None]*p["a"].tangent+kdelay[...,None]*p["d"].tangent
          +kb[...,None]*b.tangent)
    return lower,reset,rho,K


def collect(fields,input_name,semantic,physical_y=None):
    result={name:value.value for name,value in fields.items()}
    result["jacobian"]={name:value.tangent for name,value in fields.items()}
    result["parameter_gradient"]={
        name:{parameter:value.tangent[...,i] for i,parameter in enumerate(PARAMETERS)}
        for name,value in fields.items()
    }
    result["db"]={name:value.tangent[...,6] for name,value in fields.items()}
    result["dinput"]={name:value.tangent[...,7] for name,value in fields.items()}
    result["jacobian_names"]=PARAMETERS+("b",input_name)
    result["input_semantic"]=semantic
    result["cost_semantic"]="matching K(b,p) family; not fixed external K"
    if physical_y is not None:
        result["physical_y"]=physical_y.value
    for value in fields.values():
        if not (np.isfinite(value.value).all() and np.isfinite(value.tangent).all()):
            raise ArithmeticError("Nonfinite channel or derivative")
    return result


def evaluate(boundary,p=Parameters(),*,physical_y=None,reference_x=None):
    if (physical_y is None)==(reference_x is None):
        raise ValueError("Supply exactly one of physical_y or reference_x")
    raw=physical_y if physical_y is not None else reference_x
    braw,raw=np.broadcast_arrays(np.asarray(boundary,dtype=float),np.asarray(raw,dtype=float))
    p.validate()
    if not np.isfinite(braw).all() or np.any(braw>=p.a) or not np.isfinite(raw).all():
        raise ValueError("Require finite b<a and finite sites")
    b=Jet.variable(braw,6)
    coord=Jet.variable(raw,7)
    pj=parameter_jets(p)
    if physical_y is not None:
        if np.any(raw<braw) or np.any(raw>p.L):
            raise ValueError("Physical sites must lie in [b,L]")
        y=coord
        point=site_parts(b,y,pj)
        input_name,semantic="y","fixed_physical_y"
    else:
        if np.any(raw<0) or np.any(raw>1):
            raise ValueError("ALE sites must lie in [0,1]")
        y=(1-coord)*b+coord*pj["L"]
        Z=pj["L"]-b
        point=site_parts(b,y,pj,gap=Z*coord,upper_gap=Z*(1-coord),
                         centered=Z*(coord-.5))
        input_name,semantic="x","fixed_ALE_x"
    lower,reset,rho,K=family_parts(b,pj)
    if np.any(rho.value<=0):
        raise ArithmeticError("Unresolved/nonpositive renewal denominator")
    fields={name:point[name] for name in ("U","C","h","log_h")}
    fields.update(N=point["h"]/rho,K=K,renewal_denominator=rho,
                  U_at_b=lower["U"],U_at_a=reset["U"],h_at_a=reset["h"])
    if np.any(fields["C"].value<0):
        raise ArithmeticError("Negative numerical continuation advantage; no clipping")
    return collect(fields,input_name,semantic,physical_y=y)


def evaluate_age(boundary,p=Parameters(),*,remaining_time=None,elapsed_age=None):
    if (remaining_time is None)==(elapsed_age is None):
        raise ValueError("Supply exactly one of remaining_time or elapsed_age")
    raw=remaining_time if remaining_time is not None else elapsed_age
    braw,raw=np.broadcast_arrays(np.asarray(boundary,dtype=float),np.asarray(raw,dtype=float))
    p.validate()
    if (not np.isfinite(braw).all() or np.any(braw>=p.a)
            or not np.isfinite(raw).all() or np.any(raw<0) or np.any(raw>p.d)):
        raise ValueError("Require b<a and age coordinate in [0,d]")
    b=Jet.variable(braw,6)
    coordinate=Jet.variable(raw,7)
    pj=parameter_jets(p)
    if remaining_time is not None:
        u=coordinate
        input_name,semantic="u","fixed_remaining_time"
    else:
        u=pj["d"]-coordinate
        input_name,semantic="xi","fixed_elapsed_age"
    lower,reset,rho,K=family_parts(b,pj)
    if np.any(rho.value<=0):
        raise ArithmeticError("Unresolved/nonpositive renewal denominator")
    exponent=-pj["r"]*u
    discount=exponent.exp()
    C=(reset["C"]-u*exprel(exponent)*reset["midpoint_reward"]
       +exponent.expm1()*reset["correction"])
    cd,cr=C.tangent[...,0].copy(),C.tangent[...,1].copy()
    cc=(u*exprel(exponent)).value
    cL=(exponent.expm1().value*lower["physical_partials"]["L"]
        +discount.value*reset["physical_partials"]["L_delta_from_lower"])
    ca=discount.value*reset["physical_partials"]["y"]
    cb=lower["physical_partials"]["b"]*(exponent+reset["log_h"]).expm1().value
    cu=-discount.value*(reset["midpoint_reward"]+pj["r"]*reset["correction"]).value
    C=Jet(C.value,
          cd[...,None]*pj["D"].tangent+cr[...,None]*pj["r"].tangent
          +cc[...,None]*pj["c"].tangent+cL[...,None]*pj["L"].tangent
          +ca[...,None]*pj["a"].tangent+cb[...,None]*b.tangent
          +cu[...,None]*u.tangent)
    fields=dict(U=discount*reset["U"],C=C,
                h=(exponent+reset["log_h"]).exp(),
                N=(exponent+reset["log_h"]).exp()/rho,
                K=K,renewal_denominator=rho,remaining_time=u)
    return collect(fields,input_name,semantic)


def compile_boundary(boundary,p=Parameters(),require_positive_cost=True):
    braw=np.asarray(boundary,dtype=float)
    p.validate()
    if not np.isfinite(braw).all() or np.any(braw>=p.a):
        raise ValueError("Require finite b<a")
    b=Jet.variable(braw,6)
    _,_,rho,K=family_parts(b,parameter_jets(p))
    if require_positive_cost and np.any(K.value<=0):
        raise ValueError("Matched cost is outside the positive-cost model")
    return collect(dict(K=K,renewal_denominator=rho),"unused","fixed_boundary")


def mass_readout_jvp(boundary,reference_x,active_masses,age_coordinates,age_masses,
                     p=Parameters(),*,age_semantic="remaining",delta_parameters=None,
                     delta_boundary=0.,delta_reference_x=0.,delta_active_masses=0.,
                     delta_age_coordinates=0.,delta_age_masses=0.,channels=("C","N")):
    if not channels or any(name not in CHANNELS for name in channels):
        raise ValueError("Select U,C,h,N channels")
    active=np.asarray(active_masses,dtype=float)
    age=np.asarray(age_masses,dtype=float)
    if active.ndim<1 or age.ndim<1 or active.shape[:-1]!=age.shape[:-1]:
        raise ValueError("Active/age arrays need matching batch axes")
    if (not np.isfinite(active).all() or not np.isfinite(age).all()
            or np.any(active<0) or np.any(age<0)):
        raise ValueError("Cell masses must be finite nonnegative")
    batch=active.shape[:-1]
    b=np.broadcast_to(np.asarray(boundary,dtype=float),batch)
    x=np.broadcast_to(np.asarray(reference_x,dtype=float),active.shape)
    u=np.broadcast_to(np.asarray(age_coordinates,dtype=float),age.shape)
    act=evaluate(b[...,None],p,reference_x=x)
    if age_semantic=="remaining":
        aged=evaluate_age(b[...,None],p,remaining_time=u)
    elif age_semantic=="elapsed":
        aged=evaluate_age(b[...,None],p,elapsed_age=u)
    else:
        raise ValueError("Age semantic must be remaining or elapsed")
    directions=delta_parameters or {}
    if any(name not in PARAMETERS for name in directions):
        raise ValueError("Unknown parameter direction")
    dp=np.array([float(directions.get(name,0.)) for name in PARAMETERS])
    db=np.broadcast_to(np.asarray(delta_boundary,dtype=float),batch)
    dx=np.broadcast_to(np.asarray(delta_reference_x,dtype=float),active.shape)
    du=np.broadcast_to(np.asarray(delta_age_coordinates,dtype=float),age.shape)
    dm=np.broadcast_to(np.asarray(delta_active_masses,dtype=float),active.shape)
    dn=np.broadcast_to(np.asarray(delta_age_masses,dtype=float),age.shape)
    if any(not np.isfinite(v).all() for v in (dp,db,dx,du,dm,dn)):
        raise ValueError("Directions must be finite")
    values=[];tangents=[]
    for name in channels:
        af,gf=act[name],aged[name]
        aj,gj=act["jacobian"][name],aged["jacobian"][name]
        da=np.sum(aj[...,:6]*dp,axis=-1)+aj[...,6]*db[...,None]+aj[...,7]*dx
        dg=np.sum(gj[...,:6]*dp,axis=-1)+gj[...,6]*db[...,None]+gj[...,7]*du
        values.append(np.sum(active*af,axis=-1)+np.sum(age*gf,axis=-1))
        tangents.append(np.sum(dm*af+active*da,axis=-1)+np.sum(dn*gf+age*dg,axis=-1))
    return dict(channels=channels,value=np.stack(values,axis=-1),
                jvp=np.stack(tangents,axis=-1),age_semantic=age_semantic,
                normalization="cell masses; no extra cell width or active-mass normalization")
