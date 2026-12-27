"""Endpoint-boundary implicit Euler phase cell with a uniform unique-root bound."""
from dataclasses import dataclass, field
import json
import math
from pathlib import Path
import sys
from types import MappingProxyType
import numpy as np
from scipy.optimize import brentq

BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE/'fixed_upper_moving_phase_20261222'))
sys.path.insert(0,str(BASE/'fixed_upper_geometry_20261222'))
from moving import MovingPhase,checked,frozen
from geometry import MarginRiskGeometry


def sigmoid(value):
    value=np.asarray(value,dtype=float)
    result=np.empty_like(value)
    positive=value>=0
    result[positive]=1/(1+np.exp(-value[positive]))
    exponential=np.exp(value[~positive])
    result[~positive]=exponential/(1+exponential)
    return result


@dataclass(frozen=True)
class Step:
    signature: str
    before: np.ndarray
    control: np.ndarray
    after: np.ndarray
    observation: object
    root_slope: float
    root_boundary_slope: float
    root_residual: float
    recovery_residual: float
    boundary_residual: float
    dynamic_residual: np.ndarray
    root_bracket: np.ndarray
    energy_before: float
    energy_after: float
    energy_upper: float
    function_evaluations: int


@dataclass(frozen=True)
class MovingImplicit:
    phase: MovingPhase=field(default_factory=lambda:MovingPhase(substeps=1))
    profile='hepta.hcsn.fixed-H.moving-phase.endpoint-implicit-Euler.v1'

    def __post_init__(self):
        if not isinstance(self.phase,MovingPhase) or self.phase.substeps!=1:
            raise ValueError('one-step MovingPhase channel holder required; RK4 substeps are not used')
        p=self.phase;m=p.model
        geometry=MarginRiskGeometry(m,cost_lower=p.cost_box[0],cost_upper=p.cost_box[1])
        if (geometry.lower,geometry.upper)!=p.boundary_box:
            raise ValueError('geometry and phase boundary boxes differ')
        lo,hi=(m.fields(b) for b in p.boundary_box)
        ell_lo,ell_hi=-lo.hprime_zero,-hi.hprime_zero
        hRlo,hRhi=lo.hitting(m.reset),hi.hitting(m.reset)
        risk_den_min=m.missing+m.survival*hi._one_minus_hitting(m.reset)**2
        amplitude_max=m.missing/risk_den_min
        product_max=(.25 if hRlo<=.5<=hRhi else max(hRlo*(1-hRlo),hRhi*(1-hRhi)))
        amplitude_shape_max=2*m.survival*m.missing*product_max*ell_lo/risk_den_min**2
        risk_spatial_max=amplitude_max*(-m.roots[1])/2
        call_scale_min=hi.call(m.upper)
        call_spatial_max=m.reward/(m.discount*call_scale_min)
        call_shape_max=(m.reward*(-m.roots[1])*lo._one_minus_hitting(m.upper)/
                        (m.discount*ell_hi*call_scale_min))
        risk_shape_max=amplitude_shape_max+amplitude_max*ell_lo/2
        den=1+p.dt*p.epsilon*p.gamma
        d=1+p.dt*p.damping+p.dt**2*p.epsilon/den
        margin=d-p.dt*p.risk_weight*risk_spatial_max
        q=math.exp(-p.relaxation*p.dt)
        alpha=-math.expm1(-p.relaxation*p.dt)
        constants=dict(denominator=den,d=d,monotonicity_margin=margin,q=q,alpha=alpha,
            risk_amplitude_max=amplitude_max,risk_spatial_max=risk_spatial_max,
            call_spatial_max=call_spatial_max,call_shape_max=call_shape_max,
            risk_shape_max=risk_shape_max,amplitude_shape_max=amplitude_shape_max,
            call_scale_min=call_scale_min,ell_min=ell_hi,ell_max=ell_lo,
            force_shape_max=p.restoring*call_shape_max+p.risk_weight*risk_shape_max)
        if not all(math.isfinite(v) for v in constants.values()):
            raise ValueError('finite uniform constants required')
        if margin<=0 or not 0<alpha<=1 or not 0<=q<1:
            raise ValueError('positive global root margin and resolved boundary relaxation required')
        object.__setattr__(self,'geometry',geometry)
        object.__setattr__(self,'constants',MappingProxyType(constants))

    @property
    def h(self):
        return self.phase.dt

    def configuration(self):
        p=self.phase
        return dict(profile=self.profile,physics=vars(p.model),restoring=p.restoring,
            risk_weight=p.risk_weight,damping=p.damping,epsilon=p.epsilon,gamma=p.gamma,
            relaxation=p.relaxation,h=self.h,cost_box=p.cost_box,boundary_box=p.boundary_box,
            constants=dict(self.constants),
            timing='exact relaxed endpoint b; implicit Euler x/v fields evaluated at b_plus',
            controls=['drive','target_boundary'],
            derivative='implicit-function derivative of the unique mathematical root, evaluated at its numerical approximation')

    def signature(self):
        return json.dumps(self.configuration(),sort_keys=True,separators=(',',':'),allow_nan=False)

    def state(self,value):
        return self.phase.state(value)

    def control(self,value):
        result=checked(value,(2,),'drive and target boundary')
        if not self.phase.boundary_box[0]<=result[1]<=self.phase.boundary_box[1]:
            raise ValueError('target boundary outside invariant box')
        return result

    def boundary_endpoint(self,before_boundary,target):
        return float(before_boundary+self.constants['alpha']*(target-before_boundary))

    def raw_control(self,values):
        values=np.asarray(values,dtype=float)
        if values.shape[-1:]!=(2,) or not np.all(np.isfinite(values)):
            raise ValueError('finite (...,2) drive/logit values required')
        lo,hi=self.phase.boundary_box
        result=np.array(values,copy=True)
        result[...,1]=lo+(hi-lo)*sigmoid(values[...,1])
        return frozen(result)

    def residuals(self,before,control,after):
        before=self.state(before);control=self.control(control);after=self.state(after)
        p=self.phase;h=self.h;den=self.constants['denominator'];d=self.constants['d']
        x,v,b=map(float,before);z,vn,bn=map(float,after);u,target=map(float,control)
        c,risk,*_=p.channels(z,bn)
        rhs=x+h*u-h*v/den
        scalar=d*z+h*p.restoring*c+h*p.risk_weight*risk-rhs
        recovery=vn-(v+h*p.epsilon*z)/den
        boundary=math.fsum((bn,-self.constants['q']*b,-self.constants['alpha']*target))
        field=np.array([u-p.damping*z-p.restoring*c-p.risk_weight*risk-vn,
                        p.epsilon*(z-p.gamma*vn)])
        dynamics=np.asarray(after[:2])-np.asarray(before[:2])-h*field
        return dict(scalar=float(scalar),recovery=float(recovery),boundary=float(boundary),
                    dynamic=frozen(dynamics))

    def step(self,before,control):
        before=self.state(before);control=self.control(control)
        p=self.phase;h=self.h;den=self.constants['denominator'];d=self.constants['d']
        x,v,b=map(float,before);u,target=map(float,control)
        bn=self.boundary_endpoint(b,target)
        if not p.boundary_box[0]<=bn<=p.boundary_box[1]:
            raise ArithmeticError('rounded boundary endpoint outside invariant box')
        rhs=x+h*u-h*v/den
        low=(rhs-h*(p.restoring+p.risk_weight*self.constants['risk_amplitude_max']))/d
        high=rhs/d
        if not all(math.isfinite(z) for z in (rhs,low,high)):
            raise ArithmeticError('finite root bracket required')
        evaluations=0
        def equation(z):
            nonlocal evaluations
            evaluations+=1
            c,risk,*_=p.channels(float(z),bn)
            return float(d*z+h*p.restoring*c+h*p.risk_weight*risk-rhs)
        fl,fu=equation(low),equation(high)
        for _ in range(16):
            if fl<=0<=fu:break
            if fl>0:
                low=math.nextafter(low,-math.inf);fl=equation(low)
            if fu<0:
                high=math.nextafter(high,math.inf);fu=equation(high)
        if not fl<=0<=fu:
            raise ArithmeticError('rounded monotone bracket unresolved')
        if fl==0:z=low
        elif fu==0:z=high
        else:z=brentq(equation,low,high,xtol=5e-324,rtol=4*math.ulp(1.),maxiter=200)
        candidates=(z,math.nextafter(z,-math.inf),math.nextafter(z,math.inf))
        z=min(candidates,key=lambda value:abs(equation(value)))
        c,risk,cx,px,cb,pb,_=p.channels(float(z),bn)
        slope=d+h*p.restoring*cx+h*p.risk_weight*px
        shape=h*(p.restoring*cb+p.risk_weight*pb)
        if not math.isfinite(slope) or slope<=0 or not math.isfinite(shape):
            raise ArithmeticError('finite positive implicit derivative required')
        vn=(v+h*p.epsilon*z)/den
        after=self.state([z,vn,bn])
        residual=self.residuals(before,control,after)
        energy_before=(p.epsilon*x*x+v*v)/2
        energy_after=(p.epsilon*z*z+vn*vn)/2
        force=abs(u)+p.restoring+p.risk_weight*self.constants['risk_amplitude_max']
        constant=p.epsilon*force**2/(2*p.damping)
        decay=min(p.damping,2*p.epsilon*p.gamma)
        correction=p.epsilon*abs(z*residual['dynamic'][0])+abs(vn*residual['dynamic'][1])
        energy_upper=(energy_before+h*constant+correction)/(1+h*decay)
        if not all(math.isfinite(value) for value in (energy_before,energy_after,energy_upper)):
            raise ArithmeticError('energy diagnostic outside numerical range')
        return Step(self.signature(),before,control,after,p.observation(after),float(slope),
            float(shape),residual['scalar'],residual['recovery'],residual['boundary'],
            residual['dynamic'],frozen([low,high]),float(energy_before),float(energy_after),
            float(energy_upper),evaluations)

    def pullback(self,step,*,terminal=None,output=None):
        if not isinstance(step,Step) or step.signature!=self.signature():
            raise ValueError('step belongs to another moving-implicit configuration')
        terminal=checked(np.zeros(3) if terminal is None else terminal,(3,),'terminal seed')
        output=checked(np.zeros(4) if output is None else output,(4,),'observation seed')
        seed=terminal+step.observation.jacobian.T@output
        p=self.phase;h=self.h;den=self.constants['denominator']
        reduced=seed[0]+h*p.epsilon*seed[1]/den
        root_bar=reduced/step.root_slope
        endpoint_b=seed[2]-step.root_boundary_slope*root_bar
        old=[root_bar,seed[1]/den-h*root_bar/den,self.constants['q']*endpoint_b]
        control=[h*root_bar,self.constants['alpha']*endpoint_b]
        return MappingProxyType(dict(state=checked(old,(3,),'state cotangent'),
                                     control=checked(control,(2,),'control cotangent')))
