"""Independent NumPy oracle for the frozen temporal-network contract.

No Torch imports and no calls into neuron.py. The law oracle assembles a dense
row-generator Q on active cells + remaining-age cells + an escape ledger, then
uses P = I + dt Q. In particular, exp(dt Q) is NOT the declared age-queue step.
Reset deposition uses the NEW end-of-step moving frame, so its physical first
moment is exactly a. Four polynomial cardinal-spline weights provide an
independent implementation of deposition.

Public API:
  load_parameters(mapping_or_npz) -> seven finite float64 arrays
  forward(parameters, sequence, arm='qvi', diagnostics=True, cut=False,
          spacing=.05, age_cells=8, record_trace=False) -> dict or logits
  dense_generator(b, b_dot, ...) -> Q with zero row sums
  dense_transition(b, b_dot, ...) -> row-stochastic Euler matrix
  law_step_dense(active, age, escape, b, b_dot, ...) -> four NumPy arrays

The memory and frozen arms reproduce their declared ablations. Frozen fields
are not asserted to be the values of the actual changing boundary policy.
The exact local continuous QVI fields are features, not discrete Bellman values.
"""
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
import math

import numpy as np


PARAMETER_SHAPES={
    'input':(4,5),'bias':(8,),'raw_gains':(8,2),'links':(24,),
    'initial_boundary':(8,),'readout':(8,10),'offset':(10,),
}
PARAMETER_COUNT=sum(math.prod(shape) for shape in PARAMETER_SHAPES.values())

# These are the mathematical contract, independent of any Torch buffers.
MU,SIGMA,R,Q,A,TAU=-.5,.25,.5,1.,.2,.1
LOW,HIGH,RELAXATION,LENGTH=-.45,-.05,1.5,2.
SPAN=HIGH-LOW


def _sigmoid(x):
    x=np.asarray(x,dtype=np.float64)
    e=np.exp(-np.abs(x))
    return np.where(x>=0,1/(1+e),e/(1+e))


def load_parameters(source):
    """Load exactly the seven trainable arrays; never rely on exported buffers."""
    if isinstance(source,(str,Path)):
        with np.load(source,allow_pickle=False) as archive:
            raw={key:archive[key] for key in archive.files}
    elif isinstance(source,Mapping):
        raw=source
    else:
        raise TypeError('Parameters must be a seven-array mapping or an npz path')
    if set(raw)!=set(PARAMETER_SHAPES):
        raise ValueError('Expected exactly seven named trainable arrays: '+', '.join(PARAMETER_SHAPES))
    result={}
    for key,shape in PARAMETER_SHAPES.items():
        value=np.asarray(raw[key],dtype=np.float64)
        if value.shape!=shape or not np.isfinite(value).all():
            raise ValueError('Wrong shape or nonfinite trainable array: '+key)
        result[key]=value.copy()
    return result


@dataclass(frozen=True)
class Grid:
    spacing:float=.05
    age_cells:int=8

    def __post_init__(self):
        if not np.isfinite(self.spacing) or self.spacing<=0 or not isinstance(self.age_cells,int) or self.age_cells<1:
            raise ValueError('Positive finite spacing and integer age count required')
        count=round(LENGTH/self.spacing)
        if abs(count*self.spacing-LENGTH)>1e-12 or count<4:
            raise ValueError('A uniform integer grid is required')
        dt=TAU/self.age_cells
        D=.5*SIGMA**2
        maximum_drift=abs(MU)+RELAXATION*SPAN
        if D/self.spacing**2-maximum_drift/(2*self.spacing)<=0:
            raise ValueError('The compact control domain violates centred positivity')
        if dt*(3*D/self.spacing**2+maximum_drift/(2*self.spacing))>=1 or RELAXATION*dt>1:
            raise ValueError('The compact control domain violates the explicit CFL')
        if not 2*self.spacing<A-HIGH or not A-LOW<LENGTH-2*self.spacing:
            raise ValueError('Full reset-spline support must remain interior')

    @property
    def active_cells(self):return round(LENGTH/self.spacing)

    @property
    def states(self):return self.active_cells+self.age_cells+1

    @property
    def dt(self):return TAU/self.age_cells

    @property
    def centers(self):return (np.arange(self.active_cells)+.5)*self.spacing

    @property
    def remaining(self):return (np.arange(self.age_cells)+.5)*self.dt


