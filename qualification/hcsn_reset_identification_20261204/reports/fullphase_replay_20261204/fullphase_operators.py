"""Eight fixed encoders for the full-phase follow-up; all train through BP.

The price-conjugate model is a new canonical-flow/readout family. It is not
an exact solver for the original additive-price differential equation.
"""
import math

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

R=.8
I_CRIT=.28537425643360936
ALPHA,BETA=.2,.4
TOKEN_DURATION=1.1107207345395915
NATIVE_RATE=.9411729963487588
RK_STEPS=23
WIDTH=24
ARMS=('plain_exact','plain_RK4','additive_native_RK4','price_conjugate_exact',
      'plain_exact_short','plain_exact_even','tanh_tied_bias','tanh_full_bias')
SEEDS=(65003,65017,65029)
CHECKPOINTS=(0,16,32,64,96,128)
UPDATES,BATCH=128,192


def polynomial_table(x,coeff,scale):
    coordinate=(x*scale).clamp(0,1024)
    index=coordinate.long().clamp(max=1023)
    t=(coordinate-index.to(coordinate.dtype)).unsqueeze(-1)
    c=coeff[index]
    return ((c[...,3]*t+c[...,2])*t+c[...,1])*t+c[...,0]


def native_prices(x,coeff):
    return polynomial_table(x,coeff,1024/R).unbind(-1)


def inverse_price(z,coeff):
    return polynomial_table(z,coeff,1024).squeeze(-1)/R


def entire_coefficients(drive,duration):
    """Entire C(D), S(D), with safe inactive branches at D=0.

    torch.where alone does not make sqrt(0) gradients safe. Replacing small-D
    inputs before any regular-branch sqrt/division prevents zero times infinity.
    """
    y=drive*(duration*duration)
    small=y.abs()<1e-4
    regular_drive=torch.where(small,torch.ones_like(drive),drive)
    root=regular_drive.abs().sqrt()
    argument=duration*root
    positive=regular_drive>=0
    cosine=torch.where(positive,argument.cos(),argument.cosh())
    sine=torch.where(positive,argument.sin()/root,argument.sinh()/root)
    # Horner evaluation of the same degree-six entire series as the reference.
    c=drive.new_full(drive.shape,1/math.factorial(12))
    s=drive.new_full(drive.shape,1/math.factorial(13))
    for k in range(5,-1,-1):
        c=(-y)*c+1/math.factorial(2*k)
        s=(-y)*s+1/math.factorial(2*k+1)
    return torch.where(small,c,cosine),torch.where(small,duration*s,sine)


def advance(p,q,drive,duration):
    c,s=entire_coefficients(drive,duration)
    a=c*p+drive*s*q
    b=-s*p+c*q
    normalizer=torch.rsqrt(a.square()+b.square())
    return a*normalizer,b*normalizer


def exact_embedding(p,q,inverse_coeff=None,even=False):
    z=q.square()
    first=4*z*(1-z) if even else 2*p*q
    second=2*(inverse_price(z,inverse_coeff) if inverse_coeff is not None else z)-2
    return torch.stack((first,second),dim=-1)


def phase_field(phi,drive,native_coeff=None):
    cosine=(phi*.5).cos().square()
    sine=(phi*.5).sin().square()
    if native_coeff is None:
        return 2*sine+2*cosine*drive
    a,loss=native_prices(R*cosine,native_coeff)
    return NATIVE_RATE*(2*sine+2*cosine*(drive+I_CRIT+BETA*loss-ALPHA*a))


def rk4(phi,drive,substeps,native_coeff=None):
    h=TOKEN_DURATION/substeps
    for _ in range(substeps):
        k1=phase_field(phi,drive,native_coeff)
        k2=phase_field(phi+h*.5*k1,drive,native_coeff)
        k3=phase_field(phi+h*.5*k2,drive,native_coeff)
        k4=phase_field(phi+h*k3,drive,native_coeff)
        phi=phi+(h/6)*(k1+2*k2+2*k3+k4)
    return phi


def exact_crossings(p,q,drive,duration):
    """Detached diagnostic counts only; never part of the training graph."""
    p,q,drive=p.detach(),q.detach(),drive.detach()
    positive=drive>0
    positive_rate=torch.where(positive,drive,torch.ones_like(drive)).sqrt()
    angle=torch.atan2(p,positive_rate*q)
    count_positive=torch.floor((angle+positive_rate*duration-math.pi/2)/math.pi)-torch.floor((angle-math.pi/2)/math.pi)
    nonzero_p=p!=0
    safe_p=torch.where(nonzero_p,p,torch.ones_like(p))
    hit_zero=q/safe_p
    negative=drive<0
    negative_rate=torch.where(negative,-drive,torch.ones_like(drive)).sqrt()
    argument=negative_rate*q/safe_p
    eligible=negative&nonzero_p&(argument>0)&(argument<1)
    safe_argument=torch.where(eligible,argument,torch.full_like(argument,.5))
    hit_negative=torch.atanh(safe_argument)/negative_rate
    count_nonpositive=torch.where(drive==0,nonzero_p&(hit_zero>0)&(hit_zero<=duration),eligible&(hit_negative<=duration))
    return torch.where(positive,count_positive,count_nonpositive.to(p.dtype))


