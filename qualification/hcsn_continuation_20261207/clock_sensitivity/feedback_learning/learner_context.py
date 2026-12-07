"""Audited model context for finite self/cross feedback updates."""
from pathlib import Path
import sys
import time
import numpy as np

HERE=Path(__file__).resolve().parent.parent
for folder in (HERE,HERE/'state_learning',HERE/'dynamic_development',HERE/'response_alignment',HERE/'feedback_plane'):
    sys.path.insert(0,str(folder))
from trace import ARMS,SEEDS,TIMES,linear_setup
from verify_trace import assets
from probe_mesh import promoted_model
from response_alignment.train import verified
from prediction_head import MemoryGuard
from feature_contract import augmented,score
from forward import response
from basis import directions,cone
from geometry import profile,losses,LABELS

EPSILON=1e-4
STEPS=(.05,.025,.0125)
RADIUS=.2
ITERATIONS=4


def protected(guard):
    if guard.digest()!=guard.initial_digest:raise ArithmeticError('slow owner changed')


def publish(guard,weight):
    protected(guard);padded=np.vstack((weight,np.zeros((3,4))))
    guard.publish_prediction(padded[:,:2]);guard.publish_prediction(padded[:,2:]);protected(guard)


class Context:
    def __init__(self,seed,arm,data,heads,guard,arrays):
        self.seed,self.arm,self.data,self.guard,self.arrays=seed,arm,data,guard,arrays
        self.params,self.tables,self.manifest=assets(seed);self.key=f'{seed}__{arm}'
        base=self.params['recurrent']
        if arm=='ordinary_linear':base=linear_setup(promoted_model('tanh',.025,self.tables,self.manifest),self.params)['recurrent']
        self.basis,self.basis_record=directions(base)
        self.scale,self.output_scale,self.metric,self.original=(heads[self.key+'__'+n] for n in ('scale','output_scale','metric','aligned_weights'))
        self.targets={phase:value[2] for phase,value in data.items()}
        self.calls,self.fits=[],[];self.derivative_seconds=0.;self.derivatives=0

    def admission(self,eta):
        result={'perturbation_frobenius':float(np.linalg.norm(eta)),'radius_pass':bool(np.linalg.norm(eta)<=RADIUS+1e-14)}
        if self.arm=='ordinary_linear':
            model=promoted_model('tanh',.025,self.tables,self.manifest)
            base=linear_setup(model,self.params)['recurrent'];actual=base+np.tensordot(eta,self.basis,axes=1)
            mapping=np.einsum('kpr,jr->kpj',actual.reshape(8,8,3),model.features)
            gain=.5+float(abs(model.gain).max())/10*float(abs(mapping).sum(axis=(1,2)).max())
            result.update(proposal_state_linf_bound=gain,proposal_pass=gain<=.875)
        else:result['proposal_pass']=True
        return result

    def encode(self,eta,axis,tag):
        features,eligibility={},{}
        for phase,(raw,shared,_) in self.data.items():
            protected(self.guard)
            value=response(self.arm,self.params,raw,shared,TIMES,self.tables,self.manifest,self.basis,eta,axis)
            features[phase]=value.pop('features');eligibility[phase]=value.pop('eligibility')
            self.calls.append({'phase':phase,'tag':tag,'axis':axis,**value})
            self.arrays[f'{self.key}__{tag}__{phase}_feature']=features[phase]
            if axis is not None:self.arrays[f'{self.key}__{tag}__{phase}_eligibility']=eligibility[phase]
            protected(self.guard)
        return features,eligibility

    def fit(self,features,eta,tag):
        protected(self.guard);began=time.perf_counter()
        a,b=augmented(features['train'],self.targets['train'],self.scale,self.output_scale,self.metric)
        weight=np.linalg.lstsq(a,b,rcond=None)[0];stationarity=float(abs(a.T@(a@weight-b)).max())
        condition=float(np.linalg.cond(a))
        if stationarity>1e-9:raise ArithmeticError('full head fit stationarity failed')
        publish(self.guard,weight)
        self.fits.append({'tag':tag,'eta':np.asarray(eta).tolist(),'seconds':time.perf_counter()-began,
            'stationarity':stationarity,'condition':condition})
        self.arrays[f'{self.key}__{tag}__weight']=weight
        return weight

    def evaluate(self,features,weight):
        values=losses(features,self.targets,weight,self.scale,self.output_scale,self.metric)
        scores={}
        for phase,feature in features.items():
            result=score(feature,self.targets[phase],weight,self.scale,self.output_scale);result.pop('prediction')
            scores[phase]={n:v.tolist() for n,v in result.items()}
        return values,scores

    def derivative(self,features,eligibilities,weight):
        began=time.perf_counter()
        result=profile(features,eligibilities,self.targets,weight,self.scale,self.output_scale,self.metric)
        self.derivative_seconds+=time.perf_counter()-began;self.derivatives+=1;protected(self.guard)
        return result


def retention(scores,baseline):
    ratios=[];mesh=[];passed=True
    for phase in ('train','validation'):
        mse=np.asarray(scores[phase]['mse']);old=np.asarray(baseline[phase]['mse'])
        floor=128*np.finfo(float).eps*np.maximum(1,abs(old))
        passed=passed and bool(np.all(mse<=1.05*old+floor))
        ratios.append(float(np.max(mse/np.maximum(old,1e-300))))
        mesh.append(float(np.max(scores[phase]['mesh_nmse'])))
    return {'all_original_views_pass':passed,'maximum_view_ratio':max(ratios),
        'maximum_mesh_nmse':max(mesh),'mesh_pass':max(mesh)<=1e-4}
