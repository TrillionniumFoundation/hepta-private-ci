"""Two physical recurrent directions; complete response eligibility, no targets."""
from pathlib import Path
import sys
import time
import numpy as np

HERE=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(HERE));sys.path.insert(0,str(HERE/'state_learning'))
from trace import linear_setup,DT
from probe_mesh import promoted_model
from memory_probe import feedback_bound
from matrix_step import nonlinear_step,linear_step


def track(arm,params,raw,times,tables,manifest,basis,eta,axis):
    began=time.perf_counter();features,tangents,receipts=[],[],[]
    perturbation=np.tensordot(np.asarray(eta,float),basis,axes=1)
    direction=np.zeros((8,24)) if axis is None else basis[axis]
    if abs(np.linalg.norm(perturbation)-np.linalg.norm(eta))>1e-13:raise ArithmeticError('unequal actual matrix norm')
    for factor in (1,2):
        model=promoted_model('tanh' if arm=='ordinary_linear' else arm,DT/factor,tables,manifest)
        if model.initial(1).shape[1]!=8 or model.features.shape[1]!=3:raise ValueError('source cell boundary changed')
        setup=linear_setup(model,params) if arm=='ordinary_linear' else None
        base=setup['recurrent'] if setup else params['recurrent'];actual=base+perturbation
        effective={**params,'recurrent':actual}
        if setup:
            setup={**setup,'recurrent':actual};effective['bias']=np.zeros_like(params['bias'])
            model.threshold=np.zeros_like(model.threshold)
            mapping=np.einsum('kpr,jr->kpj',actual.reshape(8,8,3),model.features)
            proposal_gain=.5+float(abs(model.gain).max())/10*float(abs(mapping).sum(axis=(1,2)).max())
            if proposal_gain>.875:raise ArithmeticError('ordinary linear proposal bound violated')
        signal=np.repeat(raw[:,:round(max(times)/DT)],factor,axis=1).copy()
        signal[:,:,0]*=signal[:,:,1];signal[:,:,2]*=signal[:,:,3]
        if setup:signal[:,:,[1,3]]=0.
        state=model.initial(len(signal))
        if setup:state=np.zeros_like(state)
        tangent=np.zeros_like(state);checkpoints={round(at/model.dt) for at in times}
        mass=tangent_mass=maximum=0.;minimum=0.
        for i in range(signal.shape[1]):
            if setup:state,tangent=linear_step(model,effective,setup,signal[:,i],state,tangent,direction)
            else:state,tangent=nonlinear_step(model,effective,signal[:,i],state,tangent,direction)
            if not np.isfinite(state).all() or not np.isfinite(tangent).all():raise ArithmeticError('nonfinite state or tangent')
            minimum=min(minimum,float(state.min()));maximum=max(maximum,float(abs(tangent).max()))
            if arm=='hcsn':
                mass=max(mass,float(abs(state.sum(-1)-1).max()));tangent_mass=max(tangent_mass,float(abs(tangent.sum(-1)).max()))
                if minimum < -1e-13 or mass>1e-11 or tangent_mass>1e-10:raise ArithmeticError('probability/tangent admission failed')
            if i+1 in checkpoints:
                features.append((state@model.features).reshape(len(signal),24).copy())
                tangents.append((tangent@model.features).reshape(len(signal),24).copy())
        receipt={'dt':model.dt,'steps':len(signal[0]),'state_scalars':state.shape[1]*state.shape[2],
            'mass_error':mass,'tangent_mass_error':tangent_mass,'minimum_state':minimum,'maximum_tangent':maximum,
            'effective_recurrent_frobenius':float(np.linalg.norm(actual)),'effective_perturbation_frobenius':float(np.linalg.norm(perturbation))}
        if setup:receipt.update(fixed_base_normalization=setup['scale'],proposal_state_linf_bound=proposal_gain)
        if arm=='hcsn':receipt['feedback_bound']=feedback_bound(model,actual,len(signal[0]))
        receipts.append(receipt)
    return {'features':np.asarray(features),'eligibility':np.asarray(tangents),'receipts':receipts,
        'seconds':time.perf_counter()-began,'eta':list(eta),'derivative_axis':axis,'target_accessed':False}


def response(arm,params,raw,shared,times,tables,manifest,basis,eta=(0.,0.),axis=0):
    if np.any(raw[:,:,4]!=0):raise ValueError('queries must be read-only')
    a=track(arm,params,raw,times,tables,manifest,basis,eta,axis)
    feature,tangent=a.pop('features'),a.pop('eligibility')
    calls=[{'role':'single' if arm=='ordinary_linear' else 'real',**a}]
    if arm!='ordinary_linear':
        null=raw.copy();null[:,:,[0,2]]=0.
        b=track(arm,params,null,times,tables,manifest,basis,eta,axis)
        feature-=b.pop('features');tangent-=b.pop('eligibility')
        calls.append({'role':'matched',**b})
    return {'features':np.concatenate((feature,shared[:,:,:2]),axis=-1),
        'eligibility':np.concatenate((tangent,np.zeros_like(shared[:,:,:2])),axis=-1),'calls':calls}