def _grid(spacing,age_cells,grid):
    return Grid(spacing,age_cells) if grid is None else grid


def deposit(boundary,*,spacing=.05,age_cells=8,grid=None):
    """Four cubic weights, rather than Torch's absolute-distance formula."""
    grid=_grid(spacing,age_cells,grid)
    b=np.asarray(boundary,dtype=np.float64)
    gap=A-b
    if not np.isfinite(b).all() or np.any(gap<=2*grid.spacing) or np.any(gap>=LENGTH-2*grid.spacing):
        raise ValueError('Reset leaves the strictly interior cubic-support domain')
    coordinate=gap/grid.spacing-.5
    base=np.floor(coordinate).astype(np.int64)
    fraction=coordinate-base
    w=np.stack(((1-fraction)**3,
                3*fraction**3-6*fraction**2+4,
                -3*fraction**3+3*fraction**2+3*fraction+1,
                fraction**3),axis=-1)/6
    indices=base[...,None]+np.arange(-1,3)
    out=np.zeros(b.shape+(grid.active_cells,),dtype=np.float64)
    np.put_along_axis(out,indices,w,axis=-1)
    # The polynomial partition is exactly one in real arithmetic. Match the
    # declared finite implementation's harmless floating-point normalization.
    out/=out.sum(axis=-1,keepdims=True)
    return out


def dense_generator(boundary,boundary_velocity,*,spacing=.05,age_cells=8,grid=None):
    """Q[...,i,j] is the rate from source i to destination j.

    Remaining-age cell zero releases this step; the last cell receives new
    events. The age rate 1/dt with explicit Euler implements one exact queue
    shift, and must not be replaced by a matrix exponential.
    """
    grid=_grid(spacing,age_cells,grid)
    b,velocity=np.broadcast_arrays(np.asarray(boundary,dtype=np.float64),
                                    np.asarray(boundary_velocity,dtype=np.float64))
    if not np.isfinite(b).all() or not np.isfinite(velocity).all():
        raise ValueError('Finite boundary kinematics required')
    b_new=b+grid.dt*velocity
    if np.any(b<LOW-2e-14) or np.any(b>HIGH+2e-14) or np.any(b_new<LOW-2e-14) or np.any(b_new>HIGH+2e-14):
        raise ValueError('Old/new boundary leaves the declared compact interval')
    if np.any(np.abs(velocity)>RELAXATION*SPAN+2e-14):
        raise ValueError('Wall velocity leaves its declared compact bound')
    G,M,S=grid.active_cells,grid.age_cells,grid.states
    D=.5*SIGMA**2
    relative=MU-velocity
    right=D/grid.spacing**2+relative/(2*grid.spacing)
    left=D/grid.spacing**2-relative/(2*grid.spacing)
    kill=2*D/grid.spacing**2
    matrix=np.zeros(b.shape+(S,S),dtype=np.float64)
    i=np.arange(G-1)
    matrix[...,i,i+1]=right[...,None]
    matrix[...,i+1,i]=left[...,None]
    matrix[...,0,G+M-1]=kill
    matrix[...,G-1,S-1]=kill
    # The NEW frame is essential: b_new + E[y_deposit] = physical reset A.
    matrix[...,G,:G]=deposit(b_new,grid=grid)/grid.dt
    j=np.arange(1,M)
    matrix[...,G+j,G+j-1]=1/grid.dt
    diagonal=np.arange(S)
    matrix[...,diagonal,diagonal]=-matrix.sum(axis=-1)
    return matrix


