"""Per-response posterior in natural logs. No teacher access at inference."""
import numpy as np

from ...data import require

LOG2 = np.log(2.)


def fixed(a,b):
    return np.logaddexp(a,b)-LOG2


def sequential(a,b,n):
    """Update only the rows still active at this offset. Reset at the next reply."""
    require(a.shape==b.shape==(int(n.sum()),) and np.all(n>0),"response lengths")
    start = n.cumsum()-n
    odds = np.zeros(len(n))
    logp = np.empty_like(a)
    right = np.empty_like(a)
    for position in range(int(n.max())):
        active = np.flatnonzero(n>position)
        ix = start[active]+position
        delta = odds[active]
        normalizer = np.logaddexp(0.,delta)
        right[ix] = np.exp(delta-normalizer)
        logp[ix] = np.logaddexp(a[ix],delta+b[ix])-normalizer
        odds[active] += b[ix]-a[ix]
    return logp,right


def verify(a,b,p,n,task,sizes):
    """Independent per-message totals, then contribution per task and symbol."""
    starts = n.cumsum()-n
    x,y,mix = (-np.add.reduceat(z,starts)/LOG2 for z in (a,b,p))
    charge = 1.-np.log2(1.+np.exp2(-np.abs(x-y)))
    best = np.minimum(x,y)
    error = np.abs(mix-(best+charge))
    require(error.max() < 1.e-7 and np.max(mix-best) <= 1.+1.e-7, "one-bit identity")
    def macro(z):
        return float((np.bincount(task,weights=z)/np.bincount(task,weights=sizes)).mean())
    left = macro(x-best)
    right = macro(y-best)
    extra = macro(charge)
    require(abs(macro(x-mix)-(left-extra))<1.e-9 and
            abs(macro(y-mix)-(right-extra))<1.e-9,"task regret decomposition")
    return dict(left_gain_possible=left,right_gain_possible=right,
                overhead=extra,oracle=macro(best),upper_bound=macro(np.ones(len(n))),
                mean_charge_bits=float(charge.mean()),max_error_bits=float(error.max()),
                left_wins=int((x<y).sum()),right_wins=int((x>y).sum()),ties=int((x==y).sum()))


def compare(rates,domain_index):
    keys = [(pair,k) for pair in ("A","B") for k in ("left","right","fixed")]
    delta = np.column_stack([rates[pair][k]-rates[pair]["online"] for pair,k in keys])
    rng = np.random.default_rng(24122940+domain_index)
    n = len(delta)
    boot = np.empty((20000,len(keys)))
    for i in range(0,len(boot),200):
        boot[i:i+200] = delta[rng.integers(n,size=(200,n))].mean(1)
    lo,hi = np.quantile(boot,[.025/12,1-.025/12],axis=0)
    comparison = {"A":{},"B":{}}
    for j,(pair,k) in enumerate(keys):
        d = delta[:,j]
        comparison[pair][k] = dict(difference=float(d.mean()),interval=[float(lo[j]),float(hi[j])],
                                   passed=bool(lo[j]>0), wins=int((d>0).sum()),
                                   ties=int((d==0).sum()), losses=int((d<0).sum()))
    return comparison
