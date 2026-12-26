"""Finite-horizon allocation. The deployed policy observes only equalities of action names."""
from pathlib import Path
import json
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'active'))
from replay import streams, cases, problem, domain, collect, DOMAINS, STEPS
from solver import lift


def source(root,d):
    files = cases(root,d)
    env = domain(files[0][1].parent/'domain.pddl')
    return files, env, [problem(p) for _,p in files[:4]]


def masks(logs):
    # Names in the low bits, then one bit per positive effect or absent precondition.
    full = collect(e for seq in logs for e in seq)
    names = sorted(full)
    bits = {('name',a):1<<i for i,a in enumerate(names)}
    traces, table = [], []
    for seq in logs:
        labels, prefix = [], [0]
        for (a,args),s,t in seq:
            labels.append(names.index(a))
            seen = prefix[-1] | bits['name',a]
            for kind, facts in [('up',lift(t-s,args)), ('down',lift(s-t,args)),
                                ('absent',full[a].before.keys()-lift(s,args))]:
                for fact in sorted(facts):
                    seen |= bits.setdefault((kind,a,fact),1<<len(bits))
            prefix.append(seen)
        traces.append(labels)
        table.append(prefix)
    assert len(bits) <= 32
    return traces, np.array(table,dtype=np.uint32), (1<<len(names))-1


def allocations(b):
    return sorted(((x,y,z,b-x-y-z) for x in range(b+1)
                   for y in range(b-x+1) for z in range(b-x-y+1)),
                  key=lambda v:(sum(q>0 for q in v), tuple(-q for q in v)))


def fixed(table, target, b):
    counts = allocations(b)
    scores = []
    for pos in range(0,len(counts),512):
        ix = np.array(counts[pos:pos+512]).T
        union = table[:,0,ix[0]]
        for j in (1,2,3):
            union |= table[:,j,ix[j]]
        scores.extend(np.count_nonzero(union==target[:,None],axis=0).tolist())
    return {name:[max(sub),counts[sub.index(max(sub))]]
            for name,sub in [('single',scores[:4]), ('fixed',scores)]}


def grow(labels, table, target, b, penalty, depth=4):
    def visit(ids, path, used):
        remain = b-len(path)
        values = []
        for j in range(4):
            ix = [n + remain*(i==j) for i,n in enumerate(used)]
            mask = np.bitwise_or.reduce(table[ids[:,None],np.arange(4),ix],axis=1)
            values.append(int(np.count_nonzero(mask==target[ids])))
        best = max(values)
        solo = values.index(best)
        winner = (best,best,solo)
        if len(path)==depth or not remain:
            return winner
        for j in range(4):
            next_used = tuple(q+(i==j) for i,q in enumerate(used))
            token = labels[ids,j,used[j]]
            idx = np.full(len(ids),len(path))
            for t,(k,n) in reversed(list(enumerate(path))):
                idx[token==labels[ids,k,n]] = t
            kids = {}
            score, raw = -penalty, 0
            for g in np.unique(idx):
                s,r,tree = visit(ids[idx==g],path+[(j,used[j])],next_used)
                kids[str(g)] = tree
                score += s
                raw += r
            if score > winner[0]:
                winner = score,raw,[j,solo,kids]
        return winner
    return visit(np.arange(len(target)),[],(0,0,0,0))


def decide(tree,b,teachers):
    # The model fitter receives the resulting prefixes separately.
    history, reads, used = [], [iter(s) for s in teachers], [0]*4
    while isinstance(tree,list):
        source,fallback,children = tree
        label = next(reads[source])
        used[source] += 1
        history.append(label)
        tree = children.get(str(history.index(label)),fallback)
    used[tree] += b-len(history)
    return tuple(used)


def train(root):
    data = []
    for d in DOMAINS:
        _,env,tasks = source(root,d)
        for rep in range(1,65):
            data.append(masks(streams(d,rep,tasks,env)))
    labels,table,low = map(np.array,zip(*data,strict=True))
    output = {}
    for kind,t in [('names',table & low.astype(np.uint32)[:,None,None]),('model',table)]:
        target = np.bitwise_or.reduce(t[:,:,-1],axis=1)
        for b in STEPS:
            batch = fixed(t,target,b)
            for tag,cost in [('free',0),('price',1)]:
                value,hits,policy = grow(labels,t,target,b,cost)
                decisions = np.array([decide(policy,b,x) for x in labels])
                mask = np.bitwise_or.reduce(t[np.arange(len(t))[:,None],np.arange(4),decisions],axis=1)
                assert np.count_nonzero(mask==target)==hits and value>=batch['single'][0]
                batch[tag] = [hits,policy,value]
            output[kind+str(b)] = batch
    return output


if __name__ == '__main__':
    print(json.dumps(train(sys.argv[1]),sort_keys=True,separators=(',',':')))