def dense_transition(boundary,boundary_velocity,*,spacing=.05,age_cells=8,grid=None):
    grid=_grid(spacing,age_cells,grid)
    generator=dense_generator(boundary,boundary_velocity,grid=grid)
    transition=grid.dt*generator
    diagonal=np.arange(grid.states)
    transition[...,diagonal,diagonal]+=1
    return transition


def law_step_dense(active,age,escape,boundary,boundary_velocity,*,spacing=.05,age_cells=8,grid=None):
    """Return active_new, age_new, escape_new, expected new events."""
    grid=_grid(spacing,age_cells,grid)
    active=np.asarray(active,dtype=np.float64)
    age=np.asarray(age,dtype=np.float64)
    escape=np.asarray(escape,dtype=np.float64)
    if active.shape[-1]!=grid.active_cells or age.shape!=active.shape[:-1]+(grid.age_cells,) or escape.shape!=active.shape[:-1]:
        raise ValueError('Inconsistent active/remaining-age/escape law shapes')
    distribution=np.concatenate((active,age,escape[...,None]),axis=-1)
    if not np.isfinite(distribution).all() or np.min(distribution)<-2e-14:
        raise ValueError('Finite nonnegative law required')
    transition=dense_transition(boundary,boundary_velocity,grid=grid)
    next_distribution=np.einsum('...i,...ij->...j',distribution,transition)
    G,M=grid.active_cells,grid.age_cells
    hit=grid.dt*(SIGMA**2/grid.spacing**2)*active[...,0]
    return next_distribution[...,:G],next_distribution[...,G:G+M],next_distribution[...,-1],hit


def _phase_fields(boundary,arm,grid):
    # Independent quadratic-root evaluation of the same Brownian contract.
    kappa=(math.sqrt(MU*MU+2*R*SIGMA*SIGMA)+MU)/(SIGMA*SIGMA)
    delta=math.exp(-R*TAU)
    missing=-math.expm1(-R*TAU)
    b=np.asarray(boundary,dtype=np.float64)
    price_b=b if arm=='qvi' else np.full_like(b,.5*(LOW+HIGH))
    gap=A-price_b
    hit=np.exp(-kappa*gap)
    psi_at_reset=hit*(2-hit)
    normalized_amplitude=missing/(1-delta*psi_at_reset)
    offset=SIGMA*SIGMA*kappa/(2*R)
    intervention=Q/R*(price_b+offset)
    reset_advantage=Q/(R*kappa)*(kappa*gap+np.expm1(-kappa*gap))
    reset_value=intervention+reset_advantage
    call_scale=Q/(R*kappa)*(kappa*LENGTH+math.expm1(-kappa*LENGTH))
    y=grid.centers
    call_active=Q/(R*kappa)*(kappa*y+np.expm1(-kappa*y))/call_scale
    psi_active=np.exp(-kappa*y)*(2-np.exp(-kappa*y))
    waiting=np.exp(-R*grid.remaining)
    call_age=(waiting*reset_value[...,None]-intervention[...,None])/call_scale
    risk_age=waiting*(normalized_amplitude*psi_at_reset)[...,None]
    return call_active,psi_active,normalized_amplitude,call_age,risk_age


def _cost(boundary):
    kappa=(math.sqrt(MU*MU+2*R*SIGMA*SIGMA)+MU)/(SIGMA*SIGMA)
    b=np.asarray(boundary,dtype=np.float64)
    gap=A-b
    intervention=Q/R*(b+SIGMA*SIGMA*kappa/(2*R))
    reset_advantage=Q/(R*kappa)*(kappa*gap+np.expm1(-kappa*gap))
    return math.exp(-R*TAU)*(intervention+reset_advantage)-intervention


