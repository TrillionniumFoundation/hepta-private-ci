"""Ordering-only diagnostic on pinned, successful public simulation episodes."""
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from itertools import combinations
import json
from math import factorial
from pathlib import Path
import sys
import teachers as t

CLASSES = ("empty","parallel","repeated","one","eligible")
MODES = ("all","adjacent","pairs")
NAMES = t.NAMES


def classify(ep):
    groups = [msg.get("tool_calls") or [] for msg in ep["messages"] if msg["role"]=="assistant"]
    names = tuple(c["name"] for g in groups for c in g)
    if not names:
        return "empty",()
    if any(len(g)>1 for g in groups):
        return "parallel",()
    if len(set(names))!=len(names):
        return "repeated",()
    return ("one",()) if len(names)==1 else ("eligible",names)


def cells(folder,domain):
    study = t.prepare(folder,domain)
    train,test,inventory = {},{},{}
    for name in NAMES:
        _,eps = t.load(folder,domain,name)
        inventory[name] = {}
        for i,bag in ((0,train),(2,test)):
            allowed = set(study.blocks[i])
            rows = [classify(ep) for ep in eps if ep["reward_info"]["reward"]==1
                    and t.prefix.task_root(domain,ep["task_id"]) in allowed]
            sizes = [sum(k==q for k,x in rows) for q in CLASSES]
            t.require(sum(sizes)==len(rows),"scope")
            inventory[name][str(i)] = sizes
            bag[name] = [seq for k,seq in rows if k=="eligible"]
    return train,test,inventory


def directions(bank,mode):
    if mode=="pairs":
        bank = [s for s in bank if len(s)==2]
    if mode=="adjacent":
        return Counter((a,b) for s in bank for a,b in zip(s,s[1:]))
    return Counter(p for s in bank for p in combinations(s,2))


def infer(request,votes):
    ids = tuple(sorted(request))
    t.require(len(ids)==len(set(ids)) and len(ids)>=2,"typed request")
    possible = {(a,b) for a in ids for b in ids if a!=b and not votes[b,a]}
    majority = {(a,b) for a in ids for b in ids if votes[a,b]>votes[b,a]}

    def safe(left):
        order = []
        while left:
            free = [b for b in left if all((a,b) not in possible for a in left)]
            if not free:
                return None
            order.append(min(free))
            left.remove(order[-1])
        return tuple(order)

    @lru_cache(None)
    def vote(left):
        if not left:
            return 0,()
        def cost(first):
            rest = tuple(x for x in left if x!=first)
            loss,tail = vote(rest)
            return loss+sum((a,first) in majority for a in rest),(first,*tail)
        return min(cost(a) for a in left)

    missing = any((b,a) in possible for a,b in possible)
    plan = safe(list(ids))
    loss,ranked = vote(ids)
    t.require(not missing or plan is None,"cycle")
    return missing,plan,ranked,loss


def score(evaluate,bank,mode):
    votes = directions(bank,mode)
    witness = set(bank)
    sets = {tuple(sorted(s)) for s in witness}
    keys = ("tasks","known_set","seen","missing","cycle","cert","same","vote","vote_cycle",
            "lex","long","long_cert","long_same","novel","novel_cert","novel_same")
    out = dict.fromkeys(keys,0)
    paths = []
    for target in evaluate:
        ids = tuple(sorted(target))
        missing,plan,ranked,loss = infer(ids,votes)
        known = ids in sets
        long = len(target)>2
        ok = plan is not None
        same = target==plan
        if known and mode=="all":
            t.require(ok,"a full explanation already exists")
        row = (1,known,target in witness,missing,not ok,ok,same,ranked==target,loss>0,ids==target,
               long,long and ok,long and same,not known,not known and ok,not known and same)
        for k,v in zip(keys,row,strict=True):
            out[k] += v
        paths.append((ok,same,ranked==target))
    return out,paths


def trial(folder,domain):
    train,tests,inv = cells(folder,domain)
    results = {}
    changes = []
    for other in NAMES:
        test = tests[other]
        members = [i for i,n in enumerate(NAMES) if n!=other]
        value = {}
        paths = {}
        for i in (1,2,3):
            for combo in combinations(members,i):
                bank = [s for j in combo for s in train[NAMES[j]]]
                row,hits = score(test,bank,"all")
                paths[combo] = hits
                value["".join(map(str,combo))] = row
        for combo,left in paths.items():
            for larger,right in paths.items():
                if len(larger)==len(combo)+1 and set(combo)<set(larger):
                    gain = [[sum(int(x[k]==before and y[k]!=before) for x,y in zip(left,right,strict=True))
                             for before in (False,True)] for k in range(3)]
                    t.require(not gain[0][1],"monotonicity")
                    changes.append([NAMES.index(other),"".join(map(str,combo)),
                                    next(iter(set(larger)-set(combo))),*gain])
        full = [s for j in members for s in train[NAMES[j]]]
        rounds = {m:score(test,full,m)[0] for m in MODES}
        for k in ("cert","long_cert"):
            t.require(rounds["all"][k]>=rounds["adjacent"][k]>=rounds["pairs"][k],"missing witnesses")
        chance = sum((Fraction(1,factorial(len(y))) for y in test),Fraction())
        results[other] = dict(coalitions=value,ablation=rounds,random=str(chance))
    return dict(inventory=inv,teachers=results,changes=changes)


def aggregate(data):
    out = {}
    for domain,z in data.items():
        inv = z["inventory"]
        rows = list(z["teachers"].values())
        totals = {}
        for mode in MODES:
            totals[mode] = {k:sum(row["ablation"][mode][k] for row in rows)
                            for k in rows[0]["ablation"][mode]}
        def sums(split):
            return list(map(sum,zip(*(row[split] for row in inv.values()),strict=True)))
        def delta(k):
            changes = [c[k] for c in z["changes"]]
            return [sum(a for a,b in changes),sum(b for a,b in changes),
                    sum(a>b for a,b in changes),sum(a<b for a,b in changes)]
        out[domain] = dict(train=sums("0"),test=sums("2"),full=totals,
                           random=str(sum(Fraction(r["random"]) for r in rows)),
                           edges=len(z["changes"]),paths=[delta(i) for i in (3,4,5)])
    return out


def report(folder):
    data = {d:trial(folder,d) for d in ("airline","retail")}
    return dict(details=data,summary=aggregate(data),actual_execution=False)


def wire(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"))+"\n"


if __name__=="__main__":
    print(wire(report(Path(sys.argv[1]))),end="")
