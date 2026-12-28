"""Score after each independent sandbox closes. Archive calls are never replayed as student actions."""
from collections import Counter,defaultdict
import json
from pathlib import Path
import sys
import numpy as np

from prefix import task_root
from .host import SOURCES,Session,changed,load,check,utterances,HERE
from .policy import SALT,fit,decide

STYLES = ['stop','exhaust','one','all','mention','rule','all_stop','mention_stop','rule_stop']
ARMS = {v:(v,'both') for v in STYLES} | {
    label+'_'+s:(s,label) for label in SOURCES[:2] for s in ('stop','exhaust')}


def summarize(items):
    extras = sum(len(pred-gold) for pred,_,gold in items)
    missed = sum(len(gold-pred) for pred,_,gold in items)
    right = sum(len(gold&pred) for pred,_,gold in items)
    reads = sum(len(seen) for _,seen,_ in items)
    reasons = Counter('unread' if gold-seen else 'missed_read' if gold-pred else
                      'extra' if pred-gold else 'exact' for pred,seen,gold in items)
    return dict(runs=len(items),exact=reasons['exact'],reads=reads,correct_items=right,extra_items=extras,
                missed_items=missed,precision=right/(right+extras) if right+extras else None,
                recall=right/(right+missed),first_failure=dict(reasons))


def group(items,ids):
    trials = defaultdict(list)
    for (k,t),(pred,seen,gold) in zip(ids,items,strict=True):
        trials[(k,t)].append((float(pred==gold),len(seen)))
    tasks = defaultdict(list)
    for (k,t),v in trials.items():
        check(len(v)==4,'incomplete')
        tasks[k].append(np.mean(v,axis=0))
    check(len(tasks)==23 and len(trials)==33,'accounts')
    return np.array([np.mean(tasks[k],axis=0) for k in sorted(tasks)])


def panel(tools,db,episodes,test,weights,salt,first=False):
    ids,teacher,forecasts = [],[],defaultdict(list)
    for ep in episodes:
        k = task_root('retail',ep['task_id'])
        if k not in test:
            continue
        case = test[k]
        ids.append((case.owner,k))
        text = utterances(ep['messages'],first)
        expected = case.target
        for key,(mode,who) in ARMS.items():
            session = Session(tools,db,case.owner,text,salt)
            proposal = decide(mode,weights[who],text,session.mentions,session.take)
            pred,seen = session.finish(proposal)
            check(pred<=seen,"read validation")
            forecasts[key].append((pred,seen,expected))
        attempt = changed([c for m in ep['messages'] if m['role']=='assistant'
                           for c in m.get('tool_calls') or []])
        teacher.append((attempt,expected|attempt,expected))
    stats,rates = {},{}
    for name,v in forecasts.items():
        q = group(v,ids)
        stats[name] = dict(**summarize(v),account_exact=float(q[:,0].mean()),
                           account_reads=float(q[:,1].mean()))
        rates[name] = q
    old = summarize(teacher)
    del old['reads'],old['first_failure']
    check(all(a<=b for (_,a,_),(_,b,_) in zip(forecasts["stop"],forecasts["exhaust"])),"prefix")
    return dict(teacher_attempts=old,arms=stats),rates


def gaps(rows,i):
    delta = {}
    for k,z in rows.items():
        def avg(name,j):
            return z[name][i,j].mean(axis=1)
        better = avg("stop",0)
        if k=='o4':
            delta['o4_vs_rules'] = better-np.maximum(avg('mention',0),avg('rule',0))
        delta[k+'_vs_exhaust'] = better-avg('exhaust',0)+.05
        delta[k+'_read_reduction'] = .90-avg('stop',1)/avg('exhaust',1)
    return delta


def test(rates):
    nominal = gaps(rates,np.arange(23)[None,:])
    rng = np.random.default_rng(24122725)
    boot = gaps(rates,rng.integers(0,23,size=(10000,23)))
    check(len(nominal)==7,'family')
    out = {}
    for key,v in nominal.items():
        lo,hi = np.quantile(boot[key],[.025/7,1-.025/7])
        out[key] = dict(margin=float(v[0]),interval=[float(lo),float(hi)],passed=bool(lo>0))
    return out


def run(repo):
    tools,db,episodes,owners,hold = load(repo)
    weights,profile = fit(tools,db,episodes,owners)
    check(profile==json.loads((HERE/'profile.json').read_bytes()),"fit drift")
    all_scores = {}
    for spec,salt,first in [('recorded',SALT,False),('initial',SALT,True),
                            ('changed_order','retail-search-b',False)]:
        panels,rates = {},{}
        for src in SOURCES:
            panels[src],rates[src] = panel(tools,db,episodes[src],hold,weights,salt,first)
        all_scores[spec] = panels
        if spec=='recorded':
            tests = test(rates)
    for p in SOURCES:
        for k in ("exhaust","gpt_exhaust","claude_exhaust","rule","mention","all"):
            check(all_scores['recorded'][p]['arms'][k]==all_scores['changed_order'][p]['arms'][k],
                  'exhaustive ordering')
    return dict(conditions=all_scores,tests=tests,passed=all(x['passed'] for x in tests.values()))


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
