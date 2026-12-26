"""Paired forecast risks and finite-sample mean/variance identities."""
import json
from pathlib import Path

import numpy as np

from prefix import DOMAINS, Q
from stream_owner import require
from ..support.dataset import Rows
from ..support.transfer import MODELS
from .samples import CONDITIONS, DESIGNS, seeds

HEADS = ("host","five","structure")
CONTRASTS = dict(swap_wide=(2,3), swap_narrow=(0,1), widen_own=(0,2),
                 widen_swapped=(1,3), both_changes=(0,3))


def reduce_rows(rows):
    # Select on observed structural inputs only. The three frozen models ignore local feedback.
    key = np.column_stack([rows.state,rows.fine,rows.x])
    _, index, inverse = np.unique(key,axis=0,return_index=True,return_inverse=True)
    compact = Rows(*(getattr(rows,field)[index] for field in Rows.__annotations__))
    return compact, inverse.reshape(-1)


def predictions(fits, rows, e, design):
    compact, idx = reduce_rows(rows)
    heads = [MODELS.index(k) for k in HEADS]
    probs = np.empty((len(seeds(design)),2,4,3,len(idx)))
    for i,seed in enumerate(seeds(design)):
        for h in (0,1):
            for j,model in enumerate(fits[seed,h,e]):
                q = model.predict(compact)[0]
                probs[i,h,j] = q[:,heads][idx].T/Q
    return probs


def decompose(probs, y):
    mean = np.mean(probs,axis=(0,1))
    variance = np.var(probs,axis=(0,1))
    mean_error = (mean-y)**2
    draws = ((probs-y)**2).mean(axis=1)
    require(np.max(np.abs(draws.mean(axis=0)-mean_error-variance)) < 1e-11, "Brier identity")
    return draws, np.stack([mean_error,variance])


def risks(fits, groups, design):
    n = int(max(r.task.max() for r in groups.values()))+1
    panels = ("parallel","all")
    volume = {k:np.zeros(n) for k in panels}
    scores = {k:np.zeros((len(seeds(design)),4,3,n)) for k in panels}
    terms = {k:np.zeros((2,4,3,n)) for k in panels}
    for e,rows in groups.items():
        draws, pieces = decompose(predictions(fits,rows,e,design),rows.y)
        for k in panels:
            index = np.eye(n)[rows.task]
            if k == "parallel":
                index *= rows.parallel[:,None]
            scores[k] += draws@index
            terms[k] += pieces@index
            volume[k] += index.sum(axis=0)
    result = {}
    for k in panels:
        mask = volume[k]>0
        count = volume[k][mask]
        result[k] = (scores[k][...,mask]/count, terms[k][...,mask]/count)
    return result


def contrast(scores, terms, i, j):
    gain = scores[:,i]-scores[:,j]
    mean_term, variance_term = terms[:,i]-terms[:,j]
    require(abs(gain.mean()-mean_term-variance_term)<1e-11, "aggregated decomposition")
    return dict(gain=float(gain.mean()),mean_term=float(mean_term),variance_term=float(variance_term),
                improved=float((gain>0).mean()),draw_quantiles=np.quantile(gain,[.025,.5,.975]).tolist())


def headline(scores, terms):
    summary = {}
    for k,head in enumerate(HEADS):
        s, t = scores[:,:,k],terms[:,:,k]
        result = dict(zip(CONDITIONS,s.mean(axis=0).tolist()))
        if head == "host":
            result["contrasts"] = {name:contrast(s,t,i,j) for name,(i,j) in CONTRASTS.items()}
        summary[head] = result
    return summary


def primary(risks_by_domain):
    rng = np.random.default_rng(37912)
    draws = np.zeros(10000)
    groups = {}
    for d,(score,_) in risks_by_domain.items():
        wide = score.mean(axis=0)[:,HEADS.index("host")]
        gap = wide[2]-wide[3]
        n = len(gap)
        draws += (rng.multinomial(n,[1/n]*n,size=len(draws))@gap)/(n*len(DOMAINS))
        groups[d] = dict(tasks=n,improved=int((gap>0).sum()),worse=int((gap<0).sum()))
    return dict(paired_95=np.quantile(draws,[.025,.975]).tolist(),by_task=groups)


def verify(original):
    baseline = Path(__file__).parent.parent/"support"/"result.json"
    old = json.loads(baseline.read_bytes())["results"]
    for scope in old:
        for d,current in original[scope].items():
            prior = old[scope]["overall"] if d == "overall" else old[scope]["domains"][d]
            for h in HEADS:
                for first,now in (("same","same"), ("mixed","both")):
                    delta = prior["models"][first]["brier"][h]-current[h][now]
                    require(abs(delta)<1e-11, "failed replication")


def evaluate(fits,tests):
    report = {}
    for design in DESIGNS:
        data = {d:risks(fits[design,d],tests[d],design) for d in DOMAINS}
        panels = {}
        for scope in ("parallel","all"):
            grouped = {d:tuple(arr.mean(axis=-1) for arr in data[d][scope]) for d in DOMAINS}
            overall = tuple(np.mean(v,axis=0) for v in zip(*grouped.values()))
            panels[scope] = {d:headline(*stats) for d,stats in grouped.items()}
            panels[scope]["overall"] = headline(*overall)
        if design == "original":
            verify(panels)
        if design == "exact":
            panels["primary"] = primary({d:data[d]["parallel"] for d in DOMAINS})
        report[design] = panels
    return report
