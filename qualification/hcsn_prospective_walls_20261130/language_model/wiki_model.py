"""Four-layer width-128 continuous boundary and parameter-matched causal controls."""
import torch
from torch import nn
from torch.nn import functional as F
from lm import Hepta
from long_run import reference_table

T=64;V=256;D=128;BANKS=32


class Sender(nn.Module):
    def __init__(self,hidden,outputs):
        super().__init__()
        self.norm=nn.LayerNorm(D)
        self.temporal=nn.Conv1d(D,D,T,groups=D)
        self.ff=nn.Sequential(nn.Linear(D,hidden),nn.GELU(),nn.Linear(hidden,D))
        self.drive=nn.Linear(D,outputs)

    def forward(self,x):
        x=self.norm(x)
        t=self.temporal(F.pad(x.transpose(1,2),(T-1,0))).transpose(1,2)
        return self.drive(x+t+self.ff(x))


class Physical(Hepta):
    def __init__(self,table):
        nn.Module.__init__(self)
        self.sender=Sender(384,BANKS)
        self.mix=nn.Linear(4*BANKS,D)
        self.register_buffer("table",table.reshape(8,8,4).permute(1,0,2).reshape(8,32))


class Spiking(nn.Module):
    def __init__(self):
        super().__init__()
        self.sender=Sender(336,D)
        self.mix=nn.Linear(D,D)
        self.leak=nn.Parameter(torch.full((D,),1.3862943611198906))

    def forward(self,x):
        drive=self.sender(x)
        v=torch.zeros_like(drive[:,0]);leak=self.leak.sigmoid();spikes=[]
        for u in drive.unbind(1):
            v=leak*v+u
            sur=(4*(v-.5)).sigmoid()
            bit=sur+((v>=.5).to(v.dtype)-sur).detach()
            spikes.append(bit);v=v-.5*bit
        return self.mix(torch.stack(spikes,1))


class Attn(nn.Module):
    def __init__(self):
        super().__init__()
        self.n1=nn.LayerNorm(104);self.n2=nn.LayerNorm(104)
        self.qkv=nn.Linear(104,312);self.out=nn.Linear(104,104)
        self.ff=nn.Sequential(nn.Linear(104,416),nn.GELU(),nn.Linear(416,104))

    def forward(self,x):
        b,t,d=x.shape
        q,k,v=self.qkv(self.n1(x)).view(b,t,3,4,26).permute(2,0,3,1,4).unbind(0)
        h=F.scaled_dot_product_attention(q,k,v,is_causal=True)
        x=x+self.out(h.transpose(1,2).contiguous().view(b,t,d))
        return x+self.ff(self.n2(x))


class Big(nn.Module):
    def __init__(self,arm,table):
        super().__init__()
        d=104 if arm=="transformer" else D
        self.embed=nn.Embedding(V,d);self.pos=nn.Parameter(torch.zeros(T,d))
        if arm=="transformer":make=Attn
        elif arm=="lif":make=Spiking
        elif arm in ("physical","hybrid"):make=lambda:Physical(table)
        elif arm=="reference":make=lambda:Physical(reference_table())
        else:raise ValueError(arm)
        self.blocks=nn.Sequential(*[make() for _ in range(4)])
        self.norm=nn.LayerNorm(d);self.head=nn.Linear(d,V)

    def features(self,x):
        return self.norm(self.blocks(self.embed(x)+self.pos[:x.shape[1]]))

    def forward(self,x):
        return self.head(self.features(x))