class CircleNet(nn.Module):
    def __init__(self,arm,native_coeff,inverse_coeff):
        super().__init__()
        self.arm=arm
        self.substeps=RK_STEPS
        self.input=nn.Linear(2,WIDTH)
        self.recurrent=nn.Linear(2*WIDTH,WIDTH,bias=False)
        self.head=nn.Linear(4*WIDTH,10)
        self.register_buffer('native_coeff',native_coeff.clone() if arm=='additive_native_RK4' else native_coeff.new_empty((0,2,4)))
        self.register_buffer('inverse_coeff',inverse_coeff.clone() if arm=='price_conjugate_exact' else inverse_coeff.new_empty((0,1,4)))

    def initialize(self):
        nn.init.xavier_uniform_(self.input.weight)
        nn.init.zeros_(self.input.bias)
        nn.init.orthogonal_(self.recurrent.weight,gain=.2)
        nn.init.xavier_uniform_(self.head.weight)
        nn.init.zeros_(self.head.bias)

    def encode(self,x,diagnostic=False):
        n=len(x)
        p=x.new_zeros((n,WIDTH));q=torch.ones_like(p);phi=torch.zeros_like(p)
        message=x.new_zeros((n,2*WIDTH));total=torch.zeros_like(message)
        counts=torch.zeros_like(p)
        drives=[];states=[]
        for token in x.unbind(1):
            preactivation=self.input(token)+self.recurrent(message)
            drive=1.4*preactivation.sigmoid()-.2
            if self.arm in ('plain_RK4','additive_native_RK4'):
                phi=rk4(phi,drive,self.substeps,self.native_coeff if self.arm=='additive_native_RK4' else None)
                sine,cosine=phi.sin(),phi.cos()
                message=torch.cat((sine,cosine-1),dim=1)
            else:
                duration=.2 if self.arm=='plain_exact_short' else TOKEN_DURATION
                if diagnostic:counts=counts+exact_crossings(p,q,drive,duration)
                p,q=advance(p,q,drive,duration)
                embedded=exact_embedding(p,q,self.inverse_coeff if self.arm=='price_conjugate_exact' else None,
                                         self.arm=='plain_exact_even')
                message=torch.cat((embedded[...,0],embedded[...,1]),dim=1)
                sine,cosine=2*p*q,q.square()-p.square()
            total=total+message
            if diagnostic:
                drives.append(drive.detach())
                states.append(torch.stack((sine.detach(),cosine.detach()),dim=-1))
        features=F.layer_norm(torch.cat((total/x.shape[1],message),dim=1),(4*WIDTH,))
        aux=None
        if diagnostic:
            if self.arm in ('plain_RK4','additive_native_RK4'):
                counts=torch.floor((phi.detach()+math.pi)/(2*math.pi))
            aux=dict(drives=torch.stack(drives,dim=1),canonical_state=torch.stack(states,dim=1),
                     counts=counts.detach(),message=message.detach())
        return features,aux

    def forward(self,x):
        features,_=self.encode(x)
        return self.head(features)


class TanhNet(nn.Module):
    def __init__(self,arm):
        super().__init__()
        self.arm=arm
        self.input=nn.Linear(2,37,bias=False)
        self.recurrent=nn.Linear(37,37,bias=False)
        self.state_bias=nn.Parameter(torch.zeros(37 if arm=='tanh_full_bias' else 1))
        self.head=nn.Linear(74,10)

    def initialize(self):
        nn.init.xavier_uniform_(self.input.weight)
        nn.init.orthogonal_(self.recurrent.weight,gain=.2)
        nn.init.zeros_(self.state_bias)
        nn.init.xavier_uniform_(self.head.weight)
        nn.init.zeros_(self.head.bias)

    def encode(self,x,diagnostic=False):
        state=x.new_zeros((len(x),37));total=torch.zeros_like(state);states=[]
        for token in x.unbind(1):
            state=(self.input(token)+self.recurrent(state)+self.state_bias).tanh()
            total=total+state
            if diagnostic:states.append(state.detach())
        features=F.layer_norm(torch.cat((total/x.shape[1],state),dim=1),(74,))
        return features,(dict(tanh_state=torch.stack(states,dim=1)) if diagnostic else None)

    def forward(self,x):
        features,_=self.encode(x)
        return self.head(features)


def make(arm,seed,native_coeff,inverse_coeff,device,dtype=torch.float32):
    if arm not in ARMS:raise ValueError(arm)
    model=TanhNet(arm) if arm.startswith('tanh_') else CircleNet(arm,native_coeff.cpu(),inverse_coeff.cpu())
    # Reset after constructors, so different constructor RNG consumption cannot
    # silently change the explicitly shared initialization matrices.
    torch.manual_seed(seed)
    model.initialize()
    model=model.to(device=device,dtype=dtype)
    expected=2230 if arm=='tanh_full_bias' else 2194
    assert sum(p.numel() for p in model.parameters())==expected
    return model
