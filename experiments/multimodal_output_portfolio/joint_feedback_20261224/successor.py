"""Differentiable candidate generation with an observed, irrevocable first output."""
import math
import torch
import torch.nn as nn
import torch.nn.functional as F
from switch import phase
from action_metrics import require
from successor_metrics import FEE


class Portfolio(nn.Module):
    def __init__(self,kind):
        super().__init__()
        self.kind=kind
        self.stem=nn.Linear(3072,16,bias=False)
        self.b0=nn.Parameter(torch.full((4,),.8675,dtype=torch.double))
        self.u1=nn.Parameter(.025*torch.eye(4,dtype=torch.double))
        self.b1=nn.Parameter(torch.full((4,),.8675,dtype=torch.double))
        self.choice=nn.Linear(16,5)
        self.revise=nn.Linear(16,5)
        self.mix=nn.Linear(16,16)
        self.extra=nn.Linear(16,16)
        self.feedback=nn.Linear(768,16,bias=False)
        self.tag=nn.Parameter(torch.randn((4,16))*.04)
        self.scales=nn.Parameter(torch.full((2,4),math.log(10.)))
        self.affinity=nn.Parameter(torch.ones(4))
        self.register_buffer('eye',torch.eye(4))

    def evolve(self,h,steps=4):
        if self.kind=='phase':
            return phase(torch,h,self.b0,self.u1,self.b1,steps=steps)
        require(self.kind=='plain','backbone')
        x,y=h.double().reshape(-1,2,4,2).unbind(1)
        return torch.stack((x+(self.b0-.8675)[None,:,None],
            y+(self.b1-.8675)[None,:,None]+self.u1@x),1).reshape(h.shape).float()

    def constrain(self):
        self.u1.clamp_(-1,1)
        self.b0.clamp_(-4,4)
        self.b1.clamp_(-4,4)
        self.scales.clamp_(math.log(.5),math.log(80.))
        self.affinity.clamp_(-10.,10.)

    def observe(self,q,mean,keys):
        x=F.normalize(q-mean,dim=-1)
        h=self.evolve(self.stem(x.flatten(1)).tanh())
        base=self.mix(h).unflatten(-1,(4,4))+self.eye*2
        a=self.extra(h).unflatten(-1,(4,4))
        c=torch.einsum('njd,tkd->ntjk',x,keys)
        logits=torch.einsum('bntj,ntjk->bntk',torch.stack([base,base+a]).softmax(-1),c)
        logits=logits*self.scales.exp()[:,None,:,None]
        return h,base,c,logits,self.choice(h)

    def after(self,h,base,c,keys):
        # Compute all conditional rows in one pass. Branch i,k never receives a target.
        state=self.evolve((h[:,None,None]+self.tag[:,None]+self.feedback(keys)).tanh(),1)
        mask=torch.eye(5,dtype=torch.bool)[1:,None,:]
        v=self.revise(state).double().masked_fill(mask,-torch.inf).softmax(-1)
        b=base[:,None,None]+self.extra(state).unflatten(-1,(4,4))
        s=torch.einsum('niktj,ntjl->niktl',b.softmax(-1),c)
        overlap=torch.einsum('ikd,tld->iktl',keys,keys)
        return v,s*self.scales[1].exp()[:,None]+overlap*self.affinity[:,None]

    def forward(self,q,mean,keys,valid):
        h,base,c,logit,u=self.observe(q,mean,keys)
        draft,first=logit.double().masked_fill(~valid,-torch.inf).softmax(-1)
        v,s=self.after(h,base,c,keys)
        last=s.double().masked_fill(~valid[:,None,None],-torch.inf).softmax(-1)
        return draft,u.double().softmax(-1),first,v,last


def targets(outputs,y):
    d,u,p,v,s=outputs
    base=d.gather(-1,y[...,None]).squeeze(-1)
    label=y[:,None,None,:,None].expand(*s.shape[:-1],1)
    return base,u,p,v,s.gather(-1,label).squeeze(-1)


def value(base,u,p,v,late,y,w,neutral=False,check=False):
    eye=torch.eye(4,dtype=torch.bool)
    cross=torch.eye(5,dtype=torch.bool)[:,1:]
    mark=torch.arange(p.size(-1))==y[...,None]
    other=torch.where(cross,late[:,:,:,None],base[:,None,None,None])
    t=torch.where(eye[:,None,None],mark[...,None,None],other)
    fee=torch.tensor(FEE,dtype=torch.double)
    cost=40+fee[:,None,None]+torch.cat([torch.ones(1,dtype=torch.double),fee])
    def score(a,b):
        if neutral:
            return a.sum(-1)/8+a.prod(-1)/2-b/256
        return ((1+math.expm1(-1/8)*a).prod(-1)
           +(math.exp(-1)-math.exp(-.5))*a.prod(-1))*torch.exp(torch.as_tensor(b,dtype=torch.double)/256)
    x,z=score(base,33),score(t,cost)
    actions=u[:,1:,None,None]*v
    content=p[...,None]*z
    def combine(root,a,stop,b):
        mean=w@(root*stop+(a*b).sum((1,2,3)))
        return mean if neutral else -mean.log()
    result=combine(u[:,0],actions,x,content)
    if not check:
        return result
    nested=w@(u[:,0]*x+(u[:,1:]*(p*(v*z).sum(-1)).sum(-1)).sum(-1))
    nested=nested if neutral else -nested.log()
    changing_content=combine(u[:,0].detach(),actions.detach(),x,content)
    changing_actions=combine(u[:,0],actions,x.detach(),content.detach())
    return result,nested,changing_actions,changing_content


def separate(parameters,values):
    full,nested,a,b=values
    def grad(z):
        return torch.cat([(g if g is not None else torch.zeros_like(p)).flatten().double()
                   for p,g in zip(parameters,torch.autograd.grad(z,parameters,retain_graph=True,
                       allow_unused=True),strict=True)])
    g=grad(full)
    h=grad(nested)
    x,y=grad(a),grad(b)
    norm=float(g.norm())
    err=float((g-h).abs().max())
    split=float((g-(x+y)).abs().max())
    require(max(err,split)<2e-5*max(1e-4,norm) and min(x.norm(),y.norm())>0,'derivatives')
    return dict(full=norm,route=float(x.norm()),content=float(y.norm()),
         cosine=float(x@y/(x.norm()*y.norm())),nested_error=err,split_error=split,
         coordinates=g.numel(),value_error=float((full-nested).detach().abs()))
