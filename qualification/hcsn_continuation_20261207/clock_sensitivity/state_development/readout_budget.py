"""The same 8 x 4 ridge/mesh budget, admitting explicitly declared feature widths."""
import numpy as np

from directional_head import predict
from study_v2 import RIDGES,DIRECTIONAL


def fit(train,target,validation,validation_target):
    if train.shape[:2]!=(6,256) or validation.shape[:2]!=(6,128):
        raise ValueError('original latent counts and six views required')
    width=train.shape[-1]
    if validation.shape[-1]!=width or target.shape!=(6,256) or validation_target.shape!=(6,128):
        raise ValueError('declared feature widths and targets disagree')
    if any(not np.isfinite(v).all() for v in (train,target,validation,validation_target)):
        raise ArithmeticError('nonfinite readout inputs')
    x,y=train.reshape(-1,width),target.reshape(-1)
    center,scale=x.mean(0),x.std(0)
    scale=np.where(scale==0,1.,scale)
    z=(train-center)/scale
    design=np.column_stack((z.reshape(-1,width),np.ones(len(y))))
    delta=np.concatenate((z[0]-z[4],z[4]-z[5]),axis=0)
    mesh=np.column_stack((delta,np.zeros(len(delta))))
    penalty=np.diag(np.r_[np.ones(width),0.])
    zero=np.mean(validation_target**2,axis=1)
    records,weights,predictions=[],[],[]
    for lam in RIDGES:
        for gamma in DIRECTIONAL:
            augmented=np.vstack((design/np.sqrt(len(y)),np.sqrt(lam)*penalty,np.sqrt(gamma/len(mesh))*mesh))
            rhs=np.r_[y/np.sqrt(len(y)),np.zeros(width+1+len(mesh))]
            w=np.linalg.lstsq(augmented,rhs,rcond=None)[0]
            pv=predict(validation,w,center,scale)
            mse=np.mean((pv-validation_target)**2,axis=1)
            clock=max(np.mean((pv[0]-pv[4])**2),np.mean((pv[4]-pv[5])**2))
            records.append({'lambda':lam,'gamma':gamma,'validation_mse':mse.tolist(),
                'worst_nmse':float(max(mse/zero)),'validation_clock_mse':float(clock)})
            weights.append(w)
            predictions.append(pv)
    ordinary=min((i for i,r in enumerate(records) if r['gamma']==0),key=lambda i:(records[i]['worst_nmse'],records[i]['lambda']))
    admitted=[i for i,r in enumerate(records) if np.all(np.asarray(r['validation_mse'])<=1.05*np.asarray(records[ordinary]['validation_mse'])+1e-10)]
    stable=min(admitted,key=lambda i:(records[i]['validation_clock_mse'],records[i]['worst_nmse'],records[i]['gamma'],records[i]['lambda']))
    return {'center':center,'scale':scale,'weights':np.asarray(weights),
        'validation_predictions':np.asarray(predictions),'records':records,
        'ordinary_index':ordinary,'stable_index':stable,'head_fits':len(records),'feature_width':width}


def gap_probe(train,target,validation,validation_target):
    """Eight fits per gap, four gaps = 32 fits per arm; a diagnostic decoder."""
    center,scale=train.mean(0),train.std(0)
    scale=np.where(scale==0,1.,scale)
    design=np.column_stack(((train-center)/scale,np.ones(len(train))))
    width=train.shape[-1]
    penalty=np.diag(np.r_[np.ones(width),0.])
    rows,weights,predictions=[],[],[]
    for lam in RIDGES:
        augmented=np.vstack((design/np.sqrt(len(train)),np.sqrt(lam)*penalty))
        w=np.linalg.lstsq(augmented,np.r_[target/np.sqrt(len(train)),np.zeros(width+1)],rcond=None)[0]
        pv=predict(validation,w,center,scale)
        rows.append({'lambda':lam,'validation_mse':float(np.mean((pv-validation_target)**2))})
        weights.append(w)
        predictions.append(pv)
    selected=min(range(len(rows)),key=lambda i:(rows[i]['validation_mse'],rows[i]['lambda']))
    return {'center':center,'scale':scale,'weights':np.asarray(weights),'predictions':np.asarray(predictions),
        'records':rows,'selected_index':selected,'head_fits':8,'selection_population_is_exposed':True,
        'deployable_single_decoder':False}
