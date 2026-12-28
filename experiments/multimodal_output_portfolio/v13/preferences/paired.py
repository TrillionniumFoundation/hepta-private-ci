"""Paired exact quadrature over interruptions for a frozen V12 checkpoint.

Run as python3 -B paired.py /path/to/pinned/compiler/root
"""
import hashlib
import json
import sys

import numpy as np
import torch

from feedback import ROOT, RISK, FROZEN, UPDATE, SCALE, CAP, IDX, plan, evaluate, replay, exits, mean_floor

# V12/progressive is first on sys.path after importing feedback.
from portable import load
from experiment import qualities
from native import build
from serve import train


def interval(x, seed=47501314):
    # Both initial preferences for one request stay in one bootstrap block.
    d = x.mean(0)
    rng = np.random.default_rng(seed)
    boot = d[rng.integers(len(d),size=(4000,len(d)))].mean(1)
    return [float(d.mean()), *np.quantile(boot,[.025,.975]).tolist()]


def compare(graph, stop, actual, fitted_quality, code, posterior, anchor_error):
    ideal = plan(graph, stop)
    machine = plan(graph, stop, rounded=True)
    low_high = plan(graph, stop, update=FROZEN)
    methods = {
        "dynamic": machine.policy,
        "replan_current": low_high.policy,
        "always_low": {k: a[[0,0]] for k,a in low_high.policy.items()},
        "always_high": {k: a[[1,1]] for k,a in low_high.policy.items()},
        "midpoint": plan(graph, stop, risk=np.full_like(RISK, RISK.mean())).policy,
        "neutral": plan(graph, stop, risk=None).policy
    }
    delta = ideal.value - machine.value
    if np.min(delta) < -1.e-11 or np.max(delta) > 2*CAP/SCALE+1.e-11:
        raise ArithmeticError("Q32 regret")
    out = dict(clipped=ideal.clipped, compared=ideal.compared,
               max_q32_loss=float(delta.max()), optimal=float(ideal.value.mean()),
               methods={})
    paired = {}
    for name, policy in methods.items():
        fitted = evaluate(graph,stop,policy)
        raw = evaluate(graph,actual,policy,risk=None)
        second = evaluate(graph,actual**2,policy,risk=None)
        if name in ("dynamic","replan_current"):
            external = evaluate(graph,actual,policy)
            occupancy = exits(graph,policy)
            if abs(np.einsum("rnx,xn->rn",occupancy,actual) - raw).max()>1.e-11:
                raise ArithmeticError("forward/backward mismatch")
            paired[name] = fitted, raw, external, occupancy
        score = dict(fitted=float(fitted.mean()), mean_quality=float(raw.mean()),
                     sd_quality=float(np.sqrt(second.mean()-raw.mean()**2)),
                     by_initial=fitted.mean(1).tolist(),
                     initial_switch=int(np.count_nonzero(policy[ROOT]!=ideal.policy[ROOT])),
                     loss=float((ideal.value-fitted).mean()),
                     max_loss=float((ideal.value-fitted).max()),
                     materially_worse=int(np.count_nonzero(ideal.value-fitted>1.e-8)))
        if np.any(ideal.value < fitted-1.e-11):
            raise ArithmeticError("inconsistent optimality")
        out["methods"][name] = score
    d_fit,d_raw,d_ext,d_occ = [x-y for x,y in zip(paired["dynamic"],paired["replan_current"])]
    out["vs_replan"] = {}
    for name,radius in (("unrestricted",None),("nominal",0.),("tv_1pct",.01),("all_truths",1.)):
        take = (np.ones_like(d_fit,dtype=bool) if radius is None else
                (mean_floor(d_occ,fitted_quality,code,posterior,radius,anchor_error)>1.e-12)
                & (d_fit>1.e-12))
        out["vs_replan"][name] = dict(applied=int(take.sum()), fitted=interval(take*d_fit),
                                      external_mean=interval(take*d_raw),
                                      external_nested=interval(take*d_ext))
    return out, machine


def serve_batch(generator, machine, code, seed):
    """Realize one physical service trace per initial state and request, not used for metrics."""
    from plan import PROB
    rng = np.random.default_rng(seed)
    h = hashlib.sha256()
    decisions = expiries = 0
    tiers = list(generator.decoder.tiers())
    for state in range(2):
        for i, c in enumerate(code):
            cur = state
            prob = PROB[rng.integers(len(PROB))]
            def observe(head):
                nonlocal cur
                ok = bool(rng.random() < prob[head])
                cur = int(rng.random() < UPDATE[cur,int(not ok)])
                return ok,cur
            y,x,f,actions = replay(generator.decoder, c, i, state, machine.quotes, generator.call, observe)
            if any(not np.array_equal(v,tiers[m][x[m],c]) for m,v in enumerate(y)):
                raise ArithmeticError("incorrect progressive delivery")
            if actions[0] != machine.policy[ROOT][state,i] or sum(x)+sum(f) > CAP:
                raise ArithmeticError("ledger")
            decisions += len(actions)
            expiries += sum(f)
            h.update(bytes((state,c,*x,*f,len(actions),*actions)))
    return dict(decisions=decisions, expiries=expiries, sha256=h.hexdigest())


@torch.no_grad()
def run(backend, exploratory=False):
    n, anchor_error, seed0 = (512, 1.e-5, 47501330) if exploratory else (1024, 1.e-4, 47501430)
    torch.set_num_threads(1)
    out = dict(n_per_cohort=n, initial="both equiprobable", risk=RISK.tolist(),
               update=UPDATE.tolist(), torch=str(torch.__version__), numpy=np.__version__)
    with build(backend) as (call,_,report):
        out["native"] = report
        g = load(call)
        targets = [q.double().numpy() for q in train.dictionary("cpu")[1]]
        quality = qualities(list(g.decoder.tiers()),targets)[0]
        fitted_quality = -.5*np.log(g.cost)
        out["observed_max_anchor_gap"] = float(abs(quality-fitted_quality).max())
        for j, cohort in enumerate(("seen","heldout")):
            seed = seed0+j
            x,y = train.dataset(n,seed,bool(j),"cpu")
            prob = g.network.net(x,g.network.tables).double().softmax(1).numpy()
            code = prob.argmax(1)
            truth = y[0].reshape(-1,4,8).argmax(-1)[:,:3].numpy() @ [16,4,1]
            stop = -.5*np.log(g.moments(code,prob))
            result, machine = compare(g.graph, stop.clip(0.,1.), quality[:,code,truth], fitted_quality, code, prob, anchor_error)
            result.update(seed=seed, correct=int((truth==code).sum()),
                          execution=serve_batch(g,machine,code,seed+10))
            out[cohort] = result
    return out


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1], '--exploratory' in sys.argv),indent=2,allow_nan=False))
