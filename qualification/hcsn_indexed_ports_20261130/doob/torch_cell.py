"""Differentiable analytic continuation-domain cell. Inputs are PyTorch tensors."""
import torch
from torch import nn
from torch.nn import functional as F


def log_endowment(margin,eta):
    return torch.logaddexp(margin,torch.log1p(eta)-margin)


def dual_drift(margin,eta,noise):
    # Algebraically noise^2 (E' + eta P') / (E + 2 + eta P).
    return noise.square()*torch.tanh(margin-.5*torch.log1p(eta))


def prices(margin,boundary):
    """Co-barrier perpetual equity and put, with absorption/exercise nonpositive margins."""
    x=torch.clamp_min(margin,0.)
    equity=4*boundary*torch.sinh(x/2).square()
    put=torch.where(margin>0,boundary*torch.exp(-x),boundary*(2-torch.exp(torch.clamp_max(margin,0.))))
    return equity,put


def count_tail(margin,eta,noise,horizon,reset,refractory,n):
    """Probability of >=n firings given positive starting/reset distances and fixed parameters.

    Inputs may broadcast. Require n>=1, eta>=0, noise>0 and refractory>=0.
    margin is the positive log(V/B) at the start of a forecast window.
    """
    if not isinstance(n,int) or n<1:
        raise ValueError('n must be a positive integer')
    active=horizon-(n-1)*refractory
    safe_time=torch.where(active>0,active,torch.ones_like(active))
    distance=margin+(n-1)*reset
    sd=noise*torch.sqrt(safe_time)
    running=noise.square()*safe_time
    log_laplace=torch.logaddexp(
        -distance+torch.special.log_ndtr((running-distance)/sd),
        distance+torch.special.log_ndtr((-running-distance)/sd))
    base=torch.log(2+eta)
    tilted=base-log_endowment(margin,eta)+(n-1)*(base-log_endowment(reset,eta))
    return torch.where(active>0,torch.exp(tilted+log_laplace),torch.zeros_like(log_laplace))


class TwoLayerBoundaryPort(nn.Module):
    """First-layer activity changes second-layer contract scale and its default boundary."""
    def __init__(self):
        super().__init__()
        self.first_eta=nn.Parameter(torch.tensor(1.8))
        self.receiver_eta=nn.Parameter(torch.tensor(1.35))
        self.wall_weight=nn.Parameter(torch.tensor(.6))
        self.register_buffer('physical',torch.tensor([.45,1.,.24,.08]))

    def forward(self,first_margin,log_receiver_value):
        a,t,d,refractory=self.physical.unbind()
        prob=count_tail(first_margin,F.softplus(self.first_eta),a,t,d,refractory,1)
        log_wall=self.wall_weight*(prob-.5)
        # The base receiver boundary is one. The coupon and put strike scale with this wall.
        remaining=log_receiver_value-log_wall
        if torch.any(remaining<=0):
            raise ValueError('receiver has already crossed the initial boundary')
        tail=count_tail(remaining,F.softplus(self.receiver_eta),a,t,d,refractory,2)
        return log_wall,tail
