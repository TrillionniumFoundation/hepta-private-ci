"""Eight frozen graphs, six common deployments, all paired comparisons retained."""
import json
import numpy as np
import cue as c


def fold(z):
    groups,views = c.topology(z)
    trials = {}
    purity = {name:sum(groups[i]==groups[j] for i,g in enumerate(graph) for j in g).item()
              for name,graph in views.items()}
    for case in c.CASES:
        n,x,bad,period = c.deployment(z,groups,case)
        score = c.increments(n,x)
        outputs = {"local":c.first(c.cumulative(score)[1]>=c.TARGET),
                   "always":np.full((c.REPS,c.CELLS),c.H+1)}
        for name,graph in views.items():
            pooled,verified = c.monitor(score,c.peer_sum(score,graph))
            outputs[name+"-pool"] = pooled
            outputs[name+"-check"] = verified
        trials[case] = {k:c.outcome(t,bad,period) for k,t in outputs.items()}
    return dict(groups=groups.tolist(),learned={k:views[k] for k in ("strong","weak","random")},
                same_group=purity,cases=trials)


def describe(trials):
    summary = {}
    for case,count in zip(c.CASES,(0,16,4,1,4,4)):
        all_folds = [f["cases"][case] for f in trials]
        methods = list(all_folds[0])
        rows = {}
        for method in methods:
            vals = [v[method] for v in all_folds]
            total = [sum(col) for col in zip(*vals)]
            rows[method] = c.rate(total,count,len(all_folds))
        summary[case] = rows
    matched = [f["cases"]["group"] for f in trials]
    checks = {}
    for key in ("weak-check","strong-check"):
        controls = ("local","random-check","dense-check")
        diffs = {name:[c.rate(r[key],4)["gain"]-c.rate(r[name],4)["gain"]
                       for r in matched] for name in controls}
        checks[key] = dict(passed=all(min(v)>0 for v in diffs.values()),fold_deltas=diffs,
                           wins={name:sum(x>0 for x in v) for name,v in diffs.items()})
    return dict(summary=summary,gate=checks)


def run():
    trials = [fold(z) for z in range(c.FOLDS)]
    return dict(folds=trials,**describe(trials),replicates=c.REPS,production=False)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":")))
