"""Prediction-only parameter publication and immutable protected memory reads."""
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from study_v2 import RIDGES,DIRECTIONAL,sha


def predict(feature,weights,center,scale):
    return ((feature-center)/scale)@weights[:-1]+weights[-1]


class MemoryGuard:
    def __init__(self,source):
        seal=json.loads((source/'HEAD_SEAL.json').read_text())
        if any(sha(source/name)!=digest for name,digest in seal.items()):
            raise ValueError('changed original development memory head')
        fitted=json.loads((source/'FIT.json').read_text())
        chosen=next(r for r in fitted['families'] if r['family']=='hold')['stable_index']
        archive=np.load(source/'heads.npz',allow_pickle=False)
        self.weights=archive['hold__weights'][chosen].copy()
        self.center=archive['hold__center'].copy()
        self.scale=archive['hold__scale'].copy()
        for value in (self.weights,self.center,self.scale):value.setflags(write=False)
        self.initial_digest=self.digest()
        self.publications=0
        self.prediction_weights=None
        self.source={'head_seal_sha256':sha(source/'HEAD_SEAL.json'),'head_file_sha256':sha(source/'heads.npz'),'selected_index':chosen}

    def digest(self):
        return hashlib.sha256(b''.join(v.tobytes() for v in (self.weights,self.center,self.scale))).hexdigest()

    def publish_prediction(self,candidate):
        if candidate.shape!=(29,2) or not np.isfinite(candidate).all():
            raise ValueError('two finite affine prediction heads of declared width required')
        # The actual least-squares learner publishes only this parameter block.
        # The slow block is outside its API. A checksum rejects unrelated writes;
        # this is ownership separation, not a full-model optimizer projection.
        if self.digest()!=self.initial_digest:
            raise ArithmeticError('protected memory bytes changed before publication')
        self.prediction_weights=candidate.copy()
        self.publications+=1
        if self.digest()!=self.initial_digest:
            raise ArithmeticError('prediction publication changed protected memory')
        return self.prediction_weights

    def memory_read(self,values,query):
        if values.shape!=(len(query),2) or not np.isfinite(values).all() or np.any(abs(values)>1+1e-14) or not np.isin(query,(-1.,1.)).all():
            raise ValueError('declared memory domain required')
        feature=np.column_stack((values,values*query[:,None],query))
        return predict(feature,self.weights,self.center,self.scale)

    def receipt(self):
        beta=self.weights[:-1]/self.scale
        gain=max(abs(beta[0]+q*beta[2])+abs(beta[1]+q*beta[3]) for q in (-1.,1.))
        unit=np.finfo(float).eps/2
        gamma=32*unit/(1-32*unit)
        magnitude=float(np.sum((1+abs(self.center))*abs(self.weights[:-1])/self.scale)+abs(self.weights[-1]))
        underflow=32*np.nextafter(0.,1.)*(1+float(np.sum(abs(self.weights[:-1])/self.scale)))
        rounding=float(np.nextafter(gamma*magnitude+underflow,np.inf))
        return {'source':self.source,'memory_sha256_before':self.initial_digest,
            'memory_sha256_after':self.digest(),'actual_prediction_publications':self.publications,
            'memory_parameter_scalars':6,'normalization_constants':10,
            'memory_value_linf_to_output_gain':float(gain),'per_read_fp64_absolute_bound':rounding,
            'same_query_perturbed_memory_output_bound':'gain * ||delta_values||_infinity + 2 * fp64_bound',
            'fast_state_enters_memory_api':False,'prediction_learner_can_write_memory_parameters':False,
            'assumptions':'|payload|<=1, q=+-1, finite FP64 intermediates, round-to-nearest without FTZ; bound evaluation is not interval arithmetic',
            'mechanism':'parameter ownership separation and checksum rejection; no general optimizer projection implemented',
            'scope':'actual readout learner isolation only; no global learner or feedback contraction proof'}


def fit(train,target,validation,validation_target,guard):
    began=time.perf_counter()
    if train.shape!=(6,256,28) or validation.shape!=(6,128,28):
        raise ValueError('six declared views, latent counts and 28 feature coordinates required')
    if target.shape!=(6,256,2) or validation_target.shape!=(6,128,2):
        raise ValueError('two dynamic target coordinates required')
    center,scale=train.reshape(-1,28).mean(0),train.reshape(-1,28).std(0)
    scale=np.where(scale==0,1.,scale)
    z=(train-center)/scale
    design=np.column_stack((z.reshape(-1,28),np.ones(6*256)))
    delta=np.concatenate(tuple(z[i]-z[i+3] for i in range(3)))
    mesh=np.column_stack((delta,np.zeros(len(delta))))
    penalty=np.diag(np.r_[np.ones(28),0.])
    y=target.reshape(-1,2)
    zero=np.mean(validation_target**2,axis=1)
    records,weights,outputs=[],[],[]
    for lam in RIDGES:
        for gamma in DIRECTIONAL:
            augmented=np.vstack((design/np.sqrt(len(y)),np.sqrt(lam)*penalty,np.sqrt(gamma/len(mesh))*mesh))
            rhs=np.vstack((y/np.sqrt(len(y)),np.zeros((29+len(mesh),2))))
            candidate=np.linalg.lstsq(augmented,rhs,rcond=None)[0]
            weight=guard.publish_prediction(candidate)
            pv=predict(validation,weight,center,scale)
            mse=np.mean((pv-validation_target)**2,axis=1)
            clock=float(np.max(np.mean((pv[:3]-pv[3:])**2,axis=1)))
            records.append({'lambda':lam,'gamma':gamma,'mse':mse.tolist(),
                'worst_nmse':float(np.max(mse/zero)),'clock_mse':clock,
                'raw_feature_weight_norm':np.linalg.norm(weight[:-1]/scale[:,None],axis=0).tolist()})
            weights.append(weight.copy());outputs.append(pv)
    ordinary=min((i for i,r in enumerate(records) if r['gamma']==0),key=lambda i:(records[i]['worst_nmse'],records[i]['lambda']))
    reference=np.asarray(records[ordinary]['mse'])
    admitted=[i for i,r in enumerate(records) if np.all(np.asarray(r['mse'])<=1.05*reference+1e-10)]
    stable=min(admitted,key=lambda i:(records[i]['clock_mse'],records[i]['worst_nmse'],records[i]['gamma'],records[i]['lambda']))
    guard.publish_prediction(weights[stable])
    return {'center':center,'scale':scale,'weights':np.asarray(weights),'validation_predictions':np.asarray(outputs),
        'records':records,'ordinary_index':ordinary,'stable_index':stable,'admitted_indices':admitted,
        'head_candidates':32,'right_hand_sides_per_candidate':2,'fitted_coefficients_per_candidate':58,
        'seconds':time.perf_counter()-began}
