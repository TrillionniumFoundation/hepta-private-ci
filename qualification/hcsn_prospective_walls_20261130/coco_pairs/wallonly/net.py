"""Two physical population layers with only current log boundary as inter-layer signal."""
from pathlib import Path
import sys
import torch
from torch import nn
from torch.nn import functional as F
from torch.utils.checkpoint import checkpoint
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
from model import PricedCell, GAIN, DT, MU

MODES=('full','no_put','constant')


class Population(nn.Module):
    def __init__(self,width,mode,quotes):
        super().__init__()
        self.mode=mode
        self.recurrence=nn.Linear(width,width,bias=False)
        self.gain_equity=nn.Parameter(torch.full((width,),-1.5))
        self.gain_put=nn.Parameter(torch.full((width,),-1.5),requires_grad=mode!='no_put')
        # Use the same finite-volume table, reset distribution and quote grid as the original study.
        from model import GRID,RESET,transport_spline
        self.register_buffer('grid',torch.as_tensor(GRID,dtype=torch.float32))
        self.register_buffer('reset',torch.as_tensor(RESET,dtype=torch.float32))
        self.register_buffer('kernel',torch.tensor(transport_spline(),dtype=torch.float32))
        self.register_buffer('quotes',torch.tensor(quotes,dtype=torch.float32))

    def forward(self,sequence,mask):
        n,steps,width=sequence.shape
        live=self.reset.expand(n,width,4)
        fired=sequence.new_zeros((n,width));wall=torch.zeros_like(fired)
        q0=self.reset@self.quotes.mean(0)
        equity=q0[0].expand(n,width);put=q0[1].expand(n,width)
        eg=F.softplus(self.gain_equity);pg=F.softplus(self.gain_put)
        def part(inp,valid,live,fired,wall,equity,put):
            emitted=[]
            for t in range(inp.shape[1]):
                keep=valid[:,t,None]
                drive=(inp[:,t]+self.recurrence(wall)+.25*fired).tanh()
                next_wall=torch.log1p(GAIN*drive)
                center=(live@self.grid)/live.sum(-1).clamp_min(1.e-9)
                e=equity if self.mode!='constant' else q0[0]
                p=put if self.mode!='constant' else q0[1]
                force=eg*(e/20).tanh()*(.30-center)
                if self.mode!='no_put':
                    force=force-pg*(p/20).tanh()
                drift=MU-.7*drive+force+(wall-next_wall)/DT
                transition=PricedCell.transfer(self,drift)
                flow=(live.unsqueeze(-1)*transition).sum(-2)
                next_fired=flow[:,:,0]
                next_live=flow[:,:,1:]+fired.unsqueeze(-1)*self.reset
                q=self.quotes[0]+((drive+1)/2)[:,:,None,None]*(self.quotes[1]-self.quotes[0])
                next_equity,next_put=(next_live.unsqueeze(-1)*q).sum(-2).unbind(-1)
                wall=torch.where(keep,next_wall,wall)
                live=torch.where(keep[:,:,None],next_live,live)
                fired=torch.where(keep,next_fired,fired)
                equity=torch.where(keep,next_equity,equity)
                put=torch.where(keep,next_put,put)
                emitted.append(wall)
            return torch.stack(emitted,dim=1),live,fired,wall,equity,put
        emitted=[]
        for t0 in range(0,steps,4):
            args=(sequence[:,t0:t0+4],mask[:,t0:t0+4],live,fired,wall,equity,put)
            if self.training and torch.is_grad_enabled() and getattr(self,'recompute',True):
                values=checkpoint(part,*args,use_reentrant=False,preserve_rng_state=False)
            else:
                values=part(*args)
            out,live,fired,wall,equity,put=values
            emitted.append(out)
        return torch.cat(emitted,dim=1)


class WallTower(nn.Module):
    def __init__(self,image,mode,vocab,quotes):
        super().__init__()
        self.image=image;width=32
        self.encode=nn.Linear(12,width) if image else nn.Embedding(vocab+2,width,padding_idx=0)
        self.pos=nn.Parameter(torch.randn(16 if image else 24,width)*.015)
        self.norm=nn.LayerNorm(width)
        self.first=Population(width,mode,quotes)
        self.link=nn.Linear(width,width,bias=False)
        self.second=Population(width,mode,quotes)
        self.readout=nn.Linear(width,width)

    def forward(self,x):
        mask=torch.ones(x.shape[:2],dtype=torch.bool,device=x.device) if self.image else x!=0
        seq=self.norm(self.encode(x)+self.pos)
        wall_one=self.first(seq,mask)
        wall_two=self.second(self.link(wall_one/GAIN),mask)
        pooled=(mask[:,:,None]*wall_two).sum(1)/(GAIN*mask.sum(1,keepdim=True).clamp_min(1))
        return F.normalize(self.readout(pooled),dim=-1)


class WallPair(nn.Module):
    def __init__(self,mode,vocab,quotes):
        super().__init__()
        if mode not in MODES:raise ValueError(mode)
        self.img=WallTower(True,mode,vocab,quotes)
        self.txt=WallTower(False,mode,vocab,quotes)
