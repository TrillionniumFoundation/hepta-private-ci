"""Spend a fixed local budget on partial feedback. Query orders never inspect unasked labels."""
from collections import defaultdict
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from statistics import median
import json
import os
import sys
import numpy as np
import menu as m

check = m.check
BUDGET = (0,4,8,16,32,64,128,1000)
RULES = ["rank","source","reverse"]+[str(i) for i in range(18500,18532)]
FEE = [0,1,5,10,25]


def candidates(proposals,cat,home,ok,margin):
    members = {g:set(np.flatnonzero(cat==g)) for g in range(18)}
    bins = []
    for k in range(4):
        rows = np.flatnonzero(home==k)
        levels = {}
        for model in range(2):
            perm = sorted(rows,key=lambda i:(-int(margin[i,model]),i))
            levels.update({(i,model):n for n,i in enumerate(perm)})
        choices = []
        for i in rows:
            if ok[i]:
                continue
            failed = set(map(int,proposals[i]))
            available = defaultdict(list)
            for j,label in enumerate(proposals[i]):
                g = int(cat[label])
                if members[g]-failed:
                    available[g].append(j)
            for g,support in available.items():
                choices.append((int(i),g,min(levels[i,j] for j in support),len(support),min(support)))
        bins.append(choices)
    return bins


def sequence(rows,rule):
    if rule=="source":
        key = lambda r:(r[0],r[4])
    elif rule=="reverse":
        key = lambda r:(-r[0],r[4])
    elif rule=="rank":
        key = lambda r:(r[2],-r[3],r[0],r[1])
    else:
        key = lambda r:sha256(("%s/%d/%d"%(rule,r[0],r[1])).encode("ascii")).digest()
    return [(r[0],r[1]) for r in sorted(rows,key=key)]


def acquire(rows,rule,answer,cap):
    used = set()
    accepted = set()
    events = []
    for i,g in sequence(rows,rule):
        if len(events)>=cap:
            break
        if i in accepted:
            continue
        check((i,g) not in used)
        yes = answer(i,g)
        check(type(yes) is bool)
        used.add((i,g))
        if yes:
            accepted.add(i)
        events.append([i,g,int(yes)])
    return events


def prepare(data):
    panel = data["massive_panel"]
    ids,lang,labels = m.layout(panel)
    cat = np.array(panel["owners"])
    menu = [np.flatnonzero(cat==g) for g in range(18)]
    x,proposed = None,[]
    scores = []
    for key in ("m","s"):
        z,values = m.teacher(data,key,menu)
        if x is None:
            x = z
        raw = m.unpack(data,key,"domain")[:m.N].astype(np.int64)
        centered = raw*m.N-raw.sum(axis=0)
        ranked = np.sort(centered,axis=1)
        scores.append(ranked[:,-1]-ranked[:,-2])
        proposed.append(values[1][:m.N])
    prop = np.column_stack(proposed)
    y = labels[:m.N]
    good = prop==y[:,None]
    passed = good.any(axis=1)
    selected = prop[np.arange(m.N),good.argmax(axis=1)]
    check(int(passed.sum())==55)
    groups = candidates(prop,cat,lang[:m.N],passed,np.column_stack(scores))
    x0 = x[:m.N]
    test = (np.arange(m.SIZE)>=m.DEV)&(lang>=4)
    second = x[test]@m.coefficients(x0,selected,60,passed)
    return groups,x0,x[test],second,cat,lang[:m.N],lang[test],passed,cat[selected],cat[y],labels[test]


def stats(x,loc,index,labels):
    g = np.zeros((x.shape[1],x.shape[1]))
    h = np.zeros((x.shape[1],18))
    for k in range(4):
        take = (loc==k)&index
        f = x[take]
        g += f.T@f
        h += f.T@np.eye(18)[labels[take]]
    return np.linalg.solve(g+4*np.eye(x.shape[1]),h)


def solve(rule,groups,x0,xt,second,cat,loc,passed,known,oracle):
    results = {}
    for cap in BUDGET:
        accepted = passed.copy()
        y = np.where(passed,known,-1)
        used = [acquire(rows,rule,oracle,cap) for rows in groups]
        n = sum(map(len,used))
        for j,log in enumerate(used):
            for i,g,answer in log:
                check(loc[i]==j and not accepted[i])
                if answer:
                    accepted[i] = True
                    y[i] = g
        check((y[accepted]>=0).all())
        w = stats(x0,loc,accepted,y)
        actions = m.compose(xt@w,second,cat)
        results[str(cap)] = dict(contacts=n,hits=int(accepted.sum()-passed.sum()),record=m.digest(used),predict=actions.tolist())
    return results


def report(root,seal=None):
    groups,x,xt,second,cat,home,lang,passed,known,domains,truth = prepare(m.documents(root))
    plans = {}
    for rule in RULES:
        plans[rule] = solve(rule,groups,x,xt,second,cat,home,passed,known,lambda i,g:bool(domains[i]==g))
    receipt = m.digest(plans)
    if seal:
        with seal.open("xb") as f:
            f.write(m.encode(plans))
            f.flush()
            os.fsync(f.fileno())
    base = np.array(plans["source"]["0"]["predict"])==truth
    check(int(base.sum())==211 and len(base)==1392)
    scored = {}
    for rule,series in plans.items():
        scores = {}
        for cap,r in series.items():
            ok = np.asarray(r["predict"])==truth
            delta = ok.astype(int)-base.astype(int)
            diff = int(sum(delta))
            cost = r["contacts"]
            scores[cap] = dict(contacts=cost,hits=r["hits"],correct=int(sum(ok)),
                 at=[int(delta[lang==k].sum()) for k in range(4,10)],
                 added=int(sum(delta>0)),lost=int(sum(delta<0)),price=str(F(diff,cost)) if cost else None,
                 net_cents=[100*diff-p*cost for p in FEE])
        scored[rule] = scores
        check(scores["1000"]["correct"]==248 and scores["1000"]["hits"]==53)
    random = {}
    for b in BUDGET:
        seq = [scored[k][str(b)]["correct"] for k in RULES[3:]]
        random[str(b)] = [min(seq),str(F(median(seq))),max(seq)]
    line = scored["rank"]["32"]
    rivals = [scored[k]["32"]["correct"] for k in ("source","reverse")]+[F(random["32"][1])]
    passed_test = line["correct"]>=239 and min(line["at"])>=0 and line["correct"]>max(rivals) and line["contacts"]<=128
    return dict(candidates=list(map(len,groups)),prices=FEE,rows=scored,random=random,
                receipt=receipt,passed=passed_test,production=False,settlement=False)


if __name__=="__main__":
    print(m.encode(report(*map(Path,sys.argv[1:]))).decode())
