"""Raw image-patch and caption two-tower controls with a priced four-bin receiver."""
import math
from pathlib import Path
import json

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.special import ndtr
import torch
from torch import nn

GAIN=.2935240822179327; DT=.25; SIG=.23; MU=.08-.02-SIG**2/2
GRID=np.array([.075,.225,.375,.525]); RESET=np.array([0.,.5,.5,0.]); BOUNDS=np.array([0,.15,.30,.45,np.inf]);


def transport_spline():
    axis=np.linspace(-4,4,1025);v=axis[:,None];x=GRID[None,:];scale=SIG*np.sqrt(DT);tilt=np.exp(-2*v*x/SIG**2)
    a=x+v*DT;b=-x+v*DT
    def mass(mean,lo,hi):
        l=(lo-mean)/scale;r=(hi-mean)/scale
        return np.where(l>0,ndtr(-l)-ndtr(-r),ndtr(r)-ndtr(l))
    fired=ndtr(-a/scale)+tilt*ndtr(b/scale)
    bins=[np.maximum(0,mass(a,lo,hi)-tilt*mass(b,lo,hi)) for lo,hi in zip(BOUNDS[:-1],BOUNDS[1:])]
    p=np.stack([fired,*bins],-1).clip(min=0);p/=p.sum(-1,keepdims=True)
    return PchipInterpolator(axis,p,axis=0).c.transpose(1,0,2,3).copy()


class PricedCell(nn.Module):
    def __init__(self,width,cut,quotes):
        super().__init__();self.cut=cut
        self.recurrence=nn.Linear(width,width,bias=False)
        self.gains=nn.Parameter(torch.full((2,width),-1.5),requires_grad=not cut);self.mix=nn.Parameter(torch.tensor([1.,.4,.15,-.15])[:,None].repeat(1,width))
        self.register_buffer('grid',torch.tensor(GRID,dtype=torch.float32));self.register_buffer('reset',torch.tensor(RESET,dtype=torch.float32))
        self.register_buffer('kernel',torch.tensor(transport_spline(),dtype=torch.float32)); self.register_buffer('quotes',torch.tensor(quotes,dtype=torch.float32))

    def transfer(self,drift):
        v=drift.clamp(-4,4); index=torch.floor((v+4)*128).long().clamp(0,1023);u=(v-(-4+index/128))[:,:,None,None]
        a,b,c,d=self.kernel[index].unbind(2);p=(((a*u+b)*u+c)*u+d).clamp_min(0)
        return p/p.sum(-1,keepdim=True)

    def forward(self,seq,mask):
        n,t,d=seq.shape;live=self.reset.expand(n,d,4);refrac=seq.new_zeros(n,d);wall=torch.zeros_like(refrac)
        q0=self.reset@self.quotes.mean(0); equity=q0[0].expand(n,d);put=q0[1].expand(n,d)
        gain=torch.nn.functional.softplus(self.gains)
        out=seq.new_zeros(n,d)
        for ti in range(t):
            active=mask[:,ti,None];drive=(seq[:,ti]+self.recurrence(wall)+.25*refrac).tanh();nextw=torch.log1p(GAIN*drive)
            center=(live@self.grid)/live.sum(-1).clamp_min(1e-9)
            feedback=0. if self.cut else gain[0]*(equity/20).tanh()*(.3-center)-gain[1]*(put/20).tanh()
            drift=MU-.7*drive+feedback+(wall-nextw)/DT
            p=self.transfer(drift);new=(live.unsqueeze(-1)*p).sum(-2);nf=new[:,:,0];nl=new[:,:,1:]+refrac.unsqueeze(-1)*self.reset
            table=self.quotes[0]+((drive+1)/2)[:,:,None,None]*(self.quotes[1]-self.quotes[0]);npv=(nl[:,:,:,None]*table).sum(-2);ne,nput=npv.unbind(-1)
            signal=self.mix[0]*nextw/GAIN+self.mix[1]*nf+self.mix[2]*(ne/20).tanh()+self.mix[3]*(nput/20).tanh()
            out=out+signal*active
            wall=torch.where(active,nextw,wall);refrac=torch.where(active,nf,refrac);live=torch.where(active[:,:,None],nl,live)
            equity=torch.where(active,ne,equity);put=torch.where(active,nput,put)
        return out/mask.sum(1,keepdim=True).clamp_min(1)


class LIF(nn.Module):
    def __init__(self,width):
        super().__init__();self.recurrence=nn.Linear(width,width,bias=False);self.leak=nn.Parameter(torch.ones(width));self.gate=nn.Parameter(torch.zeros(width))
    def forward(self,seq,mask):
        n,t,d=seq.shape;mem=seq.new_zeros(n,d);spk=torch.zeros_like(mem);out=torch.zeros_like(mem)
        for i in range(t):
            keep=mask[:,i,None];v=self.leak.sigmoid()*mem+seq[:,i]+self.recurrence(spk);soft=torch.sigmoid(4*(v-1));s=(v>=1).to(v.dtype)+(soft-soft.detach())
            mem=torch.where(keep,v-s,mem);spk=torch.where(keep,s,spk);out=out+keep*(spk+self.gate.sigmoid()*mem)
        return out/mask.sum(1,keepdim=True).clamp_min(1)


class Tower(nn.Module):
    def __init__(self,mode,arm,vocab,quotes):
        super().__init__();width=32;self.image=mode=='image';self.arm=arm
        self.encode=nn.Linear(12,width) if self.image else nn.Embedding(vocab+2,width,padding_idx=0)
        self.pos=nn.Parameter(torch.randn(16 if self.image else 24,width)*.015);self.norm=nn.LayerNorm(width)
        if arm.startswith('price'):self.body=PricedCell(width,arm=='price_off',quotes)
        elif arm=='lif':self.body=LIF(width)
        elif arm=='transformer':self.body=nn.TransformerEncoderLayer(width,4,64,dropout=0.,activation='gelu',batch_first=True,norm_first=True)
        else:raise ValueError(arm)
        self.readout=nn.Linear(width,width)
    def forward(self,x):
        mask=torch.ones(x.shape[:2],dtype=torch.bool,device=x.device) if self.image else x!=0
        h=self.norm(self.encode(x)+self.pos)
        if self.arm=='transformer':
            safe_mask=mask.clone();safe_mask[:,0]|=~mask.any(1)
            z=self.body(h,src_key_padding_mask=~safe_mask);z=(z*mask[:,:,None]).sum(1)/mask.sum(1,keepdim=True).clamp_min(1)
        else:z=self.body(h,mask)
        return torch.nn.functional.normalize(self.readout(z),dim=-1)


class Pair(nn.Module):
    def __init__(self,arm,vocab,quotes):
        super().__init__();self.img=Tower('image',arm,vocab,quotes);self.txt=Tower('text',arm,vocab,quotes)
