"""Score only nonempty calls, keeping each dialogue intact."""
from collections import Counter,defaultdict
import json
from pathlib import Path
import sys

import numpy as np

from prefix import root
from .copying import dev_files
from .values import HERE,predict,train,signed,walk,events,norm,require

POLICIES = ("backoff","ridge","literal","carry_ridge","primary")


def evaluate_one(context,action,model):
    service,method,fields = action
    proposals = predict(context,service,method,[k for k,v in fields],model)
    available = {norm(v) for _,_,prior in context.prior for _,v in prior}
    stats = {}
    for k,v in fields:
        target = norm(v)
        answers = proposals[k]
        require(answers.keys()==set(POLICIES),"incomplete answer")
        for guess in answers.values():
            require(guess is None or guess in model[0].get(k,{}) or guess in available,
                    "value outside permitted source")
        stats[k] = {policy:(guess is not None,guess==target) for policy,guess in answers.items()}
    return stats


def bootstrap(rates,seed):
    names = ("backoff","literal")
    diff = np.column_stack([np.asarray(rates["primary"])-rates[k] for k in names])
    rng = np.random.default_rng(seed)
    n = len(diff)
    means = np.empty((10000,2))
    for j in range(0,len(means),100):
        means[j:j+100] = diff[rng.integers(0,n,(100,n))].mean(axis=1)
    intervals = np.quantile(means,[.00625,.99375],axis=0)
    return {k:dict(delta=float(diff[:,j].mean()),adjusted=intervals[:,j].tolist(),
                   passed=bool(intervals[0,j]>0)) for j,k in enumerate(names)}


def panel(repo,split,model,ref):
    dev = split=="dev"
    stream = dev_files(repo) if dev else events.data(repo,"test")
    source = HERE.parent if dev else HERE.parents[1]/"dialogue"
    lock = json.loads((source/"results.json").read_bytes())
    counts = {k:Counter(novel_correct=0,full_proposed=0) for k in POLICIES}
    keys = {k:defaultdict(Counter) for k in POLICIES}
    rates = {k:[] for k in POLICIES}
    files,ids = {},[]
    fields = nonempty = novel = first = 0
    for name,sha,items in stream:
        files[name] = sha
        for item in items:
            ids.append(item["dialogue_id"])
            active = 0
            solved = Counter()
            for history,action in walk(item,Counter()):
                if not action[2]:
                    continue
                result = evaluate_one(history,action,model)
                unseen = not set(result).issubset(model[0])
                novel += int(unseen)
                first += int(not history.prior)
                active += 1
                fields += len(result)
                nonempty += 1
                for k,t in counts.items():
                    success = complete = True
                    for key,proposed in result.items():
                        hit,correct = proposed[k]
                        for total in (keys[k][key],t):
                            total["attempts"] += int(hit)
                            total["correct"] += int(correct)
                        success &= correct
                        complete &= hit
                    t["nonempty_correct"] += int(success)
                    t["full_proposed"] += int(complete)
                    t["first_correct"] += int(not history.prior and success)
                    t["novel_correct"] += int(unseen and success)
                    solved[k] += int(success)
            if active:
                for k in POLICIES:
                    rates[k].append(solved[k]/active)
    signed.cache_clear()
    require(files==lock["files"] and root(sorted(ids))==lock["roster" if dev else "test_roster"],
            "changed source")
    totals = ref[split]["cases"]["all"]
    require(fields==totals["fields"] and nonempty==totals["calls"]-totals["empty"] and
            novel==ref[split]["cases"]["novel_key"]["calls"],"sample scope")
    for k,t in counts.items():
        t["wrong"] = t["attempts"]-t["correct"]
        t["abstain"] = fields-t["attempts"]
        t["macro"] = float(np.mean(rates[k]))
        t["proposed_keys"] = sum(v["attempts"]>0 for v in keys[k].values())
        t["keys_above_80"] = sum(5*v["correct"]>4*v["attempts"] for v in keys[k].values())
        t["fraction_above_80"] = t["keys_above_80"]/t["proposed_keys"]
        require(t["nonempty_correct"]+totals["empty"]<=totals["dictionary_complete"],"ceiling")
        if k=="backoff":
            for field,offset in [("attempts",0),("correct",0),("full_proposed",totals["empty"]),
                                 ("nonempty_correct",totals["empty"])]:
                lookup = {"full_proposed":"full_attempt","nonempty_correct":"complete"}.get(field,field)
                require(t[field]+offset==totals["backoff_"+lookup],"reference drift")
    tests = bootstrap(rates,24122687 if dev else 24122688)
    a,b = counts["primary"],counts["backoff"]
    good = a["wrong"]<b["wrong"] and a["nonempty_correct"]>b["nonempty_correct"]
    return dict(dialogues=len(ids),active=len(rates["primary"]),fields=fields,calls=nonempty,
                novel=novel,first=first,stats=counts,paired=tests,point=good,
                passed=good and all(t["passed"] for t in tests.values()))


def evaluate(repo):
    model,info = train(repo)
    require(info==json.loads((HERE/"value_fit.json").read_bytes()),"training diagnostics")
    ref = json.loads((HERE/"results.json").read_bytes())
    return dict(training=root(info),parent=root(ref),
        dev=panel(repo,"dev",model,ref),test=panel(repo,"test",model,ref))


if __name__=="__main__":
    print(json.dumps(evaluate(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
