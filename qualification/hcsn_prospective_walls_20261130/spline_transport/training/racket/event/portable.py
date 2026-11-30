"""Tensor implementation of the same four-unit event, suitable for device autograd."""
import numpy as np
import torch
from torch import nn

class FourUnitTensor(nn.Module):
    """Analytic finite image sum. Constants move with this module between devices."""
    def __init__(self, *, dtype=torch.float64):
        super().__init__()
        images=[[[1,0],[0,1]],[[-1,0],[1,1]],[[1,1],[0,-1]],[[-1,-1],[1,0]],[[0,1],[-1,-1]],[[0,-1],[-1,0]]]
        x,w=np.polynomial.legendre.leggauss(16)
        for name,value in [('images',images),('sign',[1,-1,-1,1,1,-1]),('r',-.25*(x+1)),('weight',-.25*w),
                           ('precision',[[4/3,2/3],[2/3,4/3]])]:
            self.register_buffer(name,torch.as_tensor(value,dtype=dtype))
    def forward(self,a,b,correlated):
        # Define the two-sided C1 absorbed continuation; inputs satisfy the documented kernel domain.
        held=(a<=0).any(-1)
        safe=torch.where(held[...,None],torch.ones_like(a),a)
        if correlated:
            images=torch.einsum('mij,...j->...mi',self.images,safe)
            displacement=images-safe.unsqueeze(-2)
            h=b@self.precision
            tilt=(displacement*h.unsqueeze(-2)).sum(-1)
            x,y=(images+b.unsqueeze(-2)).unbind(-1)
            var=1-self.r.square()
            numerator=x[...,None].square()+y[...,None].square()-2*self.r*(x*y)[...,None]
            cdf=torch.special.ndtr(x)*torch.special.ndtr(y)+(self.weight*
                torch.exp(-.5*numerator/var)/(2*torch.pi*var.sqrt())).sum(-1)
            s=(self.sign*torch.exp(tilt)*cdf).sum(-1)
        else:
            survival=torch.special.ndtr(safe+b)-torch.exp(-2*safe*b)*torch.special.ndtr(b-safe)
            s=survival.prod(-1)
        q=(1-s)*(1+s)
        return torch.where(held,torch.ones_like(q),q)
