"""Fit on account-disjoint reservations. Full read audit separate from deployed calls."""
from collections import Counter,defaultdict
from fractions import Fraction
from ..direct_repeated.study import check
from .task import (account_split,reason,acquire,query,truth,floor,play,
                   UNSUPPORTED,FLYING,METHODS)


def sample(fx,keys,reverse):
    return [(k,u) for k,u in sorted(fx.roster.items(),reverse=reverse) if u in keys]


def inspect(fx,user,k):
    why = reason(k)
    case,problem = acquire(fx.tools,user,k,why)
    outcomes = {} if problem else {p:query(fx.tools,p) for p in case.keys}
    target = UNSUPPORTED if problem else truth(case.base,tuple(outcomes.values()))
    if not problem and target==UNSUPPORTED:
        problem = "status"
    return why,case,problem,outcomes,target


def fit(fx,reverse):
    train,held = account_split(fx.accounts)
    check(len(train)==333 and len(held)==167 and not train&held,"accounts")
    totals = Counter()
    observed = {}
    active = set()
    for k,user in sample(fx,train,reverse):
        why,case,problem,answers,target = inspect(fx,user,k)
        active.add(user)
        totals["details"] += 1
        totals["status"] += len(answers)
        totals[target] += 1
        if problem:
            totals["unsupported/"+problem] += 1
        for pair,value in answers.items():
            if value is None:
                totals["unknown_reads"] += 1
                continue
            if pair in observed:
                check(observed[pair]==value,"changed status")
            observed[pair] = value
    rates = defaultdict(lambda:[0,0])
    for (_,day),v in observed.items():
        rates[day][0] += int(v in FLYING)
        rates[day][1] += 1
    totals["distinct"] = len(observed)
    totals["accounts"] = len(active)
    return dict(training=totals,rates=rates),set(observed)


def coverage(known,n):
    return "none" if not known else "all" if known==n else "partial"


def tags(legs,known,numbers):
    if not legs:
        return ["all","unavailable"]
    exact = sum(p in known for p in legs)
    any_date = sum(p[0] in numbers for p in legs)
    return ["all","pair/"+coverage(exact,len(legs)),"number/"+coverage(any_date,len(legs))]


def score(fx,reverse,model,known):
    train,held = account_split(fx.accounts)
    numbers = {number for number,_ in known}
    rows = defaultdict(Counter)
    people = defaultdict(lambda:defaultdict(Counter))
    pairs = Counter()
    rosters = []
    evaluation = sample(fx,held,reverse)
    for k,user in evaluation:
        attempts = {m:play(fx.tools,user,k,reason(k),m,model["rates"]) for m in METHODS}
        # Only after all independent strategies completed. Never used as a data source for play.
        why,case,problem,answers,target = inspect(fx,user,k)
        lower = 0 if problem else floor(tuple(answers.values()))
        n = len(answers)
        pairs.update(answers.keys())
        rosters.append(tuple(answers))
        c = Counter(tasks=1,valid=int(not problem),status_audit=n,min_valid_queries=lower,
                    seen_pairs=sum(p in known for p in answers),duplicate_legs=int(bool(case and case.legs>n)))
        c["target/"+target] += 1
        c["reason/"+why] += 1
        if problem:
            c["unsupported/"+problem] += 1
        for m,(answer,events) in attempts.items():
            q = len(events)
            check(q==len(set(p for p,_ in events))<=n,"queries")
            check(all(p in answers and answers[p]==v for p,v in events),"changed simulator")
            c[m+"/details"] += 1
            c[m+"/queries"] += q
            c[m+"/first"] += int(bool(q))
            c[m+"/more"] += max(0,q-1)
            c[m+"/abstain"] += int(answer==UNSUPPORTED)
            if problem:
                c[m+"/unsupported_decision"] += int(answer!=UNSUPPORTED)
            else:
                check(lower<=q<=n and answer==target,"correctness")
                c[m+"/hits"] += 1
                c[m+"/valid_queries"] += q
                c[m+"/gap"] += q-lower
                c[m+"/optimal"] += int(q==lower)
            if m=="full":
                check(q==n and answer==target,"full audit")
        for m in METHODS:
            if m=="fitted":
                continue
            z = len(attempts["fitted"][1])-len(attempts[m][1])
            if not problem:
                c[m+"/fitted_"+("cheaper" if z<0 else "costlier" if z else "same")] += 1
        for tag in tags(answers,known,numbers):
            rows[tag].update(c)
            people[tag][user].update(c)
    accounts = {}
    for tag,by_user in people.items():
        valid = [c for c in by_user.values() if c["valid"]]
        macros = {}
        for m in METHODS:
            delta = [c["fitted/valid_queries"]-c[m+"/valid_queries"] for c in valid]
            macros[m] = dict(fitted_cheaper=sum(x<0 for x in delta),fitted_costlier=sum(x>0 for x in delta),
                             equal=sum(x==0 for x in delta),
                             mean_queries=str(sum(Fraction(c[m+"/valid_queries"],c["valid"]) for c in valid)
                                              /len(valid)) if valid else None)
        accounts[tag] = dict(count=len(by_user),valid=len(valid),by_method=macros,
                             tasks=Counter(str(c["tasks"]) for c in by_user.values()))
    return dict(rows=rows,accounts=accounts,distinct=len(pairs),distinct_overlap=len(set(pairs)&known),
                repeated=sum(v>1 for v in pairs.values()),repeated_tasks=sum(any(pairs[p]>1 for p in keys) for keys in rosters))
