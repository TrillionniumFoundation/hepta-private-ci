"""Exact pooled replay. Evaluate the same frozen action strings under two laws."""
import argparse
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import time
import numpy as np

from .reproduce import check, prepare, read, require, REV
from .shrink import compile_actions, structure

HERE = Path(__file__).parent
ARMS = ("e6","direct_raw","adam_raw")
LAWS = ("learned","independent")


def passes(a,b):
    return dict(mean=a["mean"]>=b["mean"], risk=a["pooled_CVaR95"]<=b["pooled_CVaR95"],
                calls=a["calls"]<=b["calls"], strict=a["J"]>b["J"])


def empirical(rows, weights):
    values = sorted(set().union(*(m["payoff"] for m in rows)))
    mass = np.asarray([[float(m["payoff"].get(r,0)) for r in values] for m in rows])
    payoff = np.array(values,dtype=float)
    means = weights @ np.array([float(m["mean"]) for m in rows])
    calls = weights @ np.array([float(m["calls"]) for m in rows])
    result = []
    for step in range(0,len(weights),128):
        chunk = weights[step:step+128] @ mass
        before = np.cumsum(chunk,axis=1)-chunk
        take = np.minimum(chunk,np.maximum(.05-before,0.))
        result.append(-(take @ payoff)/.05)
    risk = np.concatenate(result)
    return dict(mean=means,calls=calls,pooled_CVaR95=risk,J=means-risk/4-calls/100)


def bootstrap(before, after):
    n = len(before)
    rng = np.random.default_rng(20261225044)
    weights = rng.multinomial(n, np.full(n,1/n),size=4000)/n
    a,b = empirical(before,weights),empirical(after,weights)
    return {k:np.quantile(b[k]-a[k],[.025,.975]).tolist() for k in a}


def scores(w, rows, fresh):
    exact = {arm:w.pool(group,F(1)) for arm,group in rows.items()}
    table = {}
    for arm in ARMS:
        group = {}
        new = arm+"_cut"
        for target, baseline in ((arm,"e6"), (new,"e6"), (new,arm)):
            group[target+"_vs_"+baseline] = passes(exact[target],exact[baseline])
        counts = Counter()
        for old,cut in zip(rows[arm],rows[new],strict=True):
            p,q = w.pool([old],F(1)), w.pool([cut],F(1))
            for k in ("mean","calls","pooled_CVaR95","J"):
                counts[k+("_up" if q[k]>p[k] else "_down" if q[k]<p[k] else "_same")] += 1
        change = {k:w.summary.scalar(exact[new][k]-exact[arm][k]) for k in ("mean","calls","pooled_CVaR95","J")}
        table[arm] = dict(gates=group,paired=dict(counts),difference=change)
        if fresh:
            table[arm]["bootstrap"] = bootstrap(rows[arm],rows[new])
    return dict(comparison=table,point={arm:{k:float(v) for k,v in record.items()}
                                      for arm,record in exact.items()})


def account(impl,model,assets,deltas,publics,fresh):
    counters = Counter()
    stats = {key:Counter() for key in ARMS}
    outcomes = {law:{key+suf:[] for key in ARMS for suf in ("","_cut")} for law in LAWS}
    ctx,actor,own,enum,independent = assets
    w = impl.w
    started = time.process_time()
    clocks = Counter()
    digest = sha256()
    for public in publics:
        t = time.process_time()
        world = w.prepare(ctx,actor,own,enum,public,model,F(1),counters,teacher=False)
        clocks["prepare"] += time.process_time()-t
        policies = {}
        for arm in ARMS:
            t = time.process_time()
            actions = w.actions(world,None,"e6") if arm == "e6" else w.actions(world,deltas[arm])
            clocks["decode"] += time.process_time()-t
            t = time.process_time()
            legal, children = structure(world,actions)
            cut, masks, audit = compile_actions(actions,legal,children)
            clocks["compile_"+arm] += time.process_time()-t
            stats[arm].update(audit)
            policies[arm] = actions
            policies[arm+"_cut"] = cut
            digest.update(len(actions).to_bytes(4,"big")+actions+cut+bytes(masks))
        t = time.process_time()
        # Independent evaluation starts only after all six policies are fixed.
        _,law,post,_ = w.graph(ctx,actor,independent,enum,public,model,world['states'])
        for name,option in [("learned",None),("independent",(law,post))]:
            memo = {}
            for arm,actions in policies.items():
                if actions not in memo:
                    memo[actions] = w.evaluate(world,actions,option)
                outcomes[name][arm].append(memo[actions])
        clocks["evaluate"] += time.process_time()-t
    details = {name:scores(w,rows,fresh) for name,rows in outcomes.items()}
    ok = all(all(row["comparison"]["e6"]["gates"]["e6_cut_vs_e6"].values())
             for row in details.values())
    return dict(counts=dict(counters),worlds=len(publics),policy_identity=digest.hexdigest(),
                compiled={k:dict(v) for k,v in stats.items()},laws=details,passed=ok),dict(
                    phases=dict(clocks),cpu=time.process_time()-started)


def measure(source,checkpoint,root,seed):
    t = time.process_time()
    p,impl = prepare(source,checkpoint,root)
    check(source,root,impl)
    a = time.process_time()-t
    _,model = impl.checked(root)
    ctx,actor,own,enum = impl.context.load_model_context(model)
    extra = read(root,"EVALUATION_LAW.private.json")
    independent = impl.context.load_independent(extra["raw"],extra["n_grid"])
    assets = ctx,actor,own,enum,independent
    delta = {name:np.fromfile(root/(name+".f64le"),dtype="<f8").reshape(3,53) for name in ARMS[1:]}
    results,timing = {},{"training_selection_cpu":a}
    observed = set()
    for split,file in [("train","TRAIN"),("selection","SELECTION"),("test","TEST"),("fresh",None)]:
        publics = (read(source/"results",file+"_PUBLICS.json") if file else
                   impl.w.sample(seed,64,'fresh'))
        keys = [impl.context.canonical({k:v for k,v in r.items() if k!="id"}) for r in publics]
        results[split],timing[split] = account(impl,model,assets,delta,publics,not file)
        results[split]["overlap_prior"] = sum(k in observed for k in keys)
        results[split]["unique"] = len(set(keys))
        observed.update(keys)
        print(split,"complete",flush=True)
    code = {n:sha256((HERE/n).read_bytes()).hexdigest()
            for n in ("reproduce.py","shrink.py","measure.py","PLAN.md")}
    return dict(revision=REV, seed_hex=f"{seed:032x}", code=code,panels=results,
                primary_pass=results["fresh"]["passed"],new_real_users=0,adoptions=0),timing


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("source",type=Path)
    cli.add_argument("checkpoint",type=Path)
    cli.add_argument("out",type=Path)
    args = cli.parse_args()
    seed = bytes.fromhex((HERE/"seed.txt").read_text().strip())
    require(len(seed)==16,"seed")
    args.out.mkdir(exist_ok=False)
    with tempfile.TemporaryDirectory(dir=args.out) as d:
        data,clock = measure(args.source.resolve(),args.checkpoint,Path(d),int.from_bytes(seed,"big"))
    for name, obj in (("results",data),("timing",clock)):
        (args.out/(name+".json")).write_text(json.dumps(obj,indent=2,sort_keys=True,allow_nan=False)+"\n")
