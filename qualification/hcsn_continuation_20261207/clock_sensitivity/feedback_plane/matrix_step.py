"""Frozen state map with one explicit arbitrary recurrent-matrix tangent."""
from pathlib import Path
import sys
import numpy as np

HERE=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(HERE/'state_development'))
from recurrent_trace import observation,rate_tangent,propagate,tanh_coefficients,admission,paired_rate_function


def drive(params,x,value,tangent,direction):
    recurrent=params['recurrent']
    raw=x@params['input'].T+params['bias']+value@recurrent.T
    u=30*np.tanh(raw/30)
    du=(1-(u/30)**2)*(value@direction.T+tangent@recurrent.T)
    return u,du


def nonlinear_step(model, params, x, state, eligibility, direction):
    obs,dobs = observation(model,state),observation(model,eligibility)
    u,du = drive(params,x,obs,dobs,direction)
    if model.arm == 'tanh':
        half_alpha,alpha = tanh_coefficients(model.dt)
        proposal = np.tanh(u[...,None]/10*model.gain+model.threshold+.5*state)
        derivative = (1-proposal**2)*(du[...,None]/10*model.gain+.5*eligibility)
        half = (1-half_alpha)*state+half_alpha*proposal
        ehalf = (1-half_alpha)*eligibility+half_alpha*derivative
        mid,dmid = drive(params,x,observation(model,half),observation(model,ehalf),direction)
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
    mid,dmid = drive(params,x,obs,dobs,direction)
    up,down = paired_rate_function(model)(mid)
    dup,ddown = rate_tangent(model,mid,dmid)
    p,e,event,devent = propagate(active+.5*release,eactive+.5*drelease,
        up,down,dup,ddown,model.dt,limits['full_substeps'],3)
    return (np.concatenate((p+.5*release,age[...,1:],event[...,None]),axis=-1),
            np.concatenate((e+.5*drelease,eage[...,1:],devent[...,None]),axis=-1))


def linear_step(model,params,setup,x,state,eligibility,direction):
    feature,recurrent=model.features,setup['recurrent']
    external=x@params['input'].T+params['bias']
    observation=(state@feature).reshape(len(x),24)
    tangent=(eligibility@feature).reshape(len(x),24)
    drive=(external+observation@recurrent.T)/10
    derivative=(observation@direction.T+tangent@recurrent.T)/10
    proposal=drive[...,None]*model.gain+model.threshold+.5*state
    dproposal=derivative[...,None]*model.gain+.5*eligibility
    half=(1-setup['half_alpha'])*state+setup['half_alpha']*proposal
    ehalf=(1-setup['half_alpha'])*eligibility+setup['half_alpha']*dproposal
    observation=(half@feature).reshape(len(x),24)
    tangent=(ehalf@feature).reshape(len(x),24)
    drive=(external+observation@recurrent.T)/10
    derivative=(observation@direction.T+tangent@recurrent.T)/10
    proposal=drive[...,None]*model.gain+model.threshold+.5*half
    dproposal=derivative[...,None]*model.gain+.5*ehalf
    return ((1-setup['alpha'])*state+setup['alpha']*proposal,
        (1-setup['alpha'])*eligibility+setup['alpha']*dproposal)
