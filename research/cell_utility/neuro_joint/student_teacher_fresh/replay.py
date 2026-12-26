"""One tool session per strategy, without context type or targets in the student view."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256

import numpy as np

from . import bound,generator as d

l,g,check = d.l,d.g,d.check
v,a = l.v,l.a
MAIN = l.f.MAIN
RULES = ("signal","first_compatible")
ARMS = l.ARMS+a.CANDIDATES+RULES
PRIMARY = l.PRIMARY+RULES
DRAWS = 10000


def control(name,text,mentions,budget,take):
    check(name in RULES)
    many = a.policy.flags(text)[2]
    seen = []
    limit = min(len(mentions),budget)
    for j in range(limit):
        row = take(j)
        seen.append(row)
        if any(mentions):
            if j+1==limit or not any(mentions[j+1:]):
                return tuple(i for i,o in enumerate(seen) if o.mentioned)
        elif not many and name=="first_compatible" and a.compatible(row,text):
            return (j,)
    if many:
        return tuple(i for i,o in enumerate(seen) if a.compatible(o,text) and o.full)
    def score(i):
        o = seen[i]
        return int(a.compatible(o,text)),int(o.full>0),o.options
    return (max(range(limit),key=score),)


def act(tools,db,uid,prefix,budget,name,models,tables):
    if name in a.CANDIDATES:
        return v.execute(tools,db,uid,prefix,budget,name,models)
    if name in l.ARMS:
        return l.execute(tools,db,uid,prefix,budget,tables[budget,name])[0]
    session = g.profile(tools,db,uid,prefix)
    check(tuple(session._handles)==g.ordered(prefix))
    chosen = control(name,g.tags(prefix.text),session.mentions,budget,session.take)
    selected,read = session.finish(set(chosen))
    check(selected<=read<=set(prefix.roster) and len(read)<=budget)
    return selected,read,len(prefix.roster)


def doubled(outcome,answers,budget):
    # Count half units exactly. A one-target trial has twice the mass of either blind counterfactual.
    check(1<=len(answers)<=2)
    options = answers*2 if len(answers)==1 else answers
    row = Counter()
    for targets in options:
        row.update(v.metrics(outcome,frozenset(targets),budget))
    check(row["reads"]==2*len(outcome[1]) and row["trials"]==2)
    return row


def panel(tools,db,tasks,tables,models):
    counts = defaultdict(Counter)
    values = defaultdict(list)
    blind = defaultdict(Counter)
    signature = sha256(db.model_dump_json().encode()).digest()
    calls = 0
    for uid,cases in tasks.items():
        check(tuple(cases)==d.KINDS)
        per_owner = Counter()
        for kind,task in cases.items():
            prefix = g.Cut(0,task.request,tuple(db.users[uid].orders),())
            # Resolve every independent strategy before consulting this request's references.
            solved = {(b,name):act(tools,db,uid,prefix,b,name,models,tables)
                      for b in a.BUDGETS for name in ARMS}
            answers = task.answers
            for budget in a.BUDGETS:
                check(solved[budget,"fixed"]==solved[budget,"mention_first"])
                if kind=="blind":
                    check(len(answers)==2 and answers[0]!=answers[1])
                    earliest = min(g.ordered(prefix).index(item[0]) for item in answers)+1
                    seek = 50*int(earliest<=budget)-2*min(budget,earliest)
                    upper = max(seek,0)
                    blind[budget].update(seek=seek,upper=upper,hits=int(earliest<=budget))
                for name in ARMS:
                    outcome = solved[budget,name]
                    row = doubled(outcome,answers,budget)
                    twice = 100*row["correct"]-2*row["reads"]
                    if kind=="blind":
                        check(row["correct"]<=1 and twice<=2*upper)
                        if name=="first_compatible":
                            check(twice==2*seek)
                    counts[budget,name,kind].update(row)
                    calls += len(outcome[1])
                    per_owner[budget,name] += twice
        for key,value in per_owner.items():
            values[key].append(value)
    check(signature==sha256(db.model_dump_json().encode()).digest())
    return counts,values,blind,calls


def stats(data,n):
    check(data["trials"]==2*n and data["reads"]%2==0 and data["refused"]==0)
    check(2*n==sum(data[k] for k in ("correct","not_covered","omitted_after_read","surplus_only")))
    net = F(100*data["correct"]-2*data["reads"],n*200)
    return dict(correct=data["correct"]/(n*2),net=float(net),reads=data["reads"]/(n*2),
                raw={k:data[k]/2 for k in v.FIELDS})


def report(counts,values,blind,calls,n):
    by_budget,paired,paired_by_kind = {},{},{}
    limits = bound.proof()
    check(len(set(ARMS))==29 and len(set(PRIMARY))==15)
    scale = 200*len(d.KINDS)
    draws = np.random.default_rng(26122603).integers(0,n,size=(DRAWS,n),dtype=np.int32)
    total = 0
    for budget in a.BUDGETS:
        table = by_budget[str(budget)] = {}
        totals = {}
        for arm in ARMS:
            by_kind = {}
            all_rows = Counter()
            for kind in d.KINDS:
                data = counts[budget,arm,kind]
                by_kind[kind] = stats(data,n)
                all_rows.update(data)
            total += all_rows["reads"]//2
            row = stats(all_rows,n*len(d.KINDS))
            table[arm] = dict(row,groups=by_kind)
            totals[arm] = np.asarray(values[budget,arm],dtype=np.int64)
            check(len(totals[arm])==n and abs(totals[arm].mean()/scale-row["net"])<1e-12)
        observation = blind[budget]
        limits[str(budget)].update(sample_seek=observation["seek"]/(100*n),
                    sample_upper=observation["upper"]/(100*n),sample_hit=observation["hits"]/(2*n))
        if budget==a.MAX:
            for arm in PRIMARY:
                difference = (totals[MAIN]-totals[arm])/scale
                paired[arm] = v.interval(difference,draws,len(PRIMARY))
                paired_by_kind[arm] = {k:table[MAIN]["groups"][k]["net"]-table[arm]["groups"][k]["net"]
                                       for k in d.KINDS}
    check(total==calls)
    return dict(results=by_budget,paired=paired,by_kind=paired_by_kind,limits=limits,
                all_pass=all(x["positive"] for x in paired.values()),budget=a.MAX,
                comparisons=len(PRIMARY),draws=DRAWS,tool_calls=total,unchanged=True)


def replay(repo,archives,fit,seed,n):
    tools,db_type,tables,models = fit
    db,tasks,inventory = d.generate(repo,archives,db_type,seed,n)
    return dict(inventory=inventory,**report(*panel(tools,db,tasks,tables,models),n))
