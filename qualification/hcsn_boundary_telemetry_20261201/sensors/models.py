"""Continuous wall codes, exact LIF event times within each token, and controls."""
import sys
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from finite_link import CELL, RANGE, price


def price_table(name):
    t=np.linspace(0,RANGE,4097)
    if name=="native":
        values=np.array([[price("equity",x),price("credit",x)] for x in t])
        eq=(values[:,0]-values[0,0])/(values[-1,0]-values[0,0])
        loss=(values[:,1]-values[-1,1])/(values[0,1]-values[-1,1])
    elif name=="generic":
        eq=(t/RANGE)**2
        loss=(1.-t/RANGE)**2
    else:
        raise ValueError(name)
    return torch.as_tensor(np.column_stack([eq,loss]),dtype=torch.float32)


def interpolate(x,table):
    z=(x/RANGE).clamp(0.,1.)*(len(table)-1)
    i=z.long().clamp(max=len(table)-2)
    return torch.lerp(table[i],table[i+1],(z-i).unsqueeze(-1))


def event_step(v, trace, drive, step=.2):
    threshold=.5
    v1=drive+(v-drive)*np.exp(-step)
    hit=v1>=threshold
    # Values on the unselected branch must remain finite for torch.where's adjoint.
    d=torch.where(hit, drive,torch.ones_like(drive))
    v0=torch.where(hit,v,torch.zeros_like(v))
    tau=torch.log((d-v0)/(d-threshold))
    residual=step-tau
    v_next=torch.where(hit,-d*torch.expm1(-residual),v1)
    trace=trace*np.exp(-step)+torch.where(hit,torch.exp(-residual),torch.zeros_like(v))
    return v_next,trace,hit


class Surrogate(torch.autograd.Function):
    @staticmethod
    def forward(ctx,x):
        ctx.save_for_backward(x)
        return (x>=0).to(x)
    @staticmethod
    def backward(ctx,g):
        x,=ctx.saved_tensors
        return g/(1+5*x.abs()).square()


class CellEncoder(nn.Module):
    def __init__(self,name,table=None,width=16):
        super().__init__()
        self.name=name
        self.project=nn.Linear(115,width)
        self.bias=nn.Parameter(torch.zeros(width))
        self.restore=nn.Parameter(torch.ones(width))
        self.recruit=nn.Parameter(torch.ones(width))
        self.readout=nn.Linear(2*width,12)
        if table is not None:
            self.register_buffer("table",table)

    def encode(self,seq):
        raw=self.project(seq)
        if self.name=="lif":
            drive=.15+1.7*torch.sigmoid(self.bias-F.softplus(self.restore)*raw+F.softplus(self.recruit))
        else:
            margin=RANGE*torch.sigmoid(raw)
            # Constant receiver asset and homogeneous rescaling of the two notionals.
            wall=CELL.boundary*torch.exp(-margin)
            rx=torch.log(CELL.boundary/wall)
            eq,loss=interpolate(rx,self.table).unbind(-1)
            drive=.15+1.7*torch.sigmoid(self.bias+F.softplus(self.recruit)*loss-F.softplus(self.restore)*eq)
        v=torch.zeros_like(raw[:,0])
        trace=torch.zeros_like(v)
        total=torch.zeros_like(v)
        for token in drive.unbind(1):
            if self.name=="lif":
                v=v*np.exp(-.2)+token*(-np.expm1(-.2))
                s=Surrogate.apply(v-.5)
                v=v*(1-s)
                trace=trace*np.exp(-.2)+s
            else:
                v,trace,_=event_step(v,trace,token)
            total=total+trace
        return torch.cat([total/seq.shape[1],trace],dim=-1)

    def forward(self,x):
        return self.readout(self.encode(x))


class Attention(nn.Module):
    def __init__(self):
        super().__init__()
        width=12
        self.project=nn.Linear(115,width)
        self.pos=nn.Parameter(torch.zeros(20,width))
        self.block=nn.TransformerEncoderLayer(width,3,24,dropout=0.,batch_first=True,norm_first=True)
        self.readout=nn.Linear(2*width,12)
    def encode(self,x):
        z=self.block(self.project(x)+self.pos)
        return torch.cat([z.mean(1),z[:,-1]],dim=1)
    def forward(self,x):
        return self.readout(self.encode(x))


def validate():
    rng=np.random.default_rng(1070)
    x=rng.uniform(0.,RANGE,130)
    costs=[]
    t=price_table("native").double()
    result=interpolate(torch.tensor(x),t).numpy()
    for j,name in enumerate(("equity","credit")):
        y=np.array([price(name,z) for z in x])
        ref=(y-price(name,0.))/(price(name,RANGE)-price(name,0.))
        costs.append(float(abs(result[:,j]-(ref if j==0 else 1-ref)).max()))
    def trajectory(k):
        v=k.new_zeros(1)
        tr=torch.zeros_like(v)
        mask=[]
        scores=[]
        for j in range(23):
            d=1.0+.3*torch.sin(k+j*.21)
            v,tr,hit=event_step(v,tr,d)
            mask.append(bool(hit))
            scores.append(tr)
        return torch.stack(scores).mean()+.2*v,mask
    k=torch.tensor(.43,dtype=torch.double,requires_grad=True)
    out,mask=trajectory(k)
    exact=torch.autograd.grad(out,k)[0].item()
    d=1e-6
    hi,m1=trajectory(k+d)
    lo,m2=trajectory(k-d)
    numeric=((hi-lo)/(2*d)).item()
    assert mask==m1==m2 and 1<sum(mask)<20 and abs(exact-numeric)<1e-7 and abs(exact)>1e-4
    assert max(costs)<2e-6
    return dict(table_max_errors=costs,event_gradient=exact,finite_difference=numeric,actual_hits=sum(mask))
