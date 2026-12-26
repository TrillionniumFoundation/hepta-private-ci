"""Model lock then target measurement for the shared-decision transfer experiment."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import bridge as br
from grow_trial import average, dump
from probe_build import studies
from teachers import HERE, require

BUDGETS = tuple(map(str,br.CHECKPOINTS))+("all",)
METHODS = (*br.LABELS,*br.RULES)
CONTROLS = ("frozen","local","raw",*br.RULES)


def evaluate(models, old, new):
    result = {}
    for n, heads in models.items():
        scored = {}
        for name, w in {**heads,**{k:k for k in br.RULES}}.items():
            old_values = average([v.measure(w) for v in old])
            scored[name] = {**new.measure(w), **{"old_"+k:x for k,x in old_values.items()}}
        result[str(n)] = scored
    return result


def combine(rows):
    return {n:{k:average([v[n][k] for v in rows]) for k in METHODS} for n in BUDGETS}


def compare(pool):
    metrics = {}
    for n,row in pool.items():
        flags = {c:row["soft"]["full"]>row[c]["full"] for c in CONTROLS}
        flags["older"] = row["soft"]["old_full"]>=row["frozen"]["old_full"]
        flags["joint"] = all(flags.values())
        metrics[n] = flags
    return metrics


def summary(folds):
    pool = combine(list(folds.values()))
    flags = {k:compare(v) for k,v in folds.items()}
    wins = {n:{k:sum(v[n][k] for v in flags.values()) for k in (*CONTROLS,"older","joint")} for n in BUDGETS}
    return dict(means=pool, wins=wins, gates={k:v["128"] for k,v in flags.items()},
                passed=wins["128"]["joint"]==len(folds))


def learn(training):
    reports, trained = {}, {}
    for key in br.SCENES:
        for h in range(4):
            for i in range(4):
                if h==i:
                    continue
                models,report = br.fit(*br.prep(training,key,h,i))
                trained[key,h,i] = models
                reports[f"{key}_{h}_{i}"] = report
    return reports,trained


def score(train, test, models, target, lock):
    for key in train:
        require(set(train[key].sample).isdisjoint(test[key].sample),"training contamination")
    folds, docs = {}, {}
    for key in br.SCENES:
        detailed = {}
        for h in range(4):
            group = {}
            for i in range(4):
                if h==i:
                    continue
                old, _, held = br.roles(key,h,i)
                group[i] = evaluate(models[key,h,i],[test[k] for k in old],test[held])
            avg = combine(list(group.values()))
            name = f"{key}_{h}"
            folds[name] = avg
            detailed[name] = dict(main={i:r["128"] for i,r in group.items()},series={
                n:{k:[v["full"],v["old_full"]] for k,v in row.items()} for n,row in avg.items()})
        docs["bridge_"+key+".json"] = dump(detailed)
    result = summary(folds)
    result.update(lock=sha256(lock).hexdigest(),files={k:sha256(v).hexdigest() for k,v in docs.items()})
    docs["bridge_score.json"] = dump(result)
    target.mkdir(exist_ok=True,parents=True)
    for name,body in docs.items():
        with (target/name).open("xb") as f:
            f.write(body)


def run(tau,tele,lock,directory=None):
    material = studies(tau,tele)
    train = br.panels(material,0)
    reports,models = learn(train)
    files = ("BRIDGE_PLAN.md","bridge.py","bridge_trial.py","episode_solve.py","probe_build.py","teachers.py",
             "tele_data.py","grow_trial.py","sources.json","tele_sources.json","../overlap.py",
             "../prefix.py","../inputs.json","../moments.py")
    bound = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in files}
    receipt = dump(dict(files=bound,training=reports))
    if directory is None:
        with lock.open("xb") as f:
            f.write(receipt)
        return
    require(receipt==lock.read_bytes(),"reconstructed training")
    score(train,br.panels(material,2),models,directory,receipt)


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
