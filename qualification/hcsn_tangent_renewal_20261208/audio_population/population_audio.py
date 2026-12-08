"""Learned log-mel encoder, full two-layer population, analytic C/h head.

This is a CPU NumPy reference. The six input frames are waveform-derived
features, not learned raw-sample representations. D/r/c/a/d and the initial
population law are fixed. Every trainable controller/encoder/readout path is
included in the discrete reverse pass; no surrogate gradient is used here.
"""
from dataclasses import dataclass
from pathlib import Path
import sys

import numpy as np
from scipy.special import expit

THEORY=Path(__file__).resolve().parents[1]/'theory'
for directory in ['population_operator','dual_channel_closed_form']:
    sys.path.insert(0,str(THEORY/directory))

import batched_finite_volume as batch_fv
from finite_volume import Grid, Parameters, boundary_from_coordinate, stationary_state
from analytic_channels import Parameters as ChannelParameters, evaluate, evaluate_ale


@dataclass(frozen=True)
class Specification:
    width: int=6
    frames: int=6
    input_features: int=16
    classes: int=10
    cells: int=32
    delay_steps: int=60
    delay: float=1.755
    input_amplitude: float=.6

    def validate(self):
        if self.frames!=6 or self.input_features!=16 or self.classes!=10:
            raise ValueError('This reference protocol admits six 16-band digit frames.')
        if self.width<1 or self.cells<4 or self.delay_steps<3 or self.delay_steps%3:
            raise ValueError('Positive width, >=4 cells and delay_steps divisible by three required.')
        if self.delay<=0 or self.input_amplitude<=0:raise ValueError('Positive physical scales required.')

    @property
    def units(self):return 2*self.width

    @property
    def steps_per_frame(self):return self.delay_steps//3

    @property
    def steps(self):return 2*self.delay_steps


def _softplus(x):return np.logaddexp(0.,x)


def _stationary_channel_center(boundary,channels):
    """Fixed continuum quadrature, independent of the trained grid or data."""
    sites,weights=np.polynomial.legendre.leggauss(64)
    out=np.zeros((len(boundary),2))
    for i,b in enumerate(boundary):
        rate=1/(channels.d+((channels.L-b)**2-(channels.L-channels.a)**2)/(2*channels.D))
        for left,right in [(b,channels.a),(channels.a,channels.L)]:
            y=(left+right)/2+(right-left)*sites/2
            mass=weights*(right-left)/2*rate*np.minimum(y-b,channels.a-b)/channels.D
            values=evaluate(b,y,channels)
            out[i]=out[i]+np.asarray([mass@values['C'],mass@values['h']])
    return out


