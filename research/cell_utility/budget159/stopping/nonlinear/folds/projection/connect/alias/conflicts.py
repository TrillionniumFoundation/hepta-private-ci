"""Trial consistency as an independent set with an optional per-state plurality constraint."""
from collections import Counter,defaultdict
import numpy as np


def require(cond):
    if not cond:
        raise ValueError("inconsistent observations or certificate")


def bits(mask):
    while mask:
        single = mask&-mask
        yield single.bit_length()-1
        mask ^= single


def components(nodes,edges):
    while nodes:
        active = nodes&-nodes
        piece = 0
        while active:
            v = active&-active
            piece |= v
            active = (active|edges[v.bit_length()-1])&nodes&~piece
        yield piece
        nodes ^= piece


def history(x,groups,depth):
    require(len(x)==len(groups)>0 and x.ndim==2 and groups.ndim==1 and 0<depth<=len(x))
    require((x==np.rint(x)).all() and x.min()>=0 and x.max()<=1)
    require(len(set(groups))==1+int(sum(groups[1:]!=groups[:-1])))
    base = np.column_stack([x,np.ones(len(x),int)]).astype(np.uint8)
    parts = [base]
    for step in range(1,depth):
        z = np.zeros_like(base)
        z[step:] = base[:-step]*(groups[step:]==groups[:-step])[:,None]
        parts.append(z)
    # Keep a fixed length and pad only on the right.
    packed = np.packbits(np.column_stack(parts),axis=1)
    lookup = {}
    return np.asarray([lookup.setdefault(row.tobytes(),len(lookup)) for row in packed],int)


def graph(keys,groups,labels,plurality=False):
    require(len(keys)==len(groups)==len(labels)>0)
    required = defaultdict(dict)
    counts = defaultdict(Counter)
    trials = {}
    impossible = 0
    for k,g,l in zip(keys,groups,labels,strict=True):
        i = trials.setdefault(int(g),len(trials))
        row = required[int(k)]
        row[int(l)] = row.get(int(l),0)|(1<<i)
        counts[int(k)][int(l)] += 1
    edges = [0]*len(trials)
    best = ambiguous = mixed = internal = ties = 0
    for key,mask in required.items():
        table = counts[key]
        high = max(table.values())
        best += high
        ambiguous += len(mask)>1
        mixed += len(mask)>1 and 0 in mask
        ties += sum(n==high for n in table.values())>1
        all_here = 0
        for action,items in mask.items():
            internal |= all_here&items
            all_here |= items
            if plurality and table[action]!=high:
                impossible |= items
        for action,items in mask.items():
            conflicts = 0
            for b,others in mask.items():
                if action!=b:
                    conflicts |= others
            for i in bits(items):
                edges[i] |= conflicts
    size = len(trials)
    possible = ((1<<size)-1)&~(impossible|internal)
    edges = [z&possible if possible>>i&1 else 0 for i,z in enumerate(edges)]
    info = dict(expected=best,rows=len(keys),observations=len(required),conflicts=ambiguous,
                reply_tool=mixed,ties=ties,trials=size,self_inconsistent=internal.bit_count(),
                excluded= size-possible.bit_count(),edges=sum(z.bit_count() for z in edges)//2)
    return possible,edges,info


def recheck(keys,groups,labels,keep,plurality):
    selected = set(keep)
    trials = {}
    table = defaultdict(Counter)
    forced = {}
    for key,group,label in zip(keys,groups,labels,strict=True):
        table[key][label] += 1
        if trials.setdefault(group,len(trials)) in selected:
            require(forced.setdefault(key,label)==label)
    require(selected.issubset(range(len(trials))))
    answer = {k:forced.get(k,c.most_common(1)[0][0]) for k,c in table.items()}
    hits = sum(row[answer[k]] for k,row in table.items())
    failed = {trials[g] for k,g,l in zip(keys,groups,labels,strict=True) if answer[k]!=l}
    if plurality:
        require(hits==sum(max(c.values()) for c in table.values()))
    require(not selected.intersection(failed))
    return hits,len(trials)-len(failed)
