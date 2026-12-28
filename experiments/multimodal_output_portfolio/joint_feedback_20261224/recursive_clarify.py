"""Homogeneous branch recursion, single-observation tangent and explicit reverse transport."""
import math
import torch
from clarify_control import HIST,require
from soft_control import legal,child
from risk_curve import prefix,charge


def transform(r,x):
    return torch.expm1(r*x)/r if r else x


def inverse(t,v):
    return torch.log1p(t*v)/t if t else v


def aggregate(cost,tau):
    if tau==0:
        val,j=cost.min(-1)
        pi=torch.nn.functional.one_hot(j,cost.size(-1)).double()
        return val,pi,torch.zeros_like(val)
    logp=(-cost/tau).log_softmax(-1)
    pi=logp.exp()
    pen=tau*(pi*(logp+math.log(cost.size(-1)))).sum(-1)
    return (cost*pi).sum(-1)+pen,pi,pen


class Recursive:
    def __init__(self,world):
        self.valid=torch.tensor(world.compatible)
        self.gain=torch.tensor(world.gain,dtype=torch.double)

    def solve(self,p,eta,beta=24.,explicit=True):
        """Return the unnormalized optimized risk and its derivative per unit of event mass."""
        require(p.dtype==torch.double and bool((p>0).all()),'full support')
        partial=self.valid*p[:,None]
        mass=partial.sum(-1)
        den=torch.where(mass>0,mass,1.)
        theta=partial/den[...,None]
        costs={}
        for m,_ in HIST:
            if m not in costs:
                costs[m]=transform(eta[m.bit_count()],charge(m)-self.gain)
        values={}
        adj={}
        plans={}
        answers=[]
        for h in reversed(range(len(HIST))):
            mask,s=HIST[h]
            d=mask.bit_count()
            r=eta[d]
            pay=costs[mask]
            cost=(theta[:,h,None,:]@pay).squeeze(1)
            val,pi,pen=aggregate(cost,math.exp(r*charge(mask))/beta)
            answers.append(pi)
            if explicit:
                g=(pay@pi[...,None]).squeeze(-1)+pen[:,None]
            if d==2:
                values[h]=val
                if explicit:
                    adj[h]=g
                continue
            t=eta[d+1]
            opts=[val]
            gs=[g] if explicit else []
            for j in legal(mask)[1:]:
                nxt=[child(mask,s,j,b) for b in (0,1)]
                z=0.
                der=0.
                for k in nxt:
                    x=inverse(t,values[k])
                    y=transform(r,x)
                    z=z+mass[:,k]*y
                    if explicit:
                        slope=torch.exp((r-t)*x)
                        conditional=y[:,None]+slope[:,None]*(adj[k]-values[k][:,None])
                        der=der+self.valid[:,k]*conditional
                opts.append(z/den[:,h])
                if explicit:
                    gs.append(der)
            val,route,pen=aggregate(torch.stack(opts,-1),math.exp(r*prefix(mask))/beta)
            plans[h]=route
            values[h]=val
            if explicit:
                adj[h]=(torch.stack(gs,-1)*route[:,None]).sum(-1)+pen[:,None]
        risk=mass[:,0]*values[0]
        return risk,adj.get(0),torch.stack(list(reversed(answers)),1),plans

    def objective(self,p,target,w,eta,regular):
        v,g,*_=self.solve(p,eta)
        penalty=-regular*p.gather(1,target[:,None]).squeeze(-1).log()
        return w@(g.gather(1,target[:,None]).squeeze(-1)+penalty)
