"""Only a history-disjoint extra panel may evaluate all eight sources together."""
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

import numpy as np

from ..corpus import load
from ..fit import SEEDS,stamp
from ..model import check
from ..native_edit.native import Native
from ..reduction.fit import extract
from ..reduction.edit.adapt import assignment
from ..reduction.range.codecs import contract
from .game import FULL,TOL,credit,duplicates,online,replica_summary,weights
from .lock import HERE,ONLINE,freeze
from .panels import STRATA,additional,dialogue_values


def bootstrap(values):
    n = len(values)
    effects = np.column_stack((values[:,FULL],values@weights(FULL)[:8].T))
    check(np.max(abs(effects[:,0]-effects[:,1:].sum(axis=1)))<TOL,"per dialogue")
    rng = np.random.default_rng(2412904)
    sample = np.empty((4000,9))
    for j in range(0,4000,32):
        draw = rng.integers(0,n,(32,n))
        counts = np.stack([np.bincount(v,minlength=n) for v in draw])
        sample[j:j+32] = counts@effects/n
    ci = lambda i,p:np.quantile(sample[:,i],[p,1-p]).tolist()
    return dict(draws=len(sample),overall=ci(0,.025),shares=[ci(i,.025/8) for i in range(1,9)])


def dev_record(q,values):
    v = np.mean(values,axis=0)
    result = credit(v,FULL)
    result.update(dialogues=len(values),baseline=float(q.mean()),corrected=float((q-values[:,FULL]).mean()))
    return result


def gates(prefix_error,record,dev,meta):
    return dict(prefix=prefix_error<TOL,efficiency=record["orders"]["efficiency"]<TOL,
                last=not record["orders"]["last_nonzero"] and record["aggregate"]["shapley"][-1]==0.,
                identity=all(a["original"]==a["identity_merge"] for a in (record["replica"],dev["replica"])),
                overlap=not meta["overlap"],overall=dev["overall"]["utility"]>0.,
                strata=all(v["utility"]>0 for v in dev["strata"].values()))


def evaluate(repo,relay,reduction,compact,native,folder):
    folder = Path(folder)
    source,base,saved,constants,_ = freeze(relay,reduction,compact,native)
    frozen = json.loads((HERE/"frozen.json").read_text())
    check(source==frozen["source"]==json.loads((HERE/"source.json").read_text()),"binding")
    with np.load(folder/"heads.npz",allow_pickle=False) as f:
        archive = {k:f[k] for k in f.files}
    check(stamp(archive)==frozen["stamp"],"weights")
    prior = json.loads((ONLINE/"results.json").read_text())
    now = perf_counter()
    data = load(repo,"train")
    check(data.meta==base["inputs"]==prior["corpus"] and np.array_equal(
          data.histories,saved["histories"]),"train")
    groups = assignment(data)
    test = set(load(repo,"test").histories)
    dev,strata,metadata = additional(repo,set(data.histories),test)
    contract(dev.x)
    core = Native()
    clock = dict(read_compile=perf_counter()-now)
    sizes = np.array([len(np.unique(data.ids[g])) for g in groups])
    games,baselines,held,reference = [],[],[],[]
    for seed in SEEDS:
        start = perf_counter()
        s = str(seed)
        p = {k:np.ascontiguousarray(v,float) for k,v in extract(saved,seed,"mlp").items()}
        hi = constants[s+"_limits"]
        trials,origin = [],[]
        for t,g in enumerate(groups):
            z,q = core.features(data.x[g],p,hi)
            baseline,v = dialogue_values(z,q,data.y[g],data.ids[g],archive[s],t)
            check(len(v)==sizes[t],"weights")
            origin.append(baseline.mean())
            trials.append(v.mean(axis=0))
        games.append(trials)
        baselines.append(origin)
        z,q = core.features(dev.x,p,hi)
        baseline,v = dialogue_values(z,q,dev.y,dev.ids,archive[s])
        held.append(v)
        reference.append(baseline)
        clock[s] = perf_counter()-start
    now = perf_counter()
    record = online(np.mean(games,axis=0),sizes)
    prefix_error = 0.
    for t,(row,baseline) in enumerate(zip(record["targets"],np.mean(baselines,axis=0),strict=True)):
        old = prior["scores"]["sources"][t]
        check(old["dialogues"]==row["dialogues"],"dialogues")
        prefix_error = max(prefix_error,abs(float(baseline)-old["baseline"]),
                           abs(float(baseline)-row["utility"]-old["mixed"]))
    clock["orders"] = perf_counter()-now
    now = perf_counter()
    v,q = np.mean(held,axis=0),np.mean(reference,axis=0)
    extra = dict(overall=dev_record(q,v),interval=bootstrap(v),
                 replica=replica_summary(duplicates(v.mean(axis=0),FULL)),strata={})
    for name in STRATA:
        selected = strata==name
        if selected.any():
            extra["strata"][name] = dev_record(q[selected],v[selected])
    clock["dev"] = perf_counter()-now
    clock["peak_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    clock["fit"] = json.loads((folder/"train.json").read_text())
    (folder/"timing.json").write_text(json.dumps(clock,sort_keys=True,indent=1))
    return dict(stamp=frozen["stamp"],extra=metadata,online=record,dev=extra,
                prefix_error=prefix_error,gates=gates(prefix_error,record,extra,metadata))


if __name__=="__main__":
    print(json.dumps(evaluate(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
