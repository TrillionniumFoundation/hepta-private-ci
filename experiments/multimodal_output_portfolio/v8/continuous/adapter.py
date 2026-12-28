"""Single-layer extension for v8/kernel/media.Model. V5 source stays unchanged."""
import torch
from torch.nn import functional as F

from renewal import marginal,timed


class ImmediateReset:
    """Mix in before media.Model. Choose 'count' or 'timed' explicitly."""
    clock='timed'
    intervals=(1.,.25,.25)

    def advance(self,z,state,p,j,rng,innovations=None):
        if self.mode!='sampled' or len(state)!=1 or len(self.core.layers)!=1:
            raise ValueError('single dual sampled layer required')
        if self.clock not in ('count','timed'):
            raise ValueError('unknown renewal representation')
        if self.clock=='timed' and (innovations is not None or rng is None):
            raise ValueError('timed paths require a generator, not a V5 noise pair')
        x=z+self.sense(p).tanh()
        a=self.core.layers[0]
        signal=a.norm(x)
        c,v,r,h=(state[0][k] for k in ('content','voltage','adaptation','event'))
        rec,reg=a.channel_gates(torch.cat((signal,c),-1)).sigmoid().chunk(2,-1)
        sp=F.softplus
        mu=(a.drift_bias+a.drift_input(signal).tanh()-sp(a.raw_recovery)*rec*v
            +sp(a.raw_regeneration)*reg*h-r)
        bar=sp(a.raw_boundary)+1e-4
        sigma=sp(a.raw_diffusion)+1e-4
        decay=sp(a.raw_adaptation_decay)
        dt=x.new_tensor(self.intervals[j])
        args=(v,bar,mu,sigma,dt,torch.zeros_like(v))
        if self.clock=='timed':
            path=timed(*args,decay,generator=rng)
            deposits=path.memory
        else:
            if innovations is None:
                noise=dict(gaussian=torch.randn(x.shape,dtype=x.dtype,generator=rng),
                           uniform=torch.rand(x.shape,dtype=x.dtype,generator=rng))
            else:
                noise=innovations[0]
            path=marginal(*args,**noise)
            # Endpoint counts suffice for voltage. Preserve the V5 binary
            # adaptation increment when no hit times were actually drawn.
            deposits=(path.count>0).to(x.dtype)
        hit=(path.count>0).to(x.dtype)
        adaptation=r*(-dt*decay).exp()+sp(a.raw_adaptation)*deposits
        candidate=(a.content_input(signal)+a.content_state(c)).tanh()
        write=1-(1-hit)*(-dt*sp(a.raw_content_rate)).exp()
        content=(1-write)*c+write*candidate
        new=dict(content=content,voltage=path.voltage,adaptation=adaptation,event=hit)
        aux=dict(kernel_log_mass=path.log_density.sum(-1,keepdim=True),
                 count=path.count,deposits=deposits,first_fraction=path.first_fraction)
        return x+a.output(content),[new],aux
