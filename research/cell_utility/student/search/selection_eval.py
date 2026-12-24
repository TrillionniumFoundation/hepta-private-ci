"""Compare special cases of volatile order evidence using independent task-scoped account splits."""
from collections import Counter,defaultdict
from dataclasses import astuple
from fractions import Fraction
from pathlib import Path
import json
import sys
import numpy as np

from prefix import task_root
from .host import SOURCES,HERE,check,Session,utterances
from .policy import SALT,flags
from .evaluate import summarize,group
from .optimal import bound
from .select import read_all,choices,inputs,prepare


def rules(z):
    mentioned = {j for j,v in enumerate(z.seen) if v.mentioned}
    early,late,_ = flags(z.text)
    matches = {j for j,v in enumerate(z.seen)
               if v.title>0 and (early and v.pending or late and v.delivered)}
    return {"mention":mentioned,"rule":mentioned|matches}


def sample(tools,db,episodes,hold,model,salt,first,ref):
    ids,results = [],defaultdict(list)
    candidates = []
    variants = {k:[] for k in ("local","detailed")}
    for ep in episodes:
        key = task_root('retail',ep['task_id'])
        if key not in hold:
            continue
        case = hold[key]
        uid = case.owner
        ids.append((uid,key))
        v = utterances(ep['messages'],first)
        host = Session(tools,db,uid,v,salt)
        z = read_all(host,v)
        proposals = choices(z,model)|rules(z)
        # Close the read-only host before scoring. Use synthetic
        # positions within this trial to compare all selectors.
        _,seen = host.finish(set())
        gold = {i for i,k in enumerate(host._handles) if k in case.target}
        check(len(gold)==len(case.target) and seen.issuperset(case.target),"order roster")
        candidates.append(frozenset(host._handles[i] for i in proposals["exact"]))
        for name,marked in proposals.items():
            check(marked<=set(range(len(seen))),"index")
            results[name].append((marked,set(range(len(seen))),gold))
        bits = [int(i in gold) for i in range(len(z.seen))]
        variants["local"].append((inputs(z),bits))
        variants["detailed"].append(([flags(v)+astuple(t) for t in z.seen],bits))
    size = Counter(uid for uid,_ in ids)
    limits = {}
    for k,rows in variants.items():
        limits[k] = {
            "trial":bound([(x,y,Fraction(1)) for x,y in rows]),
            "account":bound([(x,y,Fraction(1,size[uid])) for (x,y),(uid,_) in zip(rows,ids,strict=True)])}
    metrics,rates = {},{}
    for k,records in results.items():
        r = group(records,ids)
        rates[k] = r[:,0]
        metrics[k] = dict(**summarize(records),account_exact=float(r[:,0].mean()),account_reads=float(r[:,1].mean()))
        if k in ("exhaust","mention","rule"):
            check(metrics[k]==ref[k],"baseline")
    return dict(metrics=metrics,limits=limits),rates,candidates


def evaluate(rates,stats):
    rng = np.random.default_rng(24122730)
    draw = rng.integers(0,23,size=(10000,23))
    tests = {}
    for k,panel in rates.items():
        pairs = {}
        for arm in ["rule","exhaust"]:
            u = panel["exact"]-panel[arm]
            z = u[draw].mean(axis=1)
            lo,hi = np.quantile(z,[.025/6,1-.025/6])
            pairs[arm] = dict(delta=float(u.mean()),interval=[float(lo),float(hi)],wins=int((u>0).sum()),
                              losses=int((u<0).sum()),passed=bool(lo>0))
        m = stats[k]['metrics']
        precision = m['exact']['precision']>m['exhaust']['precision']
        tests[k] = dict(precision=precision,pairs=pairs,passed=precision and all(v["passed"] for v in pairs.values()))
    return tests


def run(repo):
    (tools,db,eps,test,model),current = prepare(repo)
    check(current==json.loads((HERE/"select_profile.json").read_bytes()),"model identity")
    reference = json.loads((HERE/"results.json").read_bytes())["conditions"]
    outputs = {}
    changes = {}
    main = {}
    for condition,salt,first in [('recorded',SALT,False),('initial',SALT,True),
                                 ('changed_order','retail-search-b',False)]:
        panels,rates = {},{}
        for key in SOURCES:
            r,s,chosen = sample(tools,db,eps[key],test,model,salt,first,reference[condition][key]["arms"])
            if condition=='recorded':
                main[key] = chosen
            if condition=='changed_order':
                changes[key] = sum(a!=b for a,b in zip(main[key],chosen,strict=True))
                check(r['limits']==outputs['recorded'][key]['limits'],"bound should be invariant")
            panels[key],rates[key] = r,s
        outputs[condition] = panels
        if condition=='recorded':
            tests = evaluate(rates,panels)
    return dict(conditions=outputs,order_flips=changes,tests=tests,passed=all(t['passed'] for t in tests.values()))


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),indent=2,sort_keys=True,allow_nan=False))
