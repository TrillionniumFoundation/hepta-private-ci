"""Isolated evaluator of 48-step choices with immediate binary feedback."""
import numpy as np
from .birth import need

T = 48
LANES = np.arange(1,5)
TYPES = ("fixed","reverse","reshuffle")


def world(seed,n):
    need(n%3==0 and n>0,"balanced cohort")
    rng = np.random.default_rng(seed)
    group = n//3
    rates = np.array([.12,.35,.65,.88])
    permutations = lambda m: np.stack([rng.permutation(rates) for _ in range(m)])
    first = permutations(n)
    p = np.repeat(first[:,None],T,axis=1)
    p[group:2*group,24:] = first[group:2*group,None,::-1]
    for t in range(8,T,8):
        p[2*group:,t:t+8] = permutations(group)[:,None]
    hits = (rng.random(p.shape)<p).astype("i1")
    fee = rng.uniform(.05,.6,p.shape)
    legal = rng.random(p.shape)<.86
    for field in (p,hits,fee,legal):
        field.setflags(write=False)
    return p,hits,fee,legal


def observations(log,choices):
    _,hits,fee,legal = log
    selected = choices[...,None]==LANES
    need(choices.shape==hits.shape[:2] and choices.dtype==np.int8 and
         np.all((choices>=0)&(choices<=4)) and not np.any(selected&~legal),"forbidden action")
    return (selected*hits).sum(axis=2).astype("i1")


def raw(log,choices):
    """Paired selection uses exact integer utility only. No latent probability access."""
    realized = observations(log,choices).astype(np.int64)
    fee = log[2]
    units = np.ldexp(fee,58)
    need(np.array_equal(units,np.floor(units)) and np.all((fee>=.05)&(fee<=.6)),"fee precision")
    charged = (units.astype(np.int64)*(choices[...,None]==LANES)).sum(axis=2)
    ticks = realized*(1<<58)-charged
    return ticks.astype(object).sum(axis=1)


def gate(parent,child):
    """Positive paired gain even after removing any one whole world."""
    need(parent.shape==child.shape and parent.ndim==1 and len(parent)>1,"paired worlds")
    need(all(type(v) is int for v in (*parent,*child)),"fixed-point input")
    delta = child-parent
    return sum(delta)>max(0,max(delta))


def diagnostics(log,choices):
    p,_,fee,legal = log
    mean = np.sum((choices[...,None]==LANES)*(p-fee),axis=2)
    best = np.maximum(0.,np.where(legal,p-fee,-np.inf).max(axis=2))
    return dict(realized=float(sum(raw(log,choices))/(choices.size*(1<<58))),
                opportunity_regret=float(np.mean(best-mean)),active=int(np.count_nonzero(choices)),
                successes=int(observations(log,choices).sum()))


def compare(left,right):
    """Difference of candidate minus reference, per tick, with worlds as paired units."""
    delta = left-right
    n = len(left)
    need(n==len(right) and n>=3 and n%3==0,"comparison dimensions")
    scale = T*(1<<58)
    groups = np.split(delta,3)
    number = max(1,n//8)
    net = sum(delta)
    return dict(net_numerator=str(net),denominator=str(n*scale),per_tick=float(net/(n*scale)),
                worst_single_omission=float((net-max(delta))/((n-1)*scale)),
                wins_ties_losses=[int((delta>0).sum()),int((delta==0).sum()),int((delta<0).sum())],
                by_family={k:float(sum(v)/(len(v)*scale)) for k,v in zip(TYPES,groups,strict=True)},
                worst_eighth=float(sum(sorted(delta)[:number])/(scale*number)),
                raw_delta_per_world=[str(x) for x in delta])
