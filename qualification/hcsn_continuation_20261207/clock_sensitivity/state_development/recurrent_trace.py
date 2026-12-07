"""Target-free forward sensitivity of the frozen clock map for R(theta)=theta*R0.

This is one scalar direction in recurrent-parameter space, not full R learning.
No backward time tape, target, loss, reward or verifier is accepted here.
"""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cayley import tanh_coefficients
from operators import reference
from positive_paired import paired_rate_function
from positive_taylor import admission


def observation(model, state):
    return (state @ model.features).reshape(len(state), -1)


def drive(params, x, value, tangent, theta, dtheta):
    recurrent = params['recurrent']
    raw = x @ params['input'].T + params['bias'] + theta*(value @ recurrent.T)
    u = 30*np.tanh(raw/30)
    du = (1-(u/30)**2)*(dtheta*(value @ recurrent.T) + theta*(tangent @ recurrent.T))
    return u, du


def rate_tangent(model, u, du):
    dx, diffusion, top = model.geo['dx'], reference.DIFFUSION, reference.TOP
    pe = (reference.REFERENCE-diffusion/top*u[...,None]-model.geo['force'])*dx/diffusion
    magnitude = abs(pe)
    prime = np.empty_like(pe)
    small = magnitude < 1e-3
    z = magnitude[small]
    prime[small] = -.5+z/6-z**3/180+z**5/5040
    z = magnitude[~small]
    # Equivalent positive-tail derivative avoids exp(z) overflow and cancellation.
    decay, denominator = np.exp(-z), -np.expm1(-z)
    prime[~small] = decay*(1-z-decay)/(denominator*denominator)
    positive_prime = np.where(pe >= 0, prime, -1-prime)
    negative_prime = -1-positive_prime
    factor = diffusion/(dx*top)
    dup = factor*negative_prime*du[...,None]
    ddown = -factor*positive_prime*du[...,None]
    dup[..., -1] = 0
    return dup, ddown


def transition(p, e, up, down, dup, ddown, delta):
    stay, dstay = 1-delta*(up+down), -delta*(dup+ddown)
    if not np.isfinite(stay).all() or stay.min() < 0:
        raise ArithmeticError('unchanged global positivity admission failed')
    value = stay*p
    value[...,1:] += delta*up[...,:-1]*p[...,:-1]
    value[...,:-1] += delta*down[...,1:]*p[...,1:]
    tangent = stay*e+dstay*p
    tangent[...,1:] += delta*(up[...,:-1]*e[...,:-1]+dup[...,:-1]*p[...,:-1])
    tangent[...,:-1] += delta*(down[...,1:]*e[...,1:]+ddown[...,1:]*p[...,1:])
    event = delta*down[...,0]*p[...,0]
    devent = delta*(down[...,0]*e[...,0]+ddown[...,0]*p[...,0])
    return value, tangent, event, devent


def propagate(p, e, up, down, dup, ddown, duration, count, order):
    absorbed, dabsorbed = np.zeros(p.shape[:-1]), np.zeros(p.shape[:-1])
    for _ in range(count):
        p1,e1,a1,b1 = transition(p,e,up,down,dup,ddown,duration/count)
        if order == 1:
            p,e = p1,e1
            absorbed += a1
            dabsorbed += b1
            continue
        if order != 3:
            raise ValueError('only the frozen Euler/cubic stages are implemented')
        p2,e2,a2,b2 = transition(p1,e1,up,down,dup,ddown,duration/count)
        p3,e3,a3,b3 = transition(p2,e2,up,down,dup,ddown,duration/count)
        p,e = (2*p+3*p1+p3)/6,(2*e+3*e1+e3)/6
        absorbed += (3*a1+(a1+a2+a3))/6
        dabsorbed += (3*b1+(b1+b2+b3))/6
    return p,e,absorbed,dabsorbed


