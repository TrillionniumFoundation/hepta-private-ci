"""Connect a balanced set classifier to a conditional, sequential consumer."""
from collections import Counter,defaultdict
from itertools import permutations,product
import re
from .wide_peer import need

WIRES = tuple(product(range(2),repeat=2))
STOP = 4
TOOLS = tuple(range(4))


def terms(text):
    out = {}
    for w in re.findall(r"[^\W_]+"," ".join(text.lower().split())):
        out["w/"+w] = 4
        for j,c in enumerate(w):
            if "\u4e00"<=c<="\u9fff":
                out["h/"+c] = 1
            for n in (2,3,4):
                if j+n<=len(w):
                    out[str(n)+"/"+w[j:j+n]] = n
    return out


def route(log):
    """Fit on complete paths, committing one wire before receipt of each one."""
    costs = [0]*4
    tables = [defaultdict(Counter) for _ in WIRES]
    choices = []
    for path in log:
        choices.append(costs.index(min(costs)))
        for (color,left,right),target in path:
            need(color in (0,1) and 0<=target<=STOP,"training")
            for j,wire in enumerate(WIRES):
                key = (left,right)[wire[color]]
                counts = tables[j][key]
                old = max(counts.values(),default=0)
                counts[target] += 1
                costs[j] += 1+old-max(old,counts[target])
    for table,cost in zip(tables,costs,strict=True):
        need(cost==sum(sum(c.values())-max(c.values()) for c in table.values()),"loss")
    r = costs.index(min(costs))
    atoms = defaultdict(set)
    for text,counts in tables[r].items():
        for key in terms(text):
            atoms[key].update(counts.keys())
    return WIRES[r],dict(atoms),dict(loss=costs,selected=r,history=choices,paths=len(log),
                                     cards=sum(map(len,log)),phrases=len(tables[r]))


def prototypes(texts,labels):
    """Only complete batches are eligible. Never ask for the generating phrases."""
    need(len(texts)==len(labels)==128,"panel")
    table = defaultdict(set)
    batches = 0
    for start in range(0,128,16):
        ys = labels[start:start+16]
        if not all(ys):
            continue
        batches += 1
        columns = defaultdict(int)
        for i,text in enumerate(texts[start:start+16]):
            for z in terms(text):
                columns[z] |= 1<<i
        for a in TOOLS:
            support = sum(((y>>a)&1)<<j for j,y in enumerate(ys))
            need(support.bit_count()==7,"unbalanced")
            for z,c in columns.items():
                if c==support:
                    table[z].add(a)
    return dict(table),batches


def connect(local,other,perm=TOOLS,mode="union"):
    need(tuple(sorted(perm))==TOOLS,"tool map")
    need(mode in ("union","word","joint"),"readout")
    out = {}
    for key in set(local)|set(other):
        if mode=="word" and not key.startswith("w/"):
            continue
        if mode=="joint" and (key not in local or key not in other):
            continue
        labels = local.get(key,set())|{perm[v] for v in other.get(key,())}
        if len(labels)==1:
            out[key] = next(iter(labels))
    return out


def choose(weights,bank):
    votes = [0]*5
    for term,weight in weights.items():
        if term in bank:
            votes[bank[term]] += weight
    best = max(votes)
    return votes.index(best) if votes.count(best)==1 else STOP


def step(card,wire,bank):
    color,a,b = card
    need(color in (0,1),"color")
    return choose(terms((a,b)[wire[color]]),bank)
