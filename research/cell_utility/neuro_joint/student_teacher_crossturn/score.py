"""Reproduce sealed decisions first. Only then join terminal outcomes for diagnostic slices."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

from prefix import DOMAINS,encoded,task_root
from . import actions as a

h,cell = a.h,a.cell
PRIMARY = ("gpt","claude","o4","reply","rule")


def mean(seq):
    items = list(seq)
    return sum(items,F(0))/len(items)


def predict(p):
    return max(range(3),key=lambda i:p[i])


def scored(options,label):
    n = len(options)
    hit = Counter(predict(q) for q in options)
    return (mean(sum((v-int(i==label))**2 for i,v in enumerate(q)) for q in options),
            F(hit[label],n),tuple(F(hit[j],n) for j in range(3)))


def changed(main,other,y):
    if len(other)==1:
        other = other*3
    if len(other)==9:
        main = [w for w in main for _ in range(3)]
    pairs = [(predict(x),predict(z)) for x,z in zip(main,other,strict=True)]
    return tuple(mean(v[i] for v in [(s!=t,s==y!=t,t==y!=s) for s,t in pairs]) for i in range(3))


def contrast(main,other):
    paired = [c-m for m,c in zip(main,other,strict=True)]
    loo = [(sum(paired)-x)/(len(paired)-1) for x in paired]
    return dict(improvement=mean(paired),wins=sum(x>0 for x in paired),ties=paired.count(0),
                losses=sum(x<0 for x in paired),leave_one_min=min(loo),leave_one_max=max(loo))


def pool(sample,table):
    n = sum(sample.values())
    h.check(n>0)
    return sum(count*table[k] for k,count in sample.items())/n


def evaluate(repo,domain,records):
    eps,_,held = h.inventory(repo,domain)
    labels = {}
    for t,name in enumerate(h.TEACHERS):
        for ep in eps[name]:
            key = task_root(domain,ep["task_id"])
            if key in held:
                labels[t,(key,ep["trial"])] = ep["reward_info"]["reward"]==1
    samples = defaultdict(Counter)
    strata = defaultdict(Counter)
    all_rows = Counter()
    observed = {}
    careers = set()
    for owner,t,key,job in records:
        outcome = "succeeded" if labels[t,key] else "failed"
        careers.add(owner)
        for row in job.actions:
            point = row.bucket,row.truth
            observed[point] = row.frozen
            samples[owner][point] += 1
            all_rows[point] += 1
            strata[outcome][point] += 1
            strata[h.TEACHERS[t]][point] += 1
    h.check(len(samples)>1 and set(h.TEACHERS)<=set(strata))
    forecast = {}
    owners = sorted(samples)
    anchor = {}
    for mode in cell.MODES:
        mapped = {k:scored(row[mode],k[1]) for k,row in observed.items()}
        brier = {k:p[0] for k,p in mapped.items()}
        hit = {k:p[1] for k,p in mapped.items()}
        per_owner = [pool(samples[i],brier) for i in owners]
        anchor[mode] = per_owner
        matrix = [[sum(n*mapped[k][2][j] for k,n in all_rows.items() if k[1]==i)
                   for j in range(3)] for i in range(3)]
        accuracy = pool(all_rows,hit)
        h.check(sum(matrix[i][i] for i in range(3))==accuracy*sum(all_rows.values()))
        forecast[mode] = dict(brier=mean(per_owner),accuracy=mean(pool(samples[i],hit) for i in owners),
            micro_brier=pool(all_rows,brier),micro_accuracy=accuracy,confusion=matrix,
            micro_slices={k:pool(rows,brier) for k,rows in strata.items()})
    h.check(forecast["source"]==forecast["central"])
    comparisons = {}
    for name in cell.MODES:
        if name=="source":
            continue
        stats = contrast(anchor["source"],anchor[name])
        edits = {k:changed(row["source"],row[name],k[1]) for k,row in observed.items()}
        for i,field in enumerate(("changed","gained","lost")):
            stats[field] = sum(n*edits[k][i] for k,n in all_rows.items())
        h.check(stats["gained"]-stats["lost"]==sum(all_rows.values())*(
               forecast["source"]["micro_accuracy"]-forecast[name]["micro_accuracy"]))
        comparisons[name] = stats
    passed = all(comparisons[i]["improvement"]>0 and comparisons[i]["leave_one_min"]>0 for i in PRIMARY)
    exact = json.dumps([forecast,comparisons],default=str,sort_keys=True,separators=(",",":"))
    return dict(metrics=forecast,comparisons=comparisons,primary=passed,
                owners=len(owners),complete_owners=len(careers),labels=sum(all_rows.values()),
                diagnostic_counts={k:sum(v.values()) for k,v in strata.items()},
                exact_summary=sha256(exact.encode()).hexdigest())


def attach(x):
    if type(x) is F:
        return round(float(x),10)
    if type(x) is dict:
        return {k:attach(v) for k,v in x.items()}
    if type(x) in (tuple,list):
        return [attach(v) for v in x]
    return x


def run(repo):
    path = h.HERE/"actions.json"
    raw = path.read_bytes()
    frozen,rows,timing = a.run(repo)
    h.check(json.loads(encoded(frozen))==json.loads(raw))
    tick = h.now()
    both = {d:evaluate(repo,d,rows[d]) for d in DOMAINS}
    result = dict(domains=both,source=sha256(raw).hexdigest(),
                  strict_pass=all(x["primary"] for x in both.values()))
    return attach(result),dict(replay=timing,scoring=h.elapsed(tick))


if __name__=="__main__":
    h.check(len(sys.argv)==3)
    result,times = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(times,sort_keys=True,indent=2),file=f)
    print(json.dumps(result,sort_keys=True,indent=2))