def step(model, params, x, state, eligibility, theta, dtheta):
    obs,dobs = observation(model,state),observation(model,eligibility)
    u,du = drive(params,x,obs,dobs,theta,dtheta)
    if model.arm == 'tanh':
        half_alpha,alpha = tanh_coefficients(model.dt)
        proposal = np.tanh(u[...,None]/10*model.gain+model.threshold+.5*state)
        derivative = (1-proposal**2)*(du[...,None]/10*model.gain+.5*eligibility)
        half = (1-half_alpha)*state+half_alpha*proposal
        ehalf = (1-half_alpha)*eligibility+half_alpha*derivative
        mid,dmid = drive(params,x,observation(model,half),observation(model,ehalf),theta,dtheta)
        proposal = np.tanh(mid[...,None]/10*model.gain+model.threshold+.5*half)
        derivative = (1-proposal**2)*(dmid[...,None]/10*model.gain+.5*ehalf)
        return (1-alpha)*state+alpha*proposal,(1-alpha)*eligibility+alpha*derivative
    limits = admission(model,full_order=3,half_order=1)
    active,age = state[...,:26],state[...,26:]
    eactive,eage = eligibility[...,:26],eligibility[...,26:]
    release,drelease = age[...,0,None]*model.geo['reset'],eage[...,0,None]*model.geo['reset']
    up,down = paired_rate_function(model)(u)
    dup,ddown = rate_tangent(model,u,du)
    half,ehalf,event,devent = propagate(active+.25*release,eactive+.25*drelease,
        up,down,dup,ddown,.5*model.dt,limits['half_substeps'],1)
    half += .25*release
    ehalf += .25*drelease
    refractory = age.sum(-1)-.5*age[...,0]+event
    erefractory = eage.sum(-1)-.5*eage[...,0]+devent
    obs = (half @ model.features[:26]+refractory[...,None]*model.features[26]).reshape(len(state),-1)
    dobs = (ehalf @ model.features[:26]+erefractory[...,None]*model.features[26]).reshape(len(state),-1)
    mid,dmid = drive(params,x,obs,dobs,theta,dtheta)
    up,down = paired_rate_function(model)(mid)
    dup,ddown = rate_tangent(model,mid,dmid)
    p,e,event,devent = propagate(active+.5*release,eactive+.5*drelease,
        up,down,dup,ddown,model.dt,limits['full_substeps'],3)
    return (np.concatenate((p+.5*release,age[...,1:],event[...,None]),axis=-1),
            np.concatenate((e+.5*drelease,eage[...,1:],devent[...,None]),axis=-1))


def forward(model, params, x, theta=1., state=None, eligibility=None, dtheta=1.):
    if not np.isfinite(theta) or not np.isfinite(dtheta):
        raise ValueError('finite declared recurrent direction required')
    state = model.initial(len(x)) if state is None else state.copy()
    eligibility = np.zeros_like(state) if eligibility is None else eligibility.copy()
    maximum_mass_error, maximum_tangent_mass = 0.,0.
    for t in range(x.shape[1]):
        state,eligibility = step(model,params,x[:,t],state,eligibility,theta,dtheta)
        if model.arm != 'tanh':
            maximum_mass_error = max(maximum_mass_error,float(abs(state.sum(-1)-1).max()))
            maximum_tangent_mass = max(maximum_tangent_mass,float(abs(eligibility.sum(-1)).max()))
            if state.min() < -1e-13:
                raise ArithmeticError('state left the unchanged probability domain')
    if not np.isfinite(state).all() or not np.isfinite(eligibility).all():
        raise ArithmeticError('nonfinite state or target-free eligibility')
    return {'state':state,'eligibility':eligibility,'features':observation(model,state),
            'feature_tangent':observation(model,eligibility),'mass_error':maximum_mass_error,
            'tangent_mass_error':maximum_tangent_mass,'theta':float(theta),
            'parameters_per_direction':1,'time_tape_retained':False,'targets_accessed':False}
