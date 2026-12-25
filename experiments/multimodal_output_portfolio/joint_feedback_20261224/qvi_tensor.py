"""Differentiable batched HCSNQ001. Shapes use model, sample, cell, then grid."""
import math
import torch


class Law:
    def __init__(self,p):
        self.p=p
        self.k=(math.sqrt(.25+.0625)-.5)/.0625
        self.m=-math.expm1(-.05)
        self.delta=math.exp(-.05)
        f=lambda n:torch.arange(n,dtype=p.dtype,device=p.device)+.5
        self.scale=2./self.k*(2.*self.k+math.expm1(-2.*self.k))
        z=.05*self.k*f(40)
        self.call=2./self.k*(z+torch.expm1(-z))/self.scale
        self.psi=(-z).exp()*(2.-(-z).exp())
        self.wait=(-.00625*f(8)).exp()
        self.offset=torch.arange(-1,3,device=p.device)
        self.gain=torch.logaddexp(p[:,28:44],torch.zeros_like(p[:,28:44])).reshape(-1,1,8,2)

    def deposit(self,b):
        coord=(.2-b)/.05-.5
        i=coord.floor()
        t=coord-i
        w=torch.stack(((1.-t)**3,3.*t**3-6.*t*t+4.,-3.*t**3+3.*t*t+3.*t+1.,t**3),-1)/6.
        z=b.new_zeros((*b.shape,40))
        return z.scatter(-1,i.long().unsqueeze(-1)+self.offset,w/w.sum(-1,keepdim=True))

    def initial(self,x,a):
        u=torch.cat((x,torch.ones_like(x[:,:,:1])),2)
        b=-.45+.4*(self.p[:,None,68:76]+u@a[:,:48].reshape(-1,8,6).transpose(1,2)).sigmoid()
        if a.shape[1]==48:
            return b,self.deposit(b),b.new_zeros((*b.shape,8)),torch.zeros_like(b)
        if a.shape[1]!=2400:
            raise ValueError("adapter")
        m=(u@a[:,48:].reshape(-1,392,6).transpose(1,2)).reshape(*b.shape,49).softmax(-1)
        return b,m[...,:40],m[...,40:48],m[...,48]

    def tick(self,state,x):
        b,l,h,e=state
        z=self.k*(.2-b)
        psi=(-z).exp()*(2.-(-z).exp())
        v=2.*(b+.0625*self.k)
        r=v+2./self.k*(z+torch.expm1(-z))
        w=h@self.wait
        y=l@self.call+(w*r-h.sum(-1)*v)/self.scale
        j=self.m/(1.-self.delta*psi)*(l@self.psi+w*psi)
        p=self.p
        s=5.*(b+.45)-1.
        d=p[:,None,20:28]-y*self.gain[...,0]+j*self.gain[...,1]+s*p[:,None,44:52]
        d=d+torch.cat((x@p[:,:20].reshape(-1,4,5).transpose(1,2),
                       s[:,:,:4]@p[:,52:68].reshape(-1,4,4).transpose(1,2)),-1)
        target=-.45+.4*d.sigmoid()
        vel=1.5*(target-b)
        new=b+.0125*vel
        # Send each interior flux once across its two adjacent volumes.
        bias=10.*(-.5-vel.unsqueeze(-1))
        flux=.0125*((12.5+bias)*l[...,:-1]-(12.5-bias)*l[...,1:])
        fire=.3125*l[...,0:1]
        exit_mass=.3125*l[...,-1:]
        flow=torch.cat((-fire,flux),-1)-torch.cat((flux,exit_mass),-1)
        active=l+flow+h[...,:1]*self.deposit(new)
        state=new,active,torch.cat((h[...,1:],fire),-1),e+exit_mass.squeeze(-1)
        return state,(torch.stack((y,j),-1),d,target,vel,fire.squeeze(-1))

    def solve(self,x,a,substeps=4,keep=None):
        state=self.initial(x[:,:,0],a)
        rows=[]
        total=0.
        if keep is not None:
            keep.append((state,None))
        for t,u in enumerate(x.unbind(2)):
            for _ in range(substeps):
                state,aux=self.tick(state,u)
                feature=5.*(state[0][:,:,4:]+.45)-1.
                total=total+feature
                if keep is not None:
                    keep.append((state,aux))
            rows.append(torch.cat((total/((t+1)*substeps),feature),-1))
        return torch.stack(rows,2)