class PopulationAudio:
    """Two population layers with boundary-only interlayer transmission.

    W is diagonal. B has only its lower-left width-by-width block populated.
    External forcing enters only layer one. C/h from layer two are averaged
    over six frame endpoints; there is no direct input-to-head bypass.
    """
    def __init__(self,spec=Specification(),seed=271):
        spec.validate();self.spec=spec
        self.grid=Grid(cells=spec.cells,delay_steps=spec.delay_steps,dt=spec.delay/spec.delay_steps)
        self.channels=ChannelParameters(D=1.,r=.3,c=1.,L=1.,a=.9,d=spec.delay)
        width=spec.width
        self.initial_boundary=np.tile(np.linspace(-.8,-.4,width),2)
        initial_cross=.2*np.eye(width)+.015*np.ones((width,width))/width
        initial_rate=1/(spec.delay+((1-self.initial_boundary)**2-.1**2)/2)
        B=np.zeros((spec.units,spec.units));B[width:,:width]=initial_cross
        self.baseline_center=self.initial_boundary-.2*initial_rate-B@self.initial_boundary
        rng=np.random.default_rng(seed)
        self.initial_theta={
            'encoder_weight':rng.normal(0,.5/np.sqrt(spec.input_features),(spec.input_features,width)),
            'encoder_bias':np.zeros(width),
            'time_raw':np.full(spec.units,np.log(np.expm1(.5))),
            'baseline_raw':np.zeros(spec.units),
            'self_raw':np.zeros(spec.units),
            'boundary_raw':np.arctanh(initial_cross/.3),
            'head_weight':rng.normal(0,.3/np.sqrt(2*width),(2*width,spec.classes)),
            'head_bias':np.zeros(spec.classes)}
        initial_parameters=self.parameters(self.initial_theta)
        self.initial_state,_=stationary_state(self.initial_boundary,initial_parameters,self.grid)
        self.channel_center=_stationary_channel_center(self.initial_boundary[width:],self.channels)
        self.channel_scale=1/np.maximum(np.abs(self.channel_center),.05)

    def parameters(self,theta):
        s=self.spec;W=np.diag(.2+.1*np.tanh(theta['self_raw']))
        B=np.zeros((s.units,s.units));B[s.width:,:s.width]=.3*np.tanh(theta['boundary_raw'])
        return Parameters(np.ones(s.units),1+_softplus(theta['time_raw']),
            self.baseline_center+.3*np.tanh(theta['baseline_raw']),W,B)

    def copy_initial_theta(self):return {key:value.copy() for key,value in self.initial_theta.items()}

    def forward(self,theta,x,retain_tape=False):
        x=np.asarray(x,dtype=float);s=self.spec
        if x.ndim!=3 or x.shape[1:]!=(s.frames,s.input_features) or len(x)<1:
            raise ValueError('Input shape must be [batch,6,16].')
        if not np.all(np.isfinite(x)):raise ValueError('Input features must be finite.')
        p=self.parameters(theta)
        encoded=np.tanh(x@theta['encoder_weight']+theta['encoder_bias'])
        forcing=np.zeros((s.steps,len(x),s.units))
        forcing[:,:,:s.width]=s.input_amplitude*np.repeat(encoded.transpose(1,0,2),s.steps_per_frame,axis=0)
        state=batch_fv.repeat_state(self.initial_state,len(x));tape=[];frame_terms=[]
        emitted_total=np.zeros((len(x),s.units));pooled=np.zeros((len(x),s.width,2))
        min_active=np.inf;min_age=np.inf;max_mass=0.;boundaries=[]
        sites=(np.arange(s.cells)+.5)/s.cells
        for i in range(s.steps):
            state,emitted,cache=batch_fv.step(state,p,self.grid,forcing[i])
            emitted_total+=emitted
            min_active=min(min_active,float(state.active.min()));min_age=min(min_age,float(state.refractory.min()))
            max_mass=max(max_mass,float(np.max(np.abs(state.mass()-1))))
            if retain_tape:tape.append(cache)
            if (i+1)%s.steps_per_frame==0:
                b,mobility=boundary_from_coordinate(state.coordinate[:,s.width:],self.grid)
                result=evaluate_ale(b[...,None],sites,self.channels)
                values=np.stack([result['C'],result['h']],axis=-1)
                derivative=np.stack([result['db_ale']['C'],result['db_ale']['h']],axis=-1)
                mass=state.active[:,s.width:]
                readout=np.sum(mass[...,None]*values,axis=-2)
                pooled+=readout/s.frames
                boundaries.append(cache.boundary_new.copy())
                if retain_tape:frame_terms.append((i,values,derivative,mobility))
        features=((pooled-self.channel_center)*self.channel_scale).reshape(len(x),2*s.width)
        logits=features@theta['head_weight']+theta['head_bias']
        cache={'x':x,'encoded':encoded,'p':p,'tape':tape,'frame_terms':frame_terms,
               'features':features,'final_state':state}
        diagnostics={'pooled_channels':pooled,'features':features,'boundaries':np.stack(boundaries),
                     'emitted_total':emitted_total,'minimum_active_mass':min_active,
                     'minimum_refractory_mass':min_age,'maximum_mass_drift':max_mass}
        return logits,cache,diagnostics

    def backward(self,theta,cache,logit_cotangent):
        s=self.spec;bar=np.asarray(logit_cotangent,dtype=float)
        if not cache['tape']:raise ValueError('Call forward with retain_tape=True before backward.')
        grad={key:np.zeros_like(value) for key,value in theta.items()}
        grad['head_weight']=cache['features'].T@bar;grad['head_bias']=bar.sum(axis=0)
        readout_bar=(bar@theta['head_weight'].T).reshape(len(bar),s.width,2)
        readout_bar=readout_bar*self.channel_scale/s.frames
        intermediate=[None]*s.steps
        for index,values,derivative,mobility in cache['frame_terms']:
            state=cache['tape'][index].new
            local=batch_fv.BatchState.zeros_like(state)
            local.active[:,s.width:]=np.sum(values*readout_bar[:,:,None,:],axis=-1)
            db=np.sum(state.active[:,s.width:, :,None]*derivative*readout_bar[:,:,None,:],axis=(-2,-1))
            local.coordinate[:,s.width:]=mobility*db
            intermediate[index]=local
        zero=batch_fv.BatchState.zeros_like(cache['final_state'])
        initial_bar,pbar,fbar=batch_fv.rollout_vjp(cache['tape'],cache['p'],self.grid,zero,
                                               intermediate_cotangents=intermediate)
        grad['time_raw']=pbar.controller_time*expit(theta['time_raw'])
        grad['baseline_raw']=pbar.baseline*.3*(1-np.tanh(theta['baseline_raw'])**2)
        grad['self_raw']=np.diag(pbar.weights)*.1*(1-np.tanh(theta['self_raw'])**2)
        grad['boundary_raw']=pbar.boundary_weights[s.width:,:s.width]*.3*(1-np.tanh(theta['boundary_raw'])**2)
        encoded_bar=s.input_amplitude*fbar[:,:,:s.width].reshape(s.frames,s.steps_per_frame,len(bar),s.width).sum(axis=1)
        pre_bar=encoded_bar.transpose(1,0,2)*(1-cache['encoded']**2)
        grad['encoder_weight']=np.einsum('bfi,bfh->ih',cache['x'],pre_bar)
        grad['encoder_bias']=pre_bar.sum(axis=(0,1))
        xbar=pre_bar@theta['encoder_weight'].T
        return grad,xbar,initial_bar


def cross_entropy(logits,labels):
    labels=np.asarray(labels,dtype=np.int64)
    shifted=logits-logits.max(axis=1,keepdims=True)
    exponent=np.exp(shifted);prob=exponent/exponent.sum(axis=1,keepdims=True)
    loss=float(np.mean(np.log(exponent.sum(axis=1))-shifted[np.arange(len(labels)),labels]))
    bar=prob;bar[np.arange(len(labels)),labels]-=1;bar/=len(labels)
    return loss,bar


def parameter_count(theta):return sum(value.size for value in theta.values())
