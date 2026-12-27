"""Generate edits from the ranking consequences on B, before any new C input."""
from fractions import Fraction

import numpy as np

from deferred_check import wire
from grow_numeric import RULES,WIDTH,leaves
from grow_learn import batch,describe,minus,panel,sumup,threshold
from hour_numeric import MAX
from scale_audit import check
from settle_split_check import digest


def extended(requests,errors,kernel):
    t = panel(requests,errors,kernel)
    calendar = sorted({s[:10] for s,x in requests})
    m = 6*len(calendar)//10
    cut = threshold([(s,x) for s,x in requests if s[:10]<calendar[m]])
    tune = describe(requests,cut,kernel)[m:]
    t["rank"] = [[(state,r,errors[stamp]) for stamp,state,r in group] for group in tune]
    check(sum(map(len,t["rank"]))==sum(v[0] for v in t["train"][1].values()))
    return t


def response(array,stats,rule):
    n,s,d = stats[:3]
    mode,a = RULES[rule]
    check(0<=n<=3000 and 0<=s<=n*MAX and 0<=d<=n*MAX)
    if mode==0:
        return array
    if mode==1:
        return np.clip(array+(d-s)//(n+a),0,MAX)
    return (a*array+d)//(n+a)


def tensors(tune):
    state = np.zeros((len(tune),24),dtype=np.int64)
    score = np.zeros_like(state)
    loss = np.zeros_like(state)
    live = np.zeros_like(state,dtype=np.bool_)
    for j,day in enumerate(tune):
        m = len(day)
        check(0<m<=24)
        state[j,:m],score[j,:m],loss[j,:m] = np.asarray(day,dtype=np.int64).T
        live[j,:m] = True
    check(0<=score.min()<=score.max()<=MAX)
    return state,score,loss,live


def assign(score,live):
    # Stable sort keeps the original calendar order for tied scores.
    seq = np.argsort(-np.where(live,score,-1),axis=-1,kind="stable")
    ranks = np.empty_like(seq)
    np.put_along_axis(ranks,seq,np.arange(24,dtype=np.int64),axis=-1)
    count = live.sum(-1,keepdims=True)//4
    picked = ranks<count
    check(np.all((picked&~live)==0) and np.all(picked.sum(-1,keepdims=True)==count))
    return picked


def enumeration(program):
    return [(i,f) for i,(mask,_,_) in enumerate(leaves(program))
            for f in range(WIDTH) if not (mask>>f)&1]


def trials(route,branches,item,apply=response):
    code,modes = route
    state,r,y,live = tensors(item["rank"])
    dest = np.asarray(code)[state]
    pre = item["train"][0]
    stats = batch(route,pre)
    parent = np.zeros_like(r)
    for i,k in enumerate(modes):
        parent += np.where(dest==i,apply(r,stats[i],k),0)
    base = assign(parent,live)
    total = int(np.where(base,20,y).sum())
    # All proposals use exactly the same number of reads. The price cancels.
    for i,f in branches:
        left = sumup(t for s,t in pre.items() if code[s]==i and not ((s>>f)&1))
        right = minus(stats[i],left)
        x,z = [np.stack([apply(r,side,k) for k in range(len(RULES))]) for side in (left,right)]
        pairs = np.where(((state>>f)&1)==0,x[:,None],z[None,:])
        read = assign(np.where(dest==i,pairs,parent),live)
        delta = read.astype(np.int64)-base
        saving = (delta*y).sum(axis=(-2,-1))
        hits = (delta*np.where(y>20,1,-1)).sum(axis=(-2,-1))
        distance = np.abs(delta).sum(axis=(-2,-1))
        for a,b in np.ndindex(saving.shape):
            yield (i,f,a,b),(total,int(saving[a,b]),int(hits[a,b]),int(distance[a,b]))


def rank_edits(program,route,training,evaluate=trials):
    branches = enumeration(program)
    all_scores = [dict(evaluate(route,branches,training[t])) for t in sorted(training)]
    evidence,options = [],[]
    for edit in sorted(all_scores[0]):
        rows = [d[edit] for d in all_scores]
        gain = sum(Fraction(g,max(1,q)) for q,g,h,m in rows)
        hits = sum(r[2] for r in rows)
        changed = sum(r[3] for r in rows)
        evidence.append([edit,rows])
        # Candidates changing B validation actions first, then relative loss and hits.
        options.append((not changed,-gain,-hits,edit))
    ordered = sorted(options)
    check(len(ordered)==len(branches)*len(RULES)**2)
    selected = []
    chosen = set()
    for option in ordered:
        index = option[3][1]
        if not option[0] and index not in chosen:
            chosen.add(index)
            selected.append(option)
        if len(selected)==5:
            break
    for option in ordered:
        if len(selected)==5:
            break
        if option not in selected:
            selected.append(option)
    programs = [program+[list(v[3])] for v in selected]
    check(len(programs)==5)
    meta = dict(trials=len(ordered),active=sum(not item[0] for item in ordered),
                digest=digest(wire(evidence)),edits=[dict(op=o[-1],gain=str(-o[1]),hits=-o[2],
                changed=not o[0]) for o in selected])
    return programs,meta


def grow(program,training,machine,edit=rank_edits):
    route = machine.compile(program)
    selected,report = edit(program,route,training)
    result = []
    for index,p in enumerate([program]+selected):
        mapped = route if index==0 else machine.compile(p)
        stats = {k:batch(mapped,t["full"]) for k,t in training.items()}
        report_row = dict(program=p,code=digest(wire(mapped)),fits=digest(wire(stats)))
        result.append((mapped,stats,report_row))
    return result,dict(candidates=[r[-1] for r in result],search=report,
                       sources={key:digest(wire(tab)) for key,tab in training.items()})
