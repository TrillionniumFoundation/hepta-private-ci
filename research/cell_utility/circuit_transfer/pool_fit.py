"""Fit only on the fixed replay and calibration records, before the 88-route evaluation."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np

from flex_data import Environment, requests, routes, snapshot, split, training
from pool_dp import TICKS, law, optimize, record
from table_dp import aggregate, execute, solve, validate
from table_trial import digest
from teachers import HERE, NAMES, require


def fit(folder):
    old = json.loads((HERE/"table_lock.json").read_bytes())
    require(all(sha256((HERE/p).read_bytes()).hexdigest() == s
                for p,s in old["files"].items()), "old contract")
    source, exposed = routes(folder)
    cal, held = split(Environment(folder).airports, exposed)
    require(len(cal) == 44 and len(held) == 88, "panels")
    unique = training(source['dedup'])
    _, dedup, costs0 = snapshot(folder, unique)
    _, calibration, costs1 = snapshot(folder, requests(cal))
    index = {case:i for i,case in enumerate(unique)}
    pool = np.concatenate([dedup[[index[r] for r in training(source[k])]] for k in NAMES])
    require((len(dedup), len(pool), len(calibration)) == (294,738,1056), "sources")
    entries = {}
    models = {}
    for group, table, split_price in [('dedup',dedup,200),('pool',pool,200),
                                      ('calibration',calibration,None)]:
        stats = aggregate(table,split_price)
        control = solve(stats,split_price,10)
        require(digest(control) == old['choices'][group]['sha256'], "old mean model")
        pooled, nested, profile = optimize(stats,split_price)
        ref = (control, record(execute(control,table)[0]))
        entries[group] = dict(cut=split_price, profile=profile, n=len(table), arms={})
        for arm, (model,hist) in zip(['risk','local','mean'], [pooled, nested, ref], strict=True):
            net, ok, queries, _ = execute(model,table)
            sample = law(hist)
            require(record(net) == hist and int(ok.sum()) == model.hits
                    and int(queries.sum())+len(table)==sample.calls, "simulate trained policy")
            models[group+'_'+arm] = model
            entries[group]['arms'][arm] = dict(sha256=digest(model), validation=validate(model),
                correct=model.hits, J=str(sample.j()), ticks=hist, queries=sample.calls-sample.n,
                eta_tick=getattr(model,"eta_tick",None))
    files = ("POOL_PLAN.md","table_lock.json","pool_fit.py","pool_dp.py","mixture_bound.py")
    return models, held, dict(files={k:sha256((HERE/k).read_bytes()).hexdigest() for k in files},
                              calls=[costs0,costs1], ticks=list(TICKS), training=entries)


if __name__ == "__main__":
    print(json.dumps(fit(Path(sys.argv[1]))[2], indent=2, sort_keys=True))
