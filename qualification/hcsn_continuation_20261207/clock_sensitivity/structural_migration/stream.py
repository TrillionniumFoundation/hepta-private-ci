"""Execute actual 8/9-population maps; no folding inside the forward kernel."""
from pathlib import Path
import sys
import time
from types import SimpleNamespace
import numpy as np

HERE=Path(__file__).resolve().parent.parent
for folder in (HERE,HERE/'cold_dynamics',HERE/'feedback_plane',HERE/'state_development'):
    sys.path.insert(0,str(folder))
from engine import Engine as FrozenEngine
from matrix_step import nonlinear_step
from recurrent_trace import tanh_coefficients
from operators import reference
from codec import array_record,digest
from transform import admit_tied,domain


def linear_step(model,params,setup,x,state,eligibility,direction):
    feature,recurrent=model.features,setup['recurrent']
    external=x@params['input'].T+params['bias']
    observation=(state@feature).reshape(len(x),-1)
    tangent=(eligibility@feature).reshape(len(x),-1)
    drive=(external+observation@recurrent.T)/10
    derivative=(observation@direction.T+tangent@recurrent.T)/10
    proposal=drive[...,None]*model.gain+model.threshold+.5*state
    dproposal=derivative[...,None]*model.gain+.5*eligibility
    half=(1-setup['half_alpha'])*state+setup['half_alpha']*proposal
    ehalf=(1-setup['half_alpha'])*eligibility+setup['half_alpha']*dproposal
    observation=(half@feature).reshape(len(x),-1)
    tangent=(ehalf@feature).reshape(len(x),-1)
    drive=(external+observation@recurrent.T)/10
    derivative=(observation@direction.T+tangent@recurrent.T)/10
    proposal=drive[...,None]*model.gain+model.threshold+.5*half
    dproposal=derivative[...,None]*model.gain+.5*ehalf
    return ((1-setup['alpha'])*state+setup['alpha']*proposal,
        (1-setup['alpha'])*eligibility+setup['alpha']*dproposal)


