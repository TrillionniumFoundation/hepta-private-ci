"""One serving policy per task, with separable historical audit cost."""
import itertools
import json
import math
from pathlib import Path
import sys

import numpy as np

from prefix import root
from .freeze import HERE, matrix
from .score import decide, extract, read_target, readout

FILES = {"op":dict(o4="16bf36840afd8bd3bea253124c93991bc2513090",
                   gpt="ca729ab0e575fb4a85ddbebab49762407017a801"),
         "no-user":dict(o4="825548c770629508762ef02768c9cdfec0f5ff6f",
                        gpt="579ec9f2a70ba0c8ebfa3380b973f0e390c03f70"),
         "no-user-op":dict(o4="3a1020533aefd786bb5c49989cdf1fec418c3bb0",
                           gpt="5b6b0bb19c47861801cdb36d1a08796062d4ed7b")}
ORDER = ("source","local","centered","local_split","centered_split","intercept")
ALPHA = 1/98


def block(episodes, fit, binary):
    rows, tasks, audit = extract(episodes)
    allowed = sorted(set(tasks)-set(fit["keys"][:16]))
    audit.update(missing=len(set(fit["keys"])-set(tasks)), eligible=len(allowed),
                 new_keys=len(set(tasks)-set(fit["keys"])))
    if not allowed:
        raise ValueError("empty stream")
    mask = np.isin(tasks,allowed)
    keys, inv, counts = np.unique(np.asarray(tasks)[mask],return_inverse=True,return_counts=True)
    x,y = matrix(rows)
    z, idx = np.unique(x[mask],axis=0,return_inverse=True)
    target = y[mask,1]
    def error(p):
        return np.bincount(inv,weights=p!=target)/counts
    loss = np.stack([error(decide(readout(binary,fit["models"]["16"][k],z))[idx])
                     for k in ORDER],axis=1)
    audit.update(steps=int(counts.sum()),task_set=root(keys.tolist()),distinct_inputs=len(z),
                 reply=float(1-error(0).mean()),tool=float(1-error(1).mean()),
                 accuracy=dict(zip(ORDER,(1-loss.mean(axis=0)).tolist())))
    return loss,counts,audit


def update(p,loss,alpha=ALPHA):
    w = p*np.exp(-0.5*loss)
    w = w/w.sum(axis=-1,keepdims=True)
    return (1-alpha)*w+alpha*(1-w)/(w.shape[-1]-1)


def route(loss,alpha=ALPHA):
    t,k = loss.shape
    p = np.full(k,1/k)
    weights = np.empty((t,k))
    for i,v in enumerate(loss):
        weights[i] = p
        p = update(p,v,alpha)
    return weights


def best(loss,limit=2):
    """Minimum total loss with exactly j switches, j = 0 through limit."""
    k = loss.shape[1]
    c = np.full((limit+1,k),np.inf)
    c[0] = loss[0]
    for r in loss[1:]:
        altered = np.where(np.eye(k,dtype=bool),np.inf,c[:-1,:,None]).min(axis=1)
        c[1:] = np.minimum(c[1:],altered)
        c += r
    return c.min(axis=1)


def gap_bound(t,k,j):
    return (math.log(k) - j*math.log(ALPHA/(k-1))
            - (t-1-j)*math.log1p(-ALPHA)) / 0.5 + 0.5*t/8


def panel(loss):
    t,k = loss.shape
    p = route(loss)
    expected = float((p*loss).sum())
    dp = best(loss)
    penalties = [gap_bound(t,k,j) for j in range(3)]
    if expected > min(dp+penalties)+1e-9:
        raise ValueError("tracking bound contradiction")
    return dict(tasks=t,expected=1-expected/t,top_one=float(1-loss[np.arange(t),p.argmax(1)].mean()),
                no_share=float(1-(route(loss,0)*loss).sum()/t),
                best_fixed=float(1-dp[0]/t),best_upto_two=float(1-dp.min()/t),
                accuracy_by_exact_switches=(1-dp/t).tolist(),total_loss_bounds=penalties,
                weights_mean=p.mean(axis=0).tolist(),final_serving=p[-1].tolist(),
                fixed=dict(zip(ORDER,(1-loss.mean(axis=0)).tolist())))


def summary(x):
    return dict(mean=float(x.mean()),low=float(x.min()),high=float(x.max()),
                p05=float(np.quantile(x,.05)),p95=float(np.quantile(x,.95)))


def audit_paths(loss,steps,prob,trials=512):
    rng = np.random.default_rng(24122603)
    t,k = loss.shape
    p = np.full((trials,k),1/k)
    correct,queries,units = np.zeros((3,trials))
    for v,n in zip(loss,steps,strict=True):
        # Separate random draws. Neither depends on this task's error.
        selected = np.minimum((rng.random((trials,1)) >= p.cumsum(axis=1)).sum(axis=1),k-1)
        audit = rng.random(trials) < prob
        correct += 1-v[selected]
        queries += n*(1+(k-1)*audit)
        units += audit
        # eta = 0.5 * prob, times the inverse audit propensity.
        p = update(p,np.where(audit[:,None],v,0.0))
    return dict(accuracy=summary(correct/t),audit_rate=summary(units/t),
                calls_per_step=summary(queries/steps.sum()),one_path=float(correct[0]/t),
                active_calls=int(steps.sum()),historical_extra_calls=summary(queries-steps.sum()))


def evaluate(folder,agent,fit,binary):
    data = {}
    for variant,digests in FILES.items():
        episodes, archive = read_target(folder,agent,digests,"_telecom-workflow_"+variant+"_")
        data[variant] = block(episodes,fit,binary)
        data[variant][2]["archive"] = archive
    loss,steps = (np.concatenate([a[i] for a in data.values()]) for i in (0,1))
    perms = {" / ".join(o):panel(np.concatenate([data[v][0] for v in o]))
             for o in itertools.permutations(data)}
    p = route(loss)
    i = 0
    diag = {}
    for variant,(m,_,counts) in data.items():
        a = p[i:i+len(m)]
        diag[variant] = dict(counts,gate=float(1-(a*m).sum()/len(m)),weights=a.mean(axis=0).tolist())
        i += len(m)
    return dict(order=list(ORDER),blocks=diag,primary=panel(loss),permutations=perms,
                best_by_block=float(1-sum(m.sum(axis=0).min() for m,_,_ in data.values())/len(loss)),
                full=audit_paths(loss,steps,1),partial=audit_paths(loss,steps,.25))


def run(folder,model,binary):
    fit = json.loads(Path(model).read_bytes())
    if root(fit) != json.loads((HERE/"adapt_freeze.json").read_bytes())["payload"]:
        raise ValueError("policy changed")
    return {a:evaluate(folder,a,fit,binary) for a in ("o4","gpt")}


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]),indent=2,sort_keys=True,allow_nan=False))
