"""Response forward eligibility has no target, reward, loss or credit argument."""
from pathlib import Path
import sys
import time
import numpy as np

HERE=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(HERE));sys.path.insert(0,str(HERE/'state_learning'))
from trace import encode,linear_setup,linear_step,DT
from probe_mesh import promoted_model


def linear(params,raw,times,tables,manifest,theta,dtheta):
    started=time.perf_counter();features,tangents=[],[]
    for factor in (1,2):
        model=promoted_model('tanh',DT/factor,tables,manifest);setup=linear_setup(model,params)
        params_zero={**params,'bias':np.zeros_like(params['bias'])};model.threshold=np.zeros_like(model.threshold)
        signal=np.repeat(raw[:,:round(max(times)/DT)],factor,axis=1).copy()
        signal[:,:,0]*=signal[:,:,1];signal[:,:,2]*=signal[:,:,3];signal[:,:,[1,3]]=0.
        state=np.zeros_like(model.initial(len(signal)));eligibility=np.zeros_like(state)
        checkpoints={round(at/model.dt) for at in times}
        for t in range(signal.shape[1]):
            state,eligibility=linear_step(model,params_zero,setup,signal[:,t],state,eligibility,theta,dtheta)
            if not np.isfinite(state).all() or not np.isfinite(eligibility).all():raise ArithmeticError('nonfinite linear response')
            if t+1 in checkpoints:
                features.append((state@model.features).reshape(len(signal),24).copy())
                tangents.append((eligibility@model.features).reshape(len(signal),24).copy())
    return {'features':np.asarray(features),'feature_tangent':np.asarray(tangents),
        'seconds':time.perf_counter()-started,'target_accessed':False}


def response(arm,params,raw,shared,times,tables,manifest,theta=1.,dtheta=1.):
    if not .5<=theta<=1.5 or np.any(raw[:,:,4]!=0):raise ValueError('invalid parameter or mutating query')
    if arm=='ordinary_linear':
        result=linear(params,raw,times,tables,manifest,theta,dtheta)
        feature,tangent=result.pop('features'),result.pop('feature_tangent')
        calls=[{'role':'single',**result}]
    else:
        null=raw.copy();null[:,:,[0,2]]=0.
        a=encode(arm,params,raw,times,tables,manifest,theta=theta,dtheta=dtheta)
        b=encode(arm,params,null,times,tables,manifest,theta=theta,dtheta=dtheta)
        feature=a.pop('features')-b.pop('features')
        tangent=a.pop('feature_tangent')-b.pop('feature_tangent')
        calls=[{'role':'real',**a},{'role':'matched',**b}]
    return {'features':np.concatenate((feature,shared[:,:,:2]),axis=-1),
        'eligibility':np.concatenate((tangent,np.zeros_like(shared[:,:,:2])),axis=-1),'calls':calls}
