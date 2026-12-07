"""The exact affine difference recurrence, preserving zero-eligibility overhead."""
from pathlib import Path
import sys
import time
import numpy as np

HERE=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(HERE));sys.path.insert(0,str(HERE/'state_learning'))
from trace import DT,linear_setup,linear_step
from probe_mesh import promoted_model


def encode_response(params,raw,times,tables,manifest):
    if np.any(raw[:,:,4]!=0):raise ValueError('query must remain read-only')
    started=time.perf_counter();features,receipts=[],[]
    for factor in (1,2):
        model=promoted_model('tanh',DT/factor,tables,manifest)
        setup=linear_setup(model,params)
        zero_params={**params,'bias':np.zeros_like(params['bias'])}
        model.threshold=np.zeros_like(model.threshold)
        signal=np.repeat(raw[:,:round(max(times)/DT)],factor,axis=1).copy()
        signal[:,:,0]*=signal[:,:,1];signal[:,:,2]*=signal[:,:,3]
        signal[:,:,[1,3]]=0.
        state=np.zeros_like(model.initial(len(signal)));eligibility=np.zeros_like(state)
        checkpoints={round(at/model.dt) for at in times}
        minimum=maximum=max_eligibility=0.
        for t in range(signal.shape[1]):
            state,eligibility=linear_step(model,zero_params,setup,signal[:,t],state,eligibility,1.,0.)
            if not np.isfinite(state).all() or not np.isfinite(eligibility).all():raise ArithmeticError('invalid response trace')
            minimum=min(minimum,float(state.min()));maximum=max(maximum,float(abs(state).max()))
            max_eligibility=max(max_eligibility,float(abs(eligibility).sum(axis=(1,2)).max()))
            if t+1 in checkpoints:features.append((state@model.features).reshape(len(signal),24).copy())
        if max_eligibility!=0.:raise ArithmeticError('nonzero frozen-parameter eligibility')
        receipts.append({'dt':model.dt,'steps':len(signal[0]),'fast_state_scalars':state.shape[1]*state.shape[2],
            'zero_tangent_workspace_scalars':eligibility.shape[1]*eligibility.shape[2],
            'fixed_recurrent_normalization':setup['scale'],'maximum_absolute_state':maximum,
            'minimum_state':minimum,'maximum_eligibility_l1':max_eligibility})
    return {'features':np.asarray(features),'seconds':time.perf_counter()-started,'receipts':receipts,
        'target_accessed':False,'state_or_head_updates':0}
