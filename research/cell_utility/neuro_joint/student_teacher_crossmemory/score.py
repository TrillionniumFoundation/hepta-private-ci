"""Finite-support certificates and identical-cost policy comparisons, after forecast replay."""
from collections import Counter,defaultdict
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from prefix import encoded
from . import actions as a
from ..student_teacher_crossalerts.score import simplified

h,check,p,HERE = a.h,a.check,a.p,a.HERE
FIELDS = ("brier","cost","tp","fp","op_tp","handoff_tp","alert_mass","support")
ARMS = {**{name:(key,) for name,key in zip(h.TEACHERS,p.SINGLE,strict=True)},"three":p.ALL}


def buckets(episodes):
    events = []
    for _,owner,jobs in episodes:
        for session in jobs:
            events.extend((owner,x) for x in session)
    lengths = Counter(owner for owner,_ in events)
    stages = [{} for _ in p.KEYS]
    for uid,event in events:
        state = event.context
        previous = None
        for i,key in enumerate((state.c,state.history,state.roles,state.local)):
            if key not in stages[i]:
                stages[i][key] = (previous,Counter(),Counter(),event.prediction)
            old,counts,mass,_ = stages[i][key]
            check(previous==old)
            counts[event.truth] += 1
            mass[event.truth] += F(1,len(lengths)*lengths[uid])
            previous = key
    return stages


def ceiling(group):
    alarm = cost = positive = F(0)
    available = Counter()
    pairs = []
    for _,counts,w,_ in group.values():
        x,y = w[2]+w[3],w[0]+w[1]
        pairs.append((x,y))
        available["singletons"] += int(sum(counts.values())==1)
        available["conflicts"] += int(bool(x and y))
        if x:
            available["positive_buckets"] += 1
        positive += x
        cost += min(4*x,y)
        if y<4*x:
            available["selected"] += 1
            available["steps"] += sum(counts.values())
            available["tp"] += counts[2]+counts[3]
            available["fp"] += counts[0]+counts[1]
            alarm += x+y
    critical = min(y/x for x,y in pairs if x)
    check(sum(x+y for x,y in pairs)==1)
    check((critical>=4)==(cost==4*positive))
    return dict(entries=len(group),profile=available,first_useful_above=critical,
                sorted_overlap=a.signature(sorted(pairs)),
                cost=cost,never=4*positive,savings=4*positive-cost,alert_mass=alarm)


def summarize(bucket,level,index):
    score,loss,touched = F(0),F(0),F(0)
    op = human = fp = n = present = 0
    for _,counts,weights,forecast in bucket.values():
        probs,warning,known = forecast[index][level]
        total = sum(weights.values())
        positives = weights[2]+weights[3]
        n += sum(counts.values())
        present += int(known)*sum(counts.values())
        score += total*(1+sum(q*q for q in probs))-2*(
            probs[0]*weights[0]+probs[1]*weights[1]+probs[2]*positives)
        if warning:
            loss += total-positives
            touched += total
            op += counts[2]
            human += counts[3]
            fp += counts[0]+counts[1]
        else:
            loss += 4*positives
    return (score,loss,op+human,fp,op,human,touched,F(present,n))


def mean(values):
    return tuple(sum(row,F(0))/len(row) for row in zip(*values,strict=True))


def final(values,never,steps,positive):
    out = dict(zip(FIELDS,values,strict=True))
    saved = never-out["cost"]
    out.update(recall=out["tp"]/positive,saving=saved,fp_per_1000=1000*out["fp"]/steps,
               extra_per_alert=saved/out["alert_mass"] if out["alert_mass"] else None)
    return out


def judge(ret):
    base = ret["front"]["C"]["three"]
    comparator = ret["middle"]["C"]["three"]
    main = ret["middle"]["H"]["three"]
    return (main["cost"]<base["cost"] and main["recall"]>base["recall"] and
            main["brier"]<=base["brier"] and main["cost"]<comparator["cost"] and
            main["saving"]>0)


def evaluate(domain,episodes,previous):
    levels = buckets(episodes)
    maps = dict(zip(p.KEYS,map(ceiling,levels),strict=True))
    check(all(x["cost"]>=y["cost"] for x,y in zip(maps.values(),list(maps.values())[1:])))
    raw = levels[0]
    n = sum(sum(v[1].values()) for v in raw.values())
    pos = sum(v[1][2]+v[1][3] for v in raw.values())
    check(n==previous["steps"] and pos==previous["operations"]+previous["transfers"])
    check(abs(previous["empirical_context_min_cost4"]-float(maps["C"]["cost"]))<1e-9)
    summary = defaultdict(list)
    for index,(_,window,teacher) in enumerate(a.identifiers(domain)):
        for i,buckets_here in enumerate(levels[:-1]):
            row = summarize(buckets_here,i,index)
            check(row[1]>=maps[p.KEYS[i]]["cost"])
            summary[window,p.KEYS[i],teacher].append(row)
    report = {}
    for w in p.WINDOWS:
        report[w] = {}
        for k in p.KEYS[:3]:
            report[w][k] = {}
            for label,teachers in ARMS.items():
                avg = mean([mean(summary[w,k,t]) for t in teachers])
                record = final(avg,maps[k]["never"],n,pos)
                report[w][k][label] = record
                if w=="front" and k=="C":
                    old = previous["versions"]["raw"]["comparison"][label]
                    for name,expected in (("brier","brier"),("cost","cost4"),("tp","tp4"),("fp","fp4")):
                        check(abs(float(record[name])-old[expected])<1e-9)
    exact = a.signature(report)
    limits = {k:{name:str(item[name]) for name in ("cost","never","first_useful_above","savings")}
              for k,item in maps.items()}
    return dict(oracle=maps,exact_limits=limits,results=report,exact=exact,
                positive=pos,steps=n,primary=judge(report))


def run(repo):
    raw = (HERE/"actions.json").read_bytes()
    record,events,replay = a.run(repo)
    check(json.loads(encoded(record))==json.loads(raw))
    tick = h.now()
    controls = json.loads((a.train.prior.HOME/"results.json").read_bytes())["domains"]
    answers = {d:evaluate(d,items,controls[d]) for d,items in events.items()}
    result = dict(verified=a.signature(record),both=all(v["primary"] for v in answers.values()),
                  domains=answers)
    return simplified(result),dict(replay=replay,score=h.elapsed(tick))


if __name__=="__main__":
    check(len(sys.argv)==3)
    results,timing = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(timing,sort_keys=True,indent=2),file=f)
    print(json.dumps(results,sort_keys=True,separators=(",",":")))