def forward(parameters,sequence,arm='qvi',*,diagnostics=True,cut=False,spacing=.05,age_cells=8,record_trace=False):
    """Independent full forward for qvi/frozen/memory; always computes float64."""
    if arm not in ('qvi','frozen','memory'):raise ValueError('Unknown network arm')
    params=load_parameters(parameters)
    inputs=np.asarray(sequence,dtype=np.float64)
    if inputs.ndim!=3 or inputs.shape[-1]!=5 or inputs.shape[0]<1 or inputs.shape[1]<1 or not np.isfinite(inputs).all():
        raise ValueError('A finite nonempty batch x time x 5 sequence is required')
    grid=Grid(spacing,age_cells)
    batch,steps,_=inputs.shape
    initial=LOW+SPAN*_sigmoid(params['initial_boundary'])
    b=np.broadcast_to(initial,(batch,8)).copy()
    connection=np.zeros((8,8),dtype=np.float64)
    np.fill_diagonal(connection,params['links'][:8])
    if not cut:connection[4:,:4]=params['links'][8:].reshape(4,4)
    signed_gains=np.logaddexp(0.,params['raw_gains'])*np.array([-1.,1.])
    accumulated=np.zeros((batch,4))
    maximum_mass_error=0.
    minimum_probability=1.
    if arm=='memory':
        short=(b-LOW)/SPAN
        long=short.copy()
    else:
        active=deposit(b,grid=grid)
        age=np.zeros((batch,8,grid.age_cells))
        escape=np.zeros((batch,8))
        event_count=np.zeros((batch,8))
    traces=[]
    for index in range(steps):
        normalized=2*(b-LOW)/SPAN-1
        if arm=='memory':
            observations=np.stack((1-short,long),axis=-1)
        else:
            c_active,psi,amplitude,c_age,r_age=_phase_fields(b,arm,grid)
            call=np.einsum('bng,g->bn',active,c_active)+np.sum(age*c_age,axis=-1)
            risk=amplitude*np.einsum('bng,g->bn',active,psi)+np.sum(age*r_age,axis=-1)
            observations=np.stack((call,risk),axis=-1)
        drive=np.broadcast_to(params['bias'],(batch,8)).copy()
        drive[:,:4]+=inputs[:,index,:]@params['input'].T
        drive+=np.sum(signed_gains*observations,axis=-1)
        drive+=normalized@connection.T
        target=LOW+SPAN*_sigmoid(drive)
        velocity=RELAXATION*(target-b)
        if arm=='memory':
            old_fraction=(b-LOW)/SPAN
            short=short+grid.dt/.1*(old_fraction-short)
            long=long+grid.dt/.4*(old_fraction-long)
        else:
            active,age,escape,hit=law_step_dense(active,age,escape,b,velocity,grid=grid)
            event_count+=hit
            maximum_mass_error=max(maximum_mass_error,float(np.max(np.abs(active.sum(-1)+age.sum(-1)+escape-1))))
            minimum_probability=min(minimum_probability,float(active.min()),float(age.min()))
        b=b+grid.dt*velocity
        accumulated+=2*(b[:,4:]-LOW)/SPAN-1
        if record_trace:
            item={'boundary':b.copy(),'observations':observations.copy(),'drive':drive.copy(),
                  'target':target.copy(),'boundary_velocity':velocity.copy()}
            if arm!='memory':item.update(active=active.copy(),age=age.copy(),escape=escape.copy(),events=hit.copy())
            else:item.update(short=short.copy(),long=long.copy())
            traces.append(item)
    features=np.concatenate((accumulated/steps,2*(b[:,4:]-LOW)/SPAN-1),axis=-1)
    logits=features@params['readout']+params['offset']
    if not np.isfinite(logits).all():raise ArithmeticError('Nonfinite forward result')
    if not diagnostics:return logits
    result={'logits':logits,'features':features,'boundary':b,'contract_cost':_cost(b),
            'parameters':PARAMETER_COUNT,'boundary_min':float(b.min()),'boundary_max':float(b.max())}
    if arm!='memory':
        result.update(active=active,age=age,escape=escape,event_count=event_count,
                      maximum_mass_error=maximum_mass_error,minimum_probability=minimum_probability)
    if record_trace:
        result['trace']={key:np.stack([item[key] for item in traces],axis=1) for key in traces[0]}
    return result