class Engine(FrozenEngine):
    def __init__(self,meta,values):
        self.meta=dict(meta);self.backend=meta['backend'];self.tick=meta['tick'];self.n=meta['populations']
        self.a={n:v.copy() for n,v in values.items()};self.steps=0;self.kernel_calls=0;self.kernel_attempts=0;self.kernel_seconds=0.
        if self.n not in (8,9):raise ValueError('undeclared_population_count')
        domain(meta,self.a)
        if self.n==9:admit_tied(meta,self.a)
        for name,value in self.a.items():
            if not name.startswith(('fast.','eligibility.','slow.')):value.setflags(write=False)
        self.static_digest=self.parameter_digest()
        self.model=SimpleNamespace(arm='tanh' if self.backend=='ordinary_linear' else 'hcsn',dt=meta['dt'],
            dtype=np.dtype(np.float64),t=np.float64,state_size=meta['state_size'],delay=round(.05/meta['dt']),
            geo={n[4:]:v for n,v in self.a.items() if n.startswith('geo.')})
        for name in ('features','gain','threshold'):
            if 'model.'+name in self.a:setattr(self.model,name,self.a['model.'+name])
        self.params={name:self.a['params.'+name] for name in ('input','bias','recurrent')}
        reconstructed=self.a['params.base_recurrent']+np.tensordot(self.a['params.eta'],self.a['params.basis'],axes=1)
        if not np.array_equal(reconstructed,self.params['recurrent']):raise ValueError('learned_matrix_reconstruction')
        constants=np.asarray((reference.TOP,reference.DIFFUSION,reference.REFERENCE,reference.REFRACTORY))
        if not np.array_equal(constants,self.a['physics.constants']):raise ValueError('physics_constant_identity')
        self.setup=None
        if self.backend=='ordinary_linear':
            half,full=tanh_coefficients(self.model.dt)
            if not np.array_equal(half,self.a['clock.half_alpha']) or not np.array_equal(full,self.a['clock.alpha']):
                raise ValueError('deterministic_clock_coefficients_changed')
            self.setup={'recurrent':self.params['recurrent'],'half_alpha':half,'alpha':full}
            mapping=np.einsum('kpr,jr->kpj',self.params['recurrent'].reshape(self.n,self.n,3),self.model.features)
            gain=.5+float(abs(self.model.gain).max())/10*float(abs(mapping).sum(axis=(1,2)).max())
            if gain>.875:raise ValueError('ordinary_proposal_bound')
        batch=len(self.a['slow.value'])
        for track in meta['tracks']:
            if self.a['fast.'+track].shape!=(batch,self.n,self.model.state_size) or self.a['eligibility.'+track].shape!=(2,batch,self.n,self.model.state_size):
                raise ValueError('complete_fast_state_shape')
        if self.a['head.weights'].shape!=(3*self.n+2,4):raise ValueError('complete_readout_shape')
        self.admission()

    def step(self,raw):
        if raw.shape!=(len(self.a['slow.value']),5) or np.any(raw[:,4]!=0):raise ValueError('read_only_queries_required')
        for track in self.meta['tracks']:
            x=raw.copy()
            if track=='matched':x[:,[0,2]]=0.
            x[:,0]*=x[:,1];x[:,2]*=x[:,3]
            if self.backend=='ordinary_linear':x[:,[1,3]]=0.
            state=self.a['fast.'+track];eligibility=self.a['eligibility.'+track];updated=[];next_state=None
            for axis in (0,1):
                direction=self.a['params.basis'][axis];began=time.perf_counter();self.kernel_attempts+=1
                try:
                    if self.setup is None:value,tangent=nonlinear_step(self.model,self.params,x,state,eligibility[axis],direction)
                    else:value,tangent=linear_step(self.model,self.params,self.setup,x,state,eligibility[axis],direction)
                finally:self.kernel_seconds+=time.perf_counter()-began
                self.kernel_calls+=1
                if next_state is not None and not np.array_equal(value,next_state):raise ArithmeticError('eligibility_axis_changed_state')
                next_state=value;updated.append(tangent)
            self.a['fast.'+track]=next_state;self.a['eligibility.'+track]=np.asarray(updated)
        active=raw[:,[1,3]]>.5;starts=active & ~self.a['slow.previous']
        self.a['slow.total'][starts]=0.;self.a['slow.duration'][starts]=0.
        self.a['slow.total'][active]+=self.model.dt*raw[:,[0,2]][active]
        self.a['slow.duration'][active]+=self.model.dt
        self.a['slow.value'][active]=self.a['slow.total'][active]/self.a['slow.duration'][active]
        self.a['slow.previous']=active;self.a['slow.age']=np.where(active,0.,self.a['slow.age']+self.model.dt)
        self.tick+=1;self.steps+=1;self.admission()

    def read(self):
        before=digest({n:array_record(v) for n,v in self.a.items()});batch=len(self.a['slow.value'])
        values=[(self.a['fast.'+t]@self.model.features).reshape(batch,-1) for t in self.meta['tracks']]
        tangents=[(self.a['eligibility.'+t]@self.model.features).reshape(2,batch,-1) for t in self.meta['tracks']]
        fast=values[0] if len(values)==1 else values[0]-values[1]
        tangent=tangents[0] if len(values)==1 else tangents[0]-tangents[1]
        feature=np.column_stack((fast,self.a['slow.value']))
        credit_feature=np.concatenate((tangent,np.zeros((2,batch,2))),axis=-1)
        prediction=(feature/self.a['head.scale'])@self.a['head.weights']*self.a['head.output_scale']
        credit=(credit_feature/self.a['head.scale'])@self.a['head.weights']*self.a['head.output_scale']
        memory=[]
        for sign in (-1.,1.):
            value=self.a['slow.value'];query=np.full(len(value),sign)
            observation=np.column_stack((value,value*query[:,None],query))
            memory.append(((observation-self.a['memory.center'])/self.a['memory.scale'])@self.a['memory.weights'][:-1]+self.a['memory.weights'][-1])
        if before!=digest({n:array_record(v) for n,v in self.a.items()}):raise ArithmeticError('read_modified_state')
        return {'feature':feature,'prediction':prediction,'memory':np.column_stack(memory),
            'credit_feature':credit_feature,'credit':credit,'tick':np.asarray(self.tick,dtype=np.int64)}
