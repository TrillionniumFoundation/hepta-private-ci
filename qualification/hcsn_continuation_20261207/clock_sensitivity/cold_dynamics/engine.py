"""Streaming adapter of the frozen map; all numerical model data is supplied."""
from types import SimpleNamespace
from pathlib import Path
import sys
import numpy as np

HERE=Path(__file__).resolve().parent.parent
for folder in (HERE,HERE/'feedback_plane',HERE/'state_development'):
    sys.path.insert(0,str(folder))
from matrix_step import nonlinear_step,linear_step
from recurrent_trace import tanh_coefficients
from operators import reference
from codec import array_record,digest


class Engine:
    def __init__(self,meta,values):
        self.meta=dict(meta);self.backend=meta['backend'];self.tick=meta['tick']
        self.a={n:v.copy() for n,v in values.items()};self.steps=0;self.kernel_calls=0
        for name,value in self.a.items():
            if not name.startswith(('fast.','eligibility.','slow.')):value.setflags(write=False)
        self.static_digest=self.parameter_digest()
        self.model=SimpleNamespace(arm='tanh' if self.backend in ('tanh','ordinary_linear') else 'hcsn',
            dt=meta['dt'],dtype=np.dtype(np.float64),t=np.float64,state_size=meta['state_size'],
            delay=round(.05/meta['dt']),geo={n[4:]:v for n,v in self.a.items() if n.startswith('geo.')})
        for name in ('features','gain','threshold'):
            if 'model.'+name in self.a:setattr(self.model,name,self.a['model.'+name])
        self.params={name:self.a['params.'+name] for name in ('input','bias','recurrent')}
        reconstructed=self.a['params.base_recurrent']+np.tensordot(self.a['params.eta'],self.a['params.basis'],axes=1)
        if not np.array_equal(reconstructed,self.params['recurrent']):raise ValueError('learned_matrix_reconstruction')
        constants=np.asarray((reference.TOP,reference.DIFFUSION,reference.REFERENCE,reference.REFRACTORY))
        if not np.array_equal(constants,self.a['physics.constants']):raise ValueError('physics_constant_identity')
        self.setup=None
        if self.backend in ('tanh','ordinary_linear'):
            half,full=tanh_coefficients(self.model.dt)
            if not np.array_equal(half,self.a['clock.half_alpha']) or not np.array_equal(full,self.a['clock.alpha']):
                raise ValueError('deterministic_clock_coefficients_changed')
        if self.backend=='ordinary_linear':
            self.setup={'recurrent':self.params['recurrent'],'half_alpha':self.a['clock.half_alpha'],'alpha':self.a['clock.alpha']}
            mapping=np.einsum('kpr,jr->kpj',self.params['recurrent'].reshape(8,8,3),self.model.features)
            gain=.5+float(abs(self.model.gain).max())/10*float(abs(mapping).sum(axis=(1,2)).max())
            if gain>.875:raise ValueError('ordinary_proposal_bound')
        batch=len(self.a['slow.value'])
        for track in meta['tracks']:
            if self.a['fast.'+track].shape!=(batch,8,self.model.state_size) or self.a['eligibility.'+track].shape!=(2,batch,8,self.model.state_size):
                raise ValueError('complete_fast_state_shape')
        self.admission()

    def parameter_digest(self):
        return digest({n:array_record(v) for n,v in self.a.items() if not n.startswith(('fast.','eligibility.','slow.'))})

    def admission(self):
        if self.parameter_digest()!=self.static_digest:raise ArithmeticError('protected_parameters_mutated')
        for name,value in self.a.items():
            if value.dtype.kind=='f' and not np.isfinite(value).all():raise ArithmeticError('nonfinite_context')
        if self.backend=='hcsn':
            for track in self.meta['tracks']:
                state=self.a['fast.'+track];eligibility=self.a['eligibility.'+track]
                if state.min()<-1e-13 or abs(state.sum(-1)-1).max()>1e-11 or abs(eligibility.sum(-1)).max()>1e-10:
                    raise ArithmeticError('probability_or_eligibility_mass')

    def step(self,raw):
        if raw.shape!=(len(self.a['slow.value']),5) or np.any(raw[:,4]!=0):raise ValueError('read_only_queries_required')
        for track in self.meta['tracks']:
            x=raw.copy()
            if track=='matched':x[:,[0,2]]=0.
            x[:,0]*=x[:,1];x[:,2]*=x[:,3]
            if self.backend=='ordinary_linear':x[:,[1,3]]=0.
            state=self.a['fast.'+track];eligibility=self.a['eligibility.'+track];updated=[];next_state=None
            for axis in (0,1):
                direction=self.a['params.basis'][axis]
                if self.setup is None:value,tangent=nonlinear_step(self.model,self.params,x,state,eligibility[axis],direction)
                else:value,tangent=linear_step(self.model,self.params,self.setup,x,state,eligibility[axis],direction)
                if next_state is not None and not np.array_equal(value,next_state):raise ArithmeticError('eligibility_axis_changed_state')
                next_state=value;updated.append(tangent);self.kernel_calls+=1
            self.a['fast.'+track]=next_state;self.a['eligibility.'+track]=np.asarray(updated)
        active=raw[:,[1,3]]>.5;starts=active & ~self.a['slow.previous']
        self.a['slow.total'][starts]=0.;self.a['slow.duration'][starts]=0.
        self.a['slow.total'][active]+=self.model.dt*raw[:,[0,2]][active]
        self.a['slow.duration'][active]+=self.model.dt
        self.a['slow.value'][active]=self.a['slow.total'][active]/self.a['slow.duration'][active]
        self.a['slow.previous']=active;self.a['slow.age']=np.where(active,0.,self.a['slow.age']+self.model.dt)
        self.tick+=1;self.steps+=1;self.admission()

    def read(self):
        before=digest({n:array_record(v) for n,v in self.a.items()})
        values=[(self.a['fast.'+track]@self.model.features).reshape(len(self.a['slow.value']),24) for track in self.meta['tracks']]
        fast=values[0] if len(values)==1 else values[0]-values[1]
        feature=np.column_stack((fast,self.a['slow.value']))
        prediction=(feature/self.a['head.scale'])@self.a['head.weights']*self.a['head.output_scale']
        memory=[]
        for sign in (-1.,1.):
            value=self.a['slow.value'];query=np.full(len(value),sign)
            observation=np.column_stack((value,value*query[:,None],query))
            memory.append(((observation-self.a['memory.center'])/self.a['memory.scale'])@self.a['memory.weights'][:-1]+self.a['memory.weights'][-1])
        if before!=digest({n:array_record(v) for n,v in self.a.items()}):raise ArithmeticError('read_modified_state')
        return {'feature':feature,'prediction':prediction,'memory':np.column_stack(memory),'tick':np.asarray(self.tick,dtype=np.int64)}

    def advance(self,raw,end_tick):
        if end_tick<self.tick or end_tick>raw.shape[1]*self.meta['input_factor']:raise ValueError('event_stream_clock_extent')
        while self.tick<end_tick:self.step(raw[:,self.tick//self.meta['input_factor']])
        return self.read()

    def export(self):
        meta=dict(self.meta);meta['tick']=self.tick
        return meta,{n:v.copy() for n,v in self.a.items()}
