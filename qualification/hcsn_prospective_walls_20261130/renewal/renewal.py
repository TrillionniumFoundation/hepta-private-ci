"""Exact finite-window repeated first passages with a constant within-window contract."""

import math
import torch


def positive_first_passage(horizon, distance, toward, sigma):
    scale = sigma * torch.sqrt(horizon)
    first = torch.exp(torch.special.log_ndtr((toward * horizon - distance) / scale))
    reflected = 2 * toward * distance / sigma.square()
    return first + torch.exp(reflected + torch.special.log_ndtr((-toward * horizon - distance) / scale))


def repeated_hits(horizon, x, toward, sigma, reset, refractory, max_hits, discount=0.0):
    """Return count-tail probabilities and E[sum exp(-discount*t_event)].

    Broadcast physical tensors, with one extra output dimension for n=1,...,max_hits.
    Pass a common integer upper bound across a batch. Distances, sigma and refractory
    must be strictly positive. The last possible event occurs before the endpoint.
    """
    if not isinstance(max_hits, int) or max_hits < 1:
        raise ValueError('max_hits must be a positive integer')
    T, x, c, s, d, rho = torch.broadcast_tensors(horizon, x, toward, sigma, reset, refractory)
    if not all(torch.isfinite(v).all() for v in (T,x,c,s,d,rho)):
        raise ValueError('finite physical parameters required')
    if min(v.min().item() for v in (T,x,s,d,rho)) <= 0 or not math.isfinite(discount) or discount < 0:
        raise ValueError('invalid domain for renewal process')
    if (max_hits*rho < T-1e-12*torch.maximum(T,torch.ones_like(T))).any():
        raise ValueError('count support truncates possible events')
    k = torch.arange(max_hits, dtype=x.dtype, device=x.device)
    t = T.unsqueeze(-1) - rho.unsqueeze(-1) * k
    distance = x.unsqueeze(-1) + d.unsqueeze(-1) * k
    active = t > 0
    safe_t = torch.where(active,t,torch.ones_like(t))
    speed = c.unsqueeze(-1)
    noise = s.unsqueeze(-1)
    tail = torch.where(active,positive_first_passage(safe_t,distance,speed,noise),0.)
    if discount == 0.:
        return tail, tail.sum(-1)
    tilted = torch.sqrt(speed.square() + 2*noise.square()*discount)
    exponent = (speed-tilted)*distance/noise.square() - discount*k*rho.unsqueeze(-1)
    discounted = torch.exp(exponent)*positive_first_passage(safe_t,distance,tilted,noise)
    return tail,torch.where(active,discounted,0.).sum(-1)


def distribution(tails):
    one=torch.ones_like(tails[...,:1]);zero=torch.zeros_like(one)
    return torch.cat((one,tails),-1) - torch.cat((tails,zero),-1)


def contract_window(drive, quotes):
    """Reprice a held contract at reset and output its window count tails and log-wall."""
    h=torch.tanh(drive)
    low=drive.new_tensor(quotes['low']);high=drive.new_tensor(quotes['high'])
    boundary,equity,put=((low+high)/2 + h.unsqueeze(-1)*(high-low)/2).unbind(-1)
    mark=torch.log(boundary/quotes['base_wall'])
    x=.36-mark
    c=.30+.60*(torch.tanh(put/20)-torch.tanh(equity/20))
    const=drive.new_tensor
    tail,_=repeated_hits(const(1.2),x,c,const(quotes['sigma']),const(.20),const(.15),8)
    return tail,mark


def two_layer_loss(drive, quotes):
    """A sampled first cell selects the next true wall; compare exact and mean substitution."""
    first,_=contract_window(drive,quotes)
    counts=torch.arange(first.shape[-1]+1,device=drive.device,dtype=drive.dtype)
    # The log-wall is uniquely determined by the integer message through the second contract.
    second,walls=contract_window(.95*(counts-1.7),quotes)
    event=(distribution(second)*(counts-1.3).square()).sum(-1)
    exact=(distribution(first)*event).sum(-1)
    mean=first.sum(-1)
    substitute,_=contract_window(.95*(mean-1.7),quotes)
    naive=(distribution(substitute)*(counts-1.3).square()).sum(-1)
    return exact,naive,walls
