"""Continuum first-window checks for a constant-velocity perturbation.

Uses finite-corridor killed Gaussian image kernels, not a space/time grid,
Torch, a neural backward pass, or the likelihood proof as a numerical
solver. The score is independently reduced using the endpoint identity for
W_t and the lower-hit endpoint identity for W_T. This is a check of the
moment derivative, not a trained closed-loop experiment.
"""
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from scipy.integrate import quad, quad_vec


@dataclass(frozen=True)
class Contract:
    drift: float=-.5
    volatility: float=.25
    discount: float=.5
    reward: float=1.
    reset: float=.2
    delay: float=.1
    length: float=2.
    boundary_low: float=-.45
    boundary_high: float=-.05
    relaxation: float=1.5

    @property
    def kappa(self):
        return 2*self.discount/(math.hypot(self.drift,
            math.sqrt(2*self.discount)*self.volatility)-self.drift)

    def call(self,y):
        k=self.kappa
        return self.reward/(self.discount*k)*(k*y+np.expm1(-k*y))

    @property
    def scale(self):return float(self.call(self.length))

    def fields(self,b,y,remaining):
        k=self.kappa;r=self.discount;q=self.reward
        delta=math.exp(-r*self.delay)
        missing=-math.expm1(-r*self.delay)
        gap=self.reset-b
        ha=math.exp(-k*gap)
        psi_a=2*ha-ha*ha
        psi_a_b=2*k*ha*(1-ha)
        denominator=missing+delta*(1-ha)**2
        amplitude=missing/denominator
        amplitude_b=missing*delta*psi_a_b/denominator**2
        if remaining is None:
            hit=math.exp(-k*y)
            psi=2*hit-hit*hit
            return (np.array([self.call(y)/self.scale,amplitude*psi]),
                    np.array([0.,amplitude_b*psi]))
        I=q/r*(b+self.volatility**2*k/(2*r))
        ua=I+self.call(gap)
        wait=math.exp(-r*remaining)
        value=np.array([(wait*ua-I)/self.scale,wait*amplitude*psi_a])
        derivative=np.array([q/(r*self.scale)*(wait*ha-1),
                             wait*missing*psi_a_b/denominator**2])
        return value,derivative


def killed_density(p,t,z,y,beta):
    """Exact Gaussian image series, with tails negligible on the checked domain."""
    variance=p.volatility**2*t
    norm=math.sqrt(2*math.pi*variance)
    central=math.exp(-(y-z)**2/(2*variance))*(-math.expm1(-2*y*z/variance))
    images=central
    for integer in (-2,-1,1,2):
        images+=math.exp(-(y-z+2*integer*p.length)**2/(2*variance))
        images-=math.exp(-(y+z+2*integer*p.length)**2/(2*variance))
    return math.exp(beta*(y-z)/p.volatility**2-beta*beta*t/(2*p.volatility**2))*images/norm


def lower_hit_density(p,t,z,beta):
    if t<=0:return 0.
    variance=p.volatility**2*t
    common=-beta*z/p.volatility**2-beta*beta*t/(2*p.volatility**2)
    total=0.
    for integer in range(-2,3):
        distance=z+2*integer*p.length
        total+=distance*math.exp(-distance*distance/(2*variance)+common)
    return total/(p.volatility*math.sqrt(2*math.pi)*t**1.5)


def evaluate(p,b0,velocity,horizon):
    if not 0<horizon<p.delay:
        raise ValueError('The strict first-window hypothesis is required')
    b=b0+velocity*horizon
    if not p.boundary_low<b0<p.boundary_high or not p.boundary_low<b<p.boundary_high:
        raise ValueError('The complete linear wall must remain in the boundary interval')
    z=p.reset-b0
    beta=p.drift-velocity
    def active_integrand(y):
        density=killed_density(p,horizon,z,y,beta)
        values,partial_b=p.fields(b,y,None)
        score=-(y-z-beta*horizon)/p.volatility**2
        return np.concatenate([values*density,partial_b*density,values*density*score,
                               np.array([density])])
    active,error_active=quad_vec(active_integrand,0,p.length,epsabs=1e-13,epsrel=1e-13)
    def age_integrand(s):
        density=lower_hit_density(p,s,z,beta)
        values,partial_b=p.fields(b,None,p.delay-horizon+s)
        score=(z+beta*s)/p.volatility**2
        return np.concatenate([values*density,partial_b*density,values*density*score,
                               np.array([density])])
    age,error_age=quad_vec(age_integrand,0,horizon,epsabs=1e-13,epsrel=1e-13)
    upper,_=quad(lambda s:lower_hit_density(p,s,p.length-z,-beta),0,horizon,
                 epsabs=1e-13,epsrel=1e-13)
    values=active[:2]+age[:2]
    field_part=horizon*(active[2:4]+age[2:4])
    score_part=active[4:6]+age[4:6]
    return dict(value=values,derivative=field_part+score_part,
                direct_boundary_term=field_part,law_score_term=score_part,
                active_probability=float(active[-1]),age_probability=float(age[-1]),
                escaped_probability=float(upper),
                mass_error=float(abs(active[-1]+age[-1]+upper-1)),
                quadrature_error_estimate=float(error_active+error_age))


