"""Evaluate locked forecasts, then compare observed reassignments offline."""
from fractions import Fraction as F

import numpy as np

from stream_owner import require
from .fit import DESIGNS,probability


DRAWS = 20000
SEED = 26131224
CONTRASTS = ("local","source","constant")


def summary(a):
    return a.mean(axis=1).mean().item()


def paired(losses):
    diff = np.column_stack([losses["mix"]-losses[k] for k in CONTRASTS])
    rng = np.random.default_rng(SEED)
    ids = rng.integers(0,len(diff),(DRAWS,len(diff)))
    bands = np.quantile(diff[ids].mean(axis=1),[.025/18,1-.025/18],axis=0)
    return {k:dict(delta=float(v.mean()),wins=int((v<0).sum()),losses=int((v>0).sum()),
                   interval=b.tolist()) for k,v,b in zip(CONTRASTS,diff.T,bands.T,strict=True)}


def switching(g,y,alternative,base_turns,opening_turns,other_turns):
    """Equal four trials per task. g is committed without seeing either outcome."""
    n = len(g)
    require(g.shape==y.shape==alternative.shape==(n,4),"pairing")
    require(all(np.isin(a,(0,1)).all() for a in (g,y,alternative)),"flags")
    gap = alternative.astype(int)-y.astype(int)
    chosen = int((g*gap).sum())
    budget = int(g.sum())
    extra = F(budget,4*n)
    gain = F(chosen,4*n)
    average = F(int(gap.sum()),4*n)
    uniform = extra*average
    within = F(sum(int(m.sum())*int(v.sum()) for m,v in zip(g,gap,strict=True)),16*n)
    centered = sum((F(int(s))-extra)*int(d) for s,d in zip(g.flat,gap.flat,strict=True))/(4*n)
    taskwise = sum((F(int(s))-F(int(m.sum()),4))*int(d)
                   for m,v in zip(g,gap,strict=True) for s,d in zip(m,v,strict=True))/(4*n)
    require(gain-uniform==centered and gain-within==taskwise,"switch covariance")
    success = F(int(y.sum()),4*n)
    histogram = np.bincount(g.sum(axis=1).astype(int),minlength=5)
    more = int((opening_turns*g).sum())
    launched = int((other_turns*g).sum())
    skipped = int(((base_turns-opening_turns)*g).sum())
    return dict(count=budget,tasks=n,frequency=histogram.tolist(),extra_per_task=budget/n,
                base=float(success),always=float(success+average),gate=float(success+gain),
                gain=float(gain),saved=int((g*(gap>0)).sum()),lost=int((g*(gap<0)).sum()),
                uniform=float(success+uniform),within=float(success+within),
                delta_uniform=float(centered),delta_within=float(taskwise),
                opening_on_switch=more,second_turns=launched,avoided_original_turns=skipped,
                net_assistant_turns=launched-skipped,launches=4*n+budget,
                break_even=chosen/budget if budget else None,
                net_01=float(gain-extra/100),net_10=float(gain-extra/10))


def reassignment(g,first,next_teacher):
    require([(v["task"],v["trial"]) for v in first]==
            [(v["task"],v["trial"]) for v in next_teacher],"teacher task keys")
    def field(rows,name):
        return np.asarray([v[name] for v in rows],dtype=int).reshape(-1,4)
    one,two = field(first,"success"),field(next_teacher,"success")
    base,prefix,other = field(first,"turns"),field(first,"before"),field(next_teacher,"turns")
    u = [r["bits"] for r in first]
    v = [r["bits"] for r in next_teacher]
    masks = np.array([int.from_bytes(a,"little") if a else -1 for a in u]).reshape(-1,4)
    second = np.array([int.from_bytes(a,"little") if a else -1 for a in v]).reshape(-1,4)
    return {name:dict(switching(g,one,np.roll(two,shift,axis=1),base,prefix,np.roll(other,shift,axis=1)),
                      unequal_masks=int((masks!=np.roll(second,shift,axis=1)).sum()),
                      changed_on_switch=int((g*(masks!=np.roll(second,shift,axis=1))).sum()))
            for shift,name in ((0,"same"),(1,"shift"))}


def panel(first,second,training,known):
    labels = np.asarray([r["success"] for r in first],int).reshape(-1,4)
    targets = [r["bits"] for r in first]
    ok = np.array([b is not None for b in targets]).reshape(-1,4)
    require(ok.any(axis=1).all(),"held task without a request")
    eligible = lambda v:np.where(ok,v,0.).sum(axis=1)/ok.sum(axis=1)
    scores,loss,reroute = {},{},{}
    for design in DESIGNS:
        train = training[design]
        estimates = {}
        for key in ("fitted","moved","constant"):
            model = train[key]
            predictions = [probability(v,model) if v is not None else (0.,False,False) for v in targets]
            p,g,tie = (np.array(v).reshape(-1,4) for v in zip(*predictions,strict=True))
            error = eligible((p-labels)**2)
            estimates[key] = dict(brier=float(error.mean()),ties=int(tie.sum()),below=int(g.sum()),
                                  mean=float(eligible(p).mean()))
            if key=="fitted":
                loss[design] = error
                if design in ("mix","local"):
                    reroute[design] = reassignment(g,first,second)
            if design=="mix" and key=="constant":
                loss[key] = error
        estimates["unseen_masks"] = sum(v is not None and v not in known[design] for v in targets)
        scores[design] = estimates
    counts = dict(tasks=len(first)//4,trials=len(first),successes=int(labels.sum()),rate=summary(labels),
                  total_turns=sum(v["turns"] for v in first),opening=sum(v["before"] for v in first),
                  distinct=len(set(v for v in targets if v is not None)),missing=int((~ok).sum()),
                  empty=targets.count(bytes(3)),feature_bytes=3*int(ok.sum()))
    return dict(counts=counts,forecast=scores,contrasts=paired(loss),switch=reroute)
