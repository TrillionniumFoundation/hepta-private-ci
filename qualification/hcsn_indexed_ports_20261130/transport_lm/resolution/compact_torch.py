"""FP64 causal transport of five positive cells and a single refractory mass."""
import math

import torch
from torch import nn

from resolution_physics import BASE, C, DRIFT, H, IDIO, RESET, VAR


class CompactTransport(nn.Module):
    """Accept [batch,time] normalized wall increments; return [batch,time,3] E,P,J.

    Equity lookup is uniformly sampled from the configured pricing curve, starts at
    margin zero, and is normalized at margin .8 by the caller. The put is exact.
    Forward computations and their derivatives use float64. Empty-cell threshold
    and degenerate variance match compact_transport.py.
    """
    def __init__(self,equity_nodes,spacing,gamma):
        super().__init__()
        self.register_buffer('equity_nodes',torch.as_tensor(equity_nodes,dtype=torch.float64))
        self.register_buffer('center',torch.tensor(BASE,dtype=torch.float64))
        middle=(self.center[1:]+self.center[:-1])/2
        self.register_buffer('lower',torch.cat([torch.zeros(1,dtype=torch.float64),middle]))
        # Last entry is a finite placeholder. A separate last-cell mask gives infinite support.
        self.register_buffer('upper',torch.cat([middle,torch.zeros(1,dtype=torch.float64)]))
        self.register_buffer('open_top',torch.arange(5)==4)
        self.register_buffer('reset_moments',torch.tensor([[0,0,1.,0,0],[0,0,RESET,0,0],
                                                         [0,0,RESET**2,0,0]],dtype=torch.float64))
        self.spacing=float(spacing)
        self.gamma=float(gamma)

    def atoms(self,state):
        p,first,second=state.unbind(1)
        active=p>1e-15
        safe_p=torch.where(active,p,1.)
        m=torch.where(active,first/safe_p,self.center)
        m=torch.maximum(m,self.lower)
        m=torch.where(self.open_top,m,torch.minimum(m,self.upper))
        v=torch.clamp_min(second/safe_p-m*m,0.)
        nontrivial=active & (v>1e-14) & (m>self.lower) & (self.open_top | (m<self.upper))
        # Valid denominators on both branches are important for reverse-mode AD.
        vs=torch.where(nontrivial,v,1.)
        hi_gap=torch.where((~self.open_top) & nontrivial,self.upper-m,1.)
        low_a=torch.where(self.open_top,0.,vs/hi_gap)
        a=torch.minimum(m-self.lower,torch.maximum(torch.sqrt(vs),low_a))
        a=torch.where(nontrivial,a,1.)
        b=vs/a
        w=torch.where(active,p,0.)
        wl=torch.where(nontrivial,w*b/(a+b),w)
        wr=torch.where(nontrivial,w*a/(a+b),0.)
        x=torch.cat([torch.where(nontrivial,m-a,m),torch.where(nontrivial,m+b,m)],1)
        return torch.cat([wl,wr],1),x

    def normal_moments(self,mean):
        sd=IDIO*math.sqrt(H)
        lo=(self.lower-mean)/sd
        hi=(self.upper-mean)/sd
        # An infinite endpoint is represented by its limits, avoiding inf*0 gradients.
        hi=torch.where(self.open_top,0.,hi)
        def cdf(z):
            return .5*torch.erfc(-z/math.sqrt(2))
        philo=torch.exp(-.5*lo**2)/math.sqrt(2*math.pi)
        phihi=torch.where(self.open_top,0.,torch.exp(-.5*hi**2)/math.sqrt(2*math.pi))
        mass=torch.where(lo>=0,cdf(-lo)-torch.where(self.open_top,0.,cdf(-hi)),
                         torch.where(self.open_top,1.,cdf(hi))-cdf(lo))
        dphi=philo-phihi
        first=mean*mass+sd*dphi
        second=(mean**2+sd**2)*mass+2*mean*sd*dphi+sd**2*(lo*philo-hi*phihi)
        return torch.stack([mass,first,second],2)

    def step(self,state,held,z):
        w,x=self.atoms(state)
        x=x.unsqueeze(-1)
        m=x+DRIFT*H+C*math.sqrt(H)*z[:,None,None]
        k=2*x/(VAR*H)
        sd=IDIO*math.sqrt(H)
        reflected=torch.exp(-k*m+.5*(k*sd)**2)
        alive=self.normal_moments(m)-reflected.unsqueeze(2)*self.normal_moments(m-k*sd**2)
        hit=.5*torch.erfc(m/(sd*math.sqrt(2)))+reflected*.5*torch.erfc(-(m-k*sd**2)/(sd*math.sqrt(2)))
        future=(w[:,:,None,None]*alive).sum(1)+held[:,None,None]*self.reset_moments
        return future,(w*hit.squeeze(-1)).sum(1)

    def quote(self,state,held):
        w,x=self.atoms(state)
        upper=(len(self.equity_nodes)-1)*self.spacing
        if torch.any((w>0) & (x>upper+1e-10)):
            raise ValueError('A positive-weight margin exceeds the configured equity curve domain.')
        u=torch.clamp(x/self.spacing,0.,len(self.equity_nodes)-1)
        lower=torch.clamp(u.floor().long(),0,len(self.equity_nodes)-2)
        mix=u-lower
        equity=(1-mix)*self.equity_nodes[lower]+mix*self.equity_nodes[lower+1]
        put=torch.exp(-self.gamma*(x-BASE[0]))
        return torch.stack([(w*equity).sum(1),(w*put).sum(1),held],1)

    def forward(self,z,return_states=False):
        if z.ndim!=2 or z.shape[1]<1:
            raise ValueError('Supply [batch,time] wall increments with at least one frame.')
        z=z.to(torch.float64)
        state=self.reset_moments.expand(z.shape[0],-1,-1)
        held=z.new_zeros(z.shape[0])
        quotes,states=[],[]
        for control in z.unbind(1):
            state,held=self.step(state,held,control)
            quotes.append(self.quote(state,held))
            if return_states:
                states.append(state)
        result=torch.stack(quotes,1)
        return (result,torch.stack(states,1)) if return_states else result