def proof_window(p,gain_call,gain_risk,link_spectral_norm):
    if not all(math.isfinite(x) and x>=0 for x in (gain_call,gain_risk,link_spectral_norm)):
        raise ValueError('Finite nonnegative coefficient bounds required')
    B1C=p.reward/(p.discount*p.scale)
    B1R=p.kappa/(2*(-math.expm1(-p.discount*p.delay)))
    H=p.delay/2
    for count in range(1000):
        Q=p.relaxation*H*(1+.5*link_spectral_norm)
        Q+=p.relaxation*(p.boundary_high-p.boundary_low)/4*(
            gain_call*(B1C*H+math.sqrt(H)/p.volatility)
            +gain_risk*(B1R*H+math.sqrt(H)/p.volatility))
        if Q<=.5:
            return dict(horizon=H,velocity_derivative_norm_bound=Q,
                        inverse_bound=1/(1-Q),gain_call_bound=gain_call,
                        gain_risk_bound=gain_risk,link_spectral_norm_bound=link_spectral_norm,
                        constants=dict(field_C_maximum=1.,field_R_maximum=1.,
                                       field_C_boundary_derivative=B1C,
                                       field_R_boundary_derivative=B1R))
        H/=2
    raise ArithmeticError('No representable sufficient window')


def main():
    p=Contract()
    fixtures=[(-.12,.3,.08),(-.08,.3,.08),(-.06,0.,.09),(-.1,-.3,.08)]
    records=[]
    for b0,velocity,horizon in fixtures:
        actual=evaluate(p,b0,velocity,horizon)
        differences=[]
        for step in (1e-3,1e-4,1e-5):
            plus=evaluate(p,b0,velocity+step,horizon)['value']
            minus=evaluate(p,b0,velocity-step,horizon)['value']
            fd=(plus-minus)/(2*step)
            error=np.abs(fd-actual['derivative'])
            differences.append(dict(step=step,finite_difference=fd.tolist(),absolute_error=error.tolist()))
        assert actual['mass_error']<1e-11
        assert max(differences[-1]['absolute_error'])<1e-8
        row={key:value.tolist() if isinstance(value,np.ndarray) else value
             for key,value in actual.items()}
        row.update(initial_boundary=b0,velocity=velocity,horizon=horizon,
                   perturbation='constant deterministic velocity direction w(t)=1, fixed b0',
                   finite_differences=differences,
                   frozen_law_derivative_error=np.abs(actual['law_score_term']).tolist(),
                   omitted_direct_field_error=np.abs(actual['direct_boundary_term']).tolist())
        records.append(row)
    certificates=[proof_window(p,math.log(2),math.log(2),2.),
                  proof_window(p,2.,2.,4.),proof_window(p,10.,10.,20.)]
    out=dict(schema='hcsn.continuum-first-window-sensitivity-check.v1',
             scope='Continuous killed-kernel integration and a constant-velocity derivative check; no grid, Torch, task training or beyond-delay claim',
             success=True,fixtures=records,proof_window_certificates=certificates,
             maximum_mass_error=max(row['mass_error'] for row in records),
             maximum_finest_fd_error=max(max(row['finite_differences'][-1]['absolute_error']) for row in records),
             image_series_domain_note='L=2, sigma=.25, H<.1, |beta|<=1.1; omitted image distances >=4L make the Gaussian tail far below floating precision even after drift tilt',
             source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    root=Path(__file__).parent
    dest=root/'ORACLE_RESULTS.json'
    if dest.exists():raise FileExistsError('Preserve prior results before rerunning')
    dest.write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps({key:out[key] for key in
        ('success','maximum_mass_error','maximum_finest_fd_error','proof_window_certificates')},indent=2))


if __name__=='__main__':main()
