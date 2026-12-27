"""Account-balanced cost, exact fee intervals and a worst-domain veto."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import actions as a
from ..student_teacher_crossalerts.score import simplified

t,h,check,HERE = a.t,a.h,a.check,a.HERE
LEVELS = ("C","H")
LABELS = ("gpt","claude","o4","three")
PRIMARY = "1/three"
CONTROLS = ("never","0/three","3/three")+tuple(
    f"{k}/{l}" for k in range(4) for l in LABELS[:3])


def interval(lines):
    # Given constant and slope of each comparator minus candidate, require > 0.
    low,high,closed = F(0),None,True
    for c,m in lines:
        if m>0:
            if -c/m>=low:
                low,closed = -c/m,False
        elif m<0:
            cap = -c/m
            high = cap if high is None else min(high,cap)
        elif c<=0:
            return None
    if high is not None and low>=high:
        return None
    return dict(lower=str(low),inclusive=closed,strict_upper=None if high is None else str(high))


def average(seq):
    return sum(seq,F(0))/len(seq)


def data(episodes):
    rows,cells = defaultdict(lambda:defaultdict(Counter)),{}
    for _,name,sessions in episodes:
        for session in sessions:
            for step in session:
                key = step.context.history
                if key in cells:
                    check(cells[key] is step.prediction)
                cells[key] = step.prediction
                rows[name][key][step.truth] += 1
    owners = sorted(rows)
    counts = [sum(sum(c.values()) for c in rows[u].values()) for u in owners]
    records = {}
    for key,prediction in cells.items():
        rates,positives,negatives = Counter(),[],[]
        totals = Counter()
        for index,name in enumerate(owners):
            sample = rows[name][key]
            totals.update(sample)
            for y,n in sample.items():
                rates[min(y,2)] += F(n,len(owners)*counts[index])
            positives.append(sample[2]+sample[3])
            negatives.append(sample[0]+sample[1])
        records[key] = prediction,totals,rates,positives,negatives
    return counts,records


def summary(samples,index,j,owners,sizes,foreign):
    brier,FPR,op,human,alarm = F(0),0,0,0,F(0)
    errors = [0]*len(owners)
    for pred,n,mass,x,y in samples.values():
        prob,trigger = pred[index][j]
        brier += sum(mass.values())*(1+sum(p*p for p in prob))-2*sum(
            prob[k]*mass[k] for k in range(3))
        if trigger:
            op += n[2]
            human += n[3]
            FPR += n[0]+n[1]
            alarm += sum(mass.values())
        add = y if trigger else [4*cnt for cnt in x]
        for i,c in enumerate(add):
            errors[i] += c
    costs = [F(n,d) for n,d in zip(errors,owners,strict=True)]
    return [brier,FPR,op,human,alarm,sum(sizes),sum(sizes[z] for z in foreign),*costs]


def collapse(rows,never,n,steps):
    means = [average(t) for t in zip(*rows,strict=True)]
    b,fp,op,human,alarm,wire,foreign,*costs = means
    cost = average(costs)
    saved = never-cost
    return dict(brier=b,cost=cost,tp=op+human,op=op,handoff=human,fp=fp,
                fp_per_1000=1000*fp/steps,recall=(op+human)/n,alerts=alarm,
                count=len(rows),account=costs,wire=wire,remote=foreign,saving=saved,
                per_remote=saved/foreign if foreign else None,per_byte=saved/wire)


def contrast(reference,main):
    # Positive difference means the primary candidate saved money.
    changes = [x-y for x,y in zip(reference["account"],main["account"],strict=True)]
    delta = average(changes)
    slope = reference["alerts"]-main["alerts"]
    check(delta==reference["cost"]-main["cost"])
    return (delta,slope),dict(margin=delta,slope=slope,first=str(delta),rate=str(slope),
               wins=sum(v>0 for v in changes),ties=changes.count(0),losses=sum(v<0 for v in changes),
               worst=min(changes),best=max(changes))


def judge(table,never):
    ref = {**table,"never":never}
    main = table[PRIMARY]
    same = table["0/three"]
    lines,report = [],{}
    for name in CONTROLS:
        line,info = contrast(ref[name],main)
        lines.append(line)
        report[name] = info
    weak = main["brier"]<=same["brier"] and main["recall"]>=same["recall"]
    worst = min(c for c,_ in lines)
    report = dict(against=report,cost_interval=interval(lines),margin=worst,
                  auxiliary=weak,passed=weak and worst>0)
    return report,lines


def domain(name,sessions,sizes):
    owners,samples = data(sessions)
    positive = [sum(x[3][i] for x in samples.values()) for i in range(len(owners))]
    never_account = [F(4*n,d) for n,d in zip(positive,owners,strict=True)]
    never = dict(account=never_account,alerts=F(0),cost=average(never_account))
    groups = {k:defaultdict(list) for k in LEVELS}
    for idx,(_,mask,teachers) in enumerate(t.ORDERS):
        remote = [j for j in range(3) if bool(mask&(1<<j))==(name=="airline")]
        k = t.level(name,mask)
        check(k==len(remote))
        label = LABELS[int(teachers[0])] if teachers[0]==teachers[1] else "three"
        for j,key in enumerate(LEVELS):
            wire = sizes[idx] if key=="H" else [92]*3
            groups[key][f"{k}/{label}"].append(summary(samples,idx,j,owners,wire,remote))
    tables = {key:{label:collapse(rows,never["cost"],sum(positive),sum(owners))
                for label,rows in partitions.items()} for key,partitions in groups.items()}
    decision,lines = judge(tables["H"],never)
    older = json.loads((t.previous.HERE/"results.json").read_bytes())
    old = older["domains"][name]["results"]["middle"]
    for k in LEVELS:
        for label in LABELS:
            prior = old[k][label]
            current = tables[k]["3/"+label]
            for attr in ("brier","cost","tp","fp","recall"):
                check(abs(float(current[attr])-prior[attr])<1e-9)
    for table in tables.values():
        for v in table.values():
            del v["account"]
    return dict(owners=len(owners),steps=sum(owners),positive=sum(positive),
                never=never["cost"],comparison=tables,decision=decision),lines


def run(repo):
    raw,times,traces,sizes = a.run(repo)
    lock = (HERE/"actions.json").read_bytes()
    check(json.loads(lock)==raw)
    tick = h.now()
    reports,ls = {},[]
    for name,episodes in traces.items():
        reports[name],lines = domain(name,episodes,sizes)
        ls.extend(lines)
    passed = all(r["decision"]["passed"] for r in reports.values())
    margin = min(c for c,_ in ls)
    weak = all(r["decision"]["auxiliary"] for r in reports.values())
    result = dict(domains=reports,both=passed,min_margin=margin,prices=interval(ls),
                  paired_auxiliary=weak,lock=sha256(lock).hexdigest())
    return simplified(result),dict(replay=times,score=h.elapsed(tick))


if __name__=="__main__":
    check(len(sys.argv)==3)
    t.deliver(*run(Path(sys.argv[2])))
