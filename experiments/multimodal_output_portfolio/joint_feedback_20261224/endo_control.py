"""Two-date, action-dependent portfolio with the original sixteen-dimensional state."""
import torch
from torch import nn
import numpy as np
from switch import phase
from resource_opt import require,C,aggregate
from downside import Downside,weight,SCALE

STEPS=(0,4,16,32)
SEED=33025


def cases():
    for body in ('phase','residual'):
        for risk in ('forward','fixed'):
            for objective in ('balanced','direct'):
                for drive in ('action','zero'):
                    yield '_'.join((body,risk,objective,drive)),(body,risk,objective,drive)


def reward(q,a,b):
    z=torch.stack([a,b,torch.ones_like(b)],2)
    v=1.-torch.einsum('nki,nkij,nkj->nk',z,q,z)
    load=(a+b)@q.new_tensor(C)
    y=v.sum(1)/8+v.amin(1)/2-(1.+load/16)/256
    return v,y


def delta(geometry,a):
    # The 2 x 2 leading submatrix only contains inner products of the proposals.
    require(geometry.shape==(len(a),4,2,2),'visible dimensions')
    z=torch.stack([a,-torch.ones_like(a)],2)
    return (torch.einsum('nki,nkij,nkj->nk',z,geometry,z).clamp_min(0)+1.e-12).sqrt()


def residual(y,u,p):
    # Same two-layer sequential update order and 28 coordinates as the phase body.
    a,b=y.reshape(-1,2,4,2).unbind(1)
    for _ in range(4):
        drive=p['bias_0']+u@p['U_0'].T
        def update(x,d):
            q,v=x.unbind(2)
            return torch.stack([q+.1*torch.tanh(d-.1*q-v),v+.1*torch.tanh(.1*(q-v))],2)
        a=update(a,drive)
        b=update(b,(a[:,:,0]*.1+.3)@p['U_1'].T+p['bias_1'])
    return torch.stack([a,b],1).flatten(1)


class Controller(nn.Module):
    def __init__(self,bundle,ref,body):
        super().__init__()
        net,p,_=bundle
        self.engine=net.engine
        self.kind=body
        self.body=nn.ParameterDict({k:nn.Parameter(x.detach().clone()) for k,x in p.items()})
        self.adapter=nn.ParameterDict({k:nn.Parameter(net.base.weights[k].detach().clone())
                       for k in ('adapter_w','adapter_b')})
        rng=torch.Generator().manual_seed(SEED)
        self.head=nn.ParameterDict({
            'initial':nn.Parameter(.025*torch.randn(4,16,generator=rng,dtype=torch.double)),
            'late':nn.Parameter(.025*torch.randn(4,16,generator=rng,dtype=torch.double)),
            'early_bias':nn.Parameter(torch.full((4,),-2.5,dtype=torch.double)),
            'late_bias':nn.Parameter(torch.logit(torch.tensor(ref[4:]).clamp(.02,.98))),
            'observe':nn.Parameter(torch.tensor([.7,.3,.3,.3,.3],dtype=torch.double)),
            'offset':nn.Parameter(torch.tensor(-.3,dtype=torch.double))})

    def step(self,x,u,scalar):
        p=self.body
        if self.kind=='residual':
            return residual(x,u,p)
        if scalar:
            from carry_torch import carry
            return ((carry(self.engine,-.2+.1*x.reshape(-1,2,4,2),u,dict(p.items()),
                    steps=4).reshape(-1,16)+.2)*10.)
        return phase(torch,x,p['bias_0'],p['U_1'],p['bias_1'],u,p['U_0'],steps=4)

    def begin(self,x,scalar=False):
        p=self.adapter
        # Preserve the archived adapter's per-channel binary32 linear operation.
        stem=torch.stack([torch.cat([torch.tanh(torch.nn.functional.linear(v[i],
                 p['adapter_w'][i],p['adapter_b'][i])) for i in range(4)]) for v in x]).double()
        h=self.step(stem,stem.new_zeros((len(stem),1)),scalar)
        a=.12*torch.sigmoid(torch.tanh(h)@self.head['initial'].T+self.head['early_bias'])
        return h,a

    def finish(self,h,a,geometry,shock,action,scalar=False):
        d=delta(geometry,a if action else a*0)
        observed=torch.cat([shock[:,None],d],1)
        u=torch.tanh(observed@self.head['observe']+self.head['offset'])[:,None]
        r=self.step(h,u,scalar)
        raw=(1.-a)*torch.sigmoid(torch.tanh(r)@self.head['late'].T+self.head['late_bias'])
        cost=a.new_tensor(C)
        factor=(15-a@cost)/(raw@cost).clamp_min(1.e-12)
        b=raw*factor.clamp_max(1.)[:,None]
        return b,r,u

    def forward(self,x,geometry,shock,action,scalar=False):
        h,a=self.begin(x,scalar)
        b,r,u=self.finish(h,a,geometry,shock,action,scalar)
        return a,b,h,r,u

    def clamp(self):
        with torch.no_grad():
            for k,v in self.body.items():
                c=1. if k.startswith('U_') else 4.
                v.clamp_(-c,c)


def driver(p,y,lam):
    mu=p@y
    return mu-lam*((SCALE*SCALE+p@torch.relu(mu-y).square()).sqrt()-SCALE)


class Utility:
    def __init__(self,q,w,g,ref):
        self.q=torch.tensor(q)
        self.w=torch.tensor(w)
        self.groups=Downside(q,w,g//2,g,'feedback',15.,'forward',1/16)
        self.ref=torch.tensor(ref)
        a=self.ref[:4].expand(len(w),4)
        b=self.ref[4:].expand(len(w),4)
        base,u=reward(self.q,a,b)
        self.anchors={kind:torch.cat([self.w@base,self.combine(u,kind).reshape(1)])
                      for kind in ('forward','fixed')}

    def combine(self,u,kind):
        if kind=='fixed':
            return -torch.logsumexp(self.w.log()-u,0)
        law=self.groups
        mid=[]
        for j in range(2):
            p=(.5+j)/2
            leaves=[]
            for k in range(2):
                ix,child=law.leaf[2*j+k]
                leaves.append(driver(u.new_tensor(child.p),u[ix],weight((p+k)/2,kind)))
            mid.append(driver(u.new_tensor(law.mid[j].p),torch.stack(leaves),weight(p,kind)))
        return driver(u.new_tensor(law.root.p),torch.stack(mid),weight(.5,kind))

    def score(self,a,b,risk,objective):
        q,u=reward(self.q,a,b)
        v=self.combine(u,risk)
        dst=torch.cat([self.w@q,v.reshape(1)])
        base=self.anchors[risk]
        improvement=(dst-base)/(1-base)
        value=improvement[-1] if objective=='direct' else -.01*(torch.logsumexp(
                -improvement/.01,0)-np.log(5.))
        return value,q,u,dst,improvement

    def audit(self,u,log):
        x=u.detach().clone().requires_grad_(True)
        v=self.combine(x,'forward')
        g=torch.autograd.grad(v,x)[0].numpy()
        law=self.groups
        law.log=log
        a,h=law.aggregate(x.detach().numpy())
        law.log=None
        direction=np.sin(np.arange(len(x))+1.)
        step=1.e-6
        fd=(law.aggregate(x.detach().numpy()+step*direction)[0]-
            law.aggregate(x.detach().numpy()-step*direction)[0])/(2*step)
        err=np.array([abs(float(v.detach())-a),abs(g-h).max(),abs(g@direction-fd)])
        require(err[0]<1e-11 and err[1]<1e-11 and err[2]<1.e-8,'recursive derivatives')
        return err
