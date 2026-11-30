"""Differentiable time-domain counts using the tabulated full rollover equity contract."""
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F


class RolloverCountCell(nn.Module):
    def __init__(self,table,quadrature=32):
        super().__init__()
        for name in ('knots','equity','slope'):
            key='equity_slope' if name=='slope' and 'slope' not in table else name
            self.register_buffer(name,torch.tensor(table[key],dtype=torch.float64))
        if ('credit' in table)!=('credit_slope' in table):
            raise ValueError('finite-bond credit needs both values and derivatives')
        for name in ('credit','credit_slope'):
            self.register_buffer(name,torch.tensor(table[name],dtype=torch.float64) if name in table else None)
        self.gamma=float(table['gamma'])
        nodes,weights=np.polynomial.legendre.leggauss(quadrature)
        self.register_buffer('u',torch.tensor((nodes+1)/2,dtype=torch.float64))
        self.register_buffer('w',torch.tensor(weights/2,dtype=torch.float64))

    def quotes(self,x):
        if torch.any(x<0) or torch.any(x>self.knots[-1]):
            raise ValueError('requested asset margin is outside the frozen price table')
        left=(torch.searchsorted(self.knots,x.contiguous(),right=True)-1).clamp(0,len(self.knots)-2)
        dx=self.knots[left+1]-self.knots[left]
        t=(x-self.knots[left])/dx
        h00=2*t**3-3*t*t+1
        h10=dx*(t**3-2*t*t+t)
        h01=-2*t**3+3*t*t
        h11=dx*(t**3-t*t)
        def interpolate(value,slope):
            return h00*value[left]+h10*slope[left]+h01*value[left+1]+h11*slope[left+1]
        equity=interpolate(self.equity,self.slope)
        protection=(torch.exp(-self.gamma*torch.log1p(x))/self.gamma if self.credit is None
                    else interpolate(self.credit,self.credit_slope))
        return equity,protection

    def coordinate(self,x,noise,ke,kp):
        if torch.any(x<0) or torch.any(x>self.knots[-1]):
            raise ValueError('asset margin is outside the frozen financial domain')
        e,p=self.quotes(x.unsqueeze(-1)*self.u)
        spatial_variance=noise.square().unsqueeze(-1)+4*(ke.unsqueeze(-1)*e+kp.unsqueeze(-1)*p)
        return x*(self.w/torch.sqrt(spatial_variance)).sum(-1)

    def forward(self,x,d,dead,time,noise,ke,kp,mu,n=1):
        if not isinstance(n,int) or n<1:
            raise ValueError('n must be a positive integer')
        if torch.any(noise<=0) or torch.any(ke<0) or torch.any(kp<0):
            raise ValueError('requires positive base noise and nonnegative gains')
        if torch.any(d<=0) or torch.any(dead<0) or torch.any(time<0):
            raise ValueError('requires a positive reset and nonnegative time and refractory duration')
        immediate=(x<=0) & (time==0) & (n==1)
        z=self.coordinate(torch.clamp_min(x,0.),noise,ke,kp)+(n-1)*self.coordinate(d,noise,ke,kp)
        active=time-(n-1)*dead
        t=torch.where(active>0,active,torch.ones_like(active))
        sd=torch.sqrt(t)
        logf=torch.logaddexp(torch.special.log_ndtr((-z-mu*t)/sd),
                             -2*mu*z+torch.special.log_ndtr((mu*t-z)/sd))
        return torch.where(active>0,torch.exp(logf),immediate.to(logf.dtype))


class RolloverBoundaryPair(nn.Module):
    """A receiving full contract scales its original principal and coupon with its wall."""
    def __init__(self,table):
        super().__init__()
        self.cell=RolloverCountCell(table)
        self.raw_e=nn.Parameter(torch.tensor(-3.67635341,dtype=torch.float64))
        self.raw_p=nn.Parameter(torch.tensor(-4.0083707,dtype=torch.float64))
        self.link=nn.Parameter(torch.tensor(.4,dtype=torch.float64))
        self.register_buffer('params',torch.tensor([.20,.08,1.,.22,-.25],dtype=torch.float64))

    def forward(self,x,v_in_base_wall_units):
        reset,dead,time,noise,mu=self.params.unbind()
        ke,kp=F.softplus(self.raw_e),F.softplus(self.raw_p)
        first=self.cell(x,reset,dead,time,noise,ke,kp,mu,1)
        relative_wall=torch.exp(self.link*(first-.5))
        receiver_margin=v_in_base_wall_units/relative_wall-1
        second=self.cell(receiver_margin,reset,dead,time,noise,ke,kp,mu,2)
        return relative_wall,second
