"""One fixed recurrent direction, checkpoint eligibility, and no target access."""
from pathlib import Path
import sys
import time

import numpy as np

HERE=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(HERE))
sys.path.insert(0,str(HERE/'state_development'))
from recurrent_trace import step as probability_or_tanh_step
from probe_mesh import promoted_model
from memory_probe import feedback_bound

ARMS=('hcsn','tanh','ordinary_linear')
SEEDS=(860201,860203)
TIMES=(.8,1.4,2.)
DT=.025
THETA_BOUNDS=(.5,1.5)


def linear_setup(model,params):
    feature=np.asarray(model.features,dtype=float)
    recurrent=np.asarray(params['recurrent'],dtype=float)
    mapping=np.einsum('kpr,jr->kpj',recurrent.reshape(8,8,3),feature)
    raw_bound=float(abs(model.gain).max())/10*float(abs(mapping).sum(axis=(1,2)).max())
    scale=min(1.,.25/max(raw_bound,1e-300))
    tau=np.geomspace(.05,2.,28)
    return {'recurrent':scale*recurrent,'scale':scale,'raw_bound':raw_bound,
        'half_alpha':-np.expm1(-.5*model.dt/tau),'alpha':-np.expm1(-model.dt/tau)}


def linear_step(model,params,setup,x,state,eligibility,theta,dtheta):
    feature,recurrent=model.features,setup['recurrent']
    external=x@params['input'].T+params['bias']
    observation=(state@feature).reshape(len(x),24)
    tangent=(eligibility@feature).reshape(len(x),24)
    drive=(external+theta*(observation@recurrent.T))/10
    derivative=(dtheta*(observation@recurrent.T)+theta*(tangent@recurrent.T))/10
    proposal=drive[...,None]*model.gain+model.threshold+.5*state
    dproposal=derivative[...,None]*model.gain+.5*eligibility
    half=(1-setup['half_alpha'])*state+setup['half_alpha']*proposal
    ehalf=(1-setup['half_alpha'])*eligibility+setup['half_alpha']*dproposal
    observation=(half@feature).reshape(len(x),24)
    tangent=(ehalf@feature).reshape(len(x),24)
    drive=(external+theta*(observation@recurrent.T))/10
    derivative=(dtheta*(observation@recurrent.T)+theta*(tangent@recurrent.T))/10
    proposal=drive[...,None]*model.gain+model.threshold+.5*half
    dproposal=derivative[...,None]*model.gain+.5*ehalf
    return ((1-setup['alpha'])*state+setup['alpha']*proposal,
        (1-setup['alpha'])*eligibility+setup['alpha']*dproposal)


def encode(arm,params,raw,times,tables,manifest,theta=1.,dtheta=1.):
    if arm not in ARMS or not THETA_BOUNDS[0]<=theta<=THETA_BOUNDS[1]:
        raise ValueError('declared arm and projected recurrent interval required')
    if not np.isfinite(dtheta) or np.any(raw[:,:,4]!=0):
        raise ValueError('finite parameter tangent and read-only queries required')
    started=time.perf_counter();features,tangents,receipts=[],[],[]
    for factor in (1,2):
        dt=DT/factor
        model=promoted_model('tanh' if arm=='ordinary_linear' else arm,dt,tables,manifest)
        signal=np.repeat(raw[:,:round(max(times)/DT)],factor,axis=1).copy()
        signal[:,:,0]*=signal[:,:,1];signal[:,:,2]*=signal[:,:,3]
        checkpoints={round(at/dt) for at in times}
        state=model.initial(len(signal));eligibility=np.zeros_like(state)
        setup=linear_setup(model,params) if arm=='ordinary_linear' else None
        max_mass,max_tangent_mass,max_eligibility,minimum,maximum=0.,0.,0.,0.,0.
        for t in range(signal.shape[1]):
            if arm=='ordinary_linear':
                state,eligibility=linear_step(model,params,setup,signal[:,t],state,eligibility,theta,dtheta)
            else:
                state,eligibility=probability_or_tanh_step(model,params,signal[:,t],state,eligibility,theta,dtheta)
            if not np.isfinite(state).all() or not np.isfinite(eligibility).all():
                raise ArithmeticError('nonfinite state or eligibility')
            minimum=min(minimum,float(state.min()));maximum=max(maximum,float(abs(state).max()))
            max_eligibility=max(max_eligibility,float(abs(eligibility).sum(axis=(1,2)).max()))
            if arm=='hcsn':
                max_mass=max(max_mass,float(abs(state.sum(-1)-1).max()))
                max_tangent_mass=max(max_tangent_mass,float(abs(eligibility.sum(-1)).max()))
                if state.min() < -1e-13 or max_mass>1e-11:
                    raise ArithmeticError('unchanged probability-domain admission failed')
            if t+1 in checkpoints:
                features.append((state@model.features).reshape(len(signal),24).copy())
                tangents.append((eligibility@model.features).reshape(len(signal),24).copy())
        receipt={'dt':dt,'steps':signal.shape[1],'state_scalars':8*model.state_size,
            'minimum_state':minimum,'maximum_absolute_state':maximum,'mass_error':max_mass,
            'eligibility_mass_error':max_tangent_mass,'maximum_parameter_eligibility_l1':max_eligibility}
        if arm=='ordinary_linear':
            receipt.update(fixed_recurrent_normalization=setup['scale'],
                proposal_state_linf_bound=.5+theta*setup['raw_bound']*setup['scale'],
                interval_proposal_state_linf_bound=.5+THETA_BOUNDS[1]*setup['raw_bound']*setup['scale'])
        elif arm=='hcsn':
            receipt['feedback_bound']=feedback_bound(model,theta*params['recurrent'],signal.shape[1])
            receipt['interval_feedback_bound']=feedback_bound(model,THETA_BOUNDS[1]*params['recurrent'],signal.shape[1])
        receipts.append(receipt)
    return {'features':np.asarray(features),'feature_tangent':np.asarray(tangents),
        'receipts':receipts,'seconds':time.perf_counter()-started,'theta':theta,
        'parameter_free_directions':1,'target_accessed':False,'time_backward_tape':False,
        'checkpoint_count':2*len(times),'trajectories':len(raw)}
