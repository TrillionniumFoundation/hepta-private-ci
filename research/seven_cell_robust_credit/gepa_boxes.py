"""All integer threshold tables, grouped exactly by successful tasks, without querying new data."""
from collections import Counter
from itertools import product
import json
from math import prod
from pathlib import Path
import sys

from gepa_judge import book,read,trace,summary
from gepa_search import call
from sense_prepare import HERE,check,digest,dump,pin


def segments(rows):
    width = len(rows[0][0])
    allowed = sum((y<1<<width)<<i for i,(_,y,_) in enumerate(rows))
    # Two thresholds are equivalent on one coordinate iff their output columns match.
    channels = []
    for j in range(width):
        col = Counter()
        for t in range(18):
            mask = sum(((votes[j]>=t)==bool((goal>>j)&1))<<i for i,(votes,goal,_) in enumerate(rows))
            col[mask] += 1
        check(sum(col.values())==18,"complete threshold range")
        channels.append(col)
    return allowed,channels


def count(allowed,channels):
    states = {allowed:(1,1)}
    levels = [1]
    for col in channels:
        merged = {}
        for k,(m,n) in states.items():
            for mask,multiplicity in col.items():
                overlap = k&mask
                tables,columns = merged.get(overlap,(0,0))
                merged[overlap] = (tables+m*multiplicity,columns+n)
        states = merged
        levels.append(len(states))
    return states,levels


def clique(rows,bn):
    # Independent maximum check. One task gives an integer box in the threshold cube.
    boxes = []
    width = len(rows[0][0])
    for votes,goal,_ in rows:
        if goal>=1<<width:
            boxes.append(None)
        else:
            boxes.append([(0,v) if (goal>>j)&1 else (v+1,17) for j,v in enumerate(votes)])
    graph = [0]*len(rows)
    for i,x in enumerate(boxes):
        for j,y in enumerate(boxes[:i]):
            if x and y and all(max(l,u)<=min(r,v) for (l,r),(u,v) in zip(x,y,strict=True)):
                graph[i] |= 1<<j
                graph[j] |= 1<<i
    results = []
    left = (1<<bn)-1
    def visit(r,p,x):
        if not p and not x:
            results.append(((r&left).bit_count(),(r&~left).bit_count()))
            return
        h = p|x
        pivot = max((i for i in range(len(rows)) if h>>i&1),key=lambda i:(p&graph[i]).bit_count())
        rest = p&~graph[pivot]
        while rest:
            v = rest&-rest
            neighbors = graph[v.bit_length()-1]
            visit(r|v,p&neighbors,x&neighbors)
            p ^= v
            rest ^= v
            x |= v
    visit(0,sum((b is not None)<<i for i,b in enumerate(boxes)),0)
    return results


def brute(rows):
    subset = [[r[0][:3],r[1]&7,0] for r in rows]
    counts = Counter()
    for rule in product(range(18),repeat=3):
        hits = sum((call(v,rule)==y)<<i for i,(v,y,_) in enumerate(subset))
        counts[hits] += 1
    fast,_ = count(*segments(subset))
    check(counts=={k:v[0] for k,v in fast.items()},"brute comparison")
    return sum(counts.values())


def inspect(b,c,target):
    rows = b+c
    inner = (1<<len(b))-1
    available,channels = segments(rows)
    states,levels = count(available,channels)
    rev,other = count(available,channels[::-1])
    check(states==rev,"reverse order")
    n = len(channels)
    total = sum(v[0] for v in states.values())
    unique = sum(v[1] for v in states.values())
    check(total==18**n and unique==prod(len(d) for d in channels),"partition")
    groups = Counter()
    designs = Counter()
    for mask,(frequency,patterns) in states.items():
        pair = (mask&inner).bit_count(),(mask&~inner).bit_count()
        groups[pair] += frequency
        designs[pair] += patterns
    frontier = []
    maximal = clique(rows,len(b))
    for minimum in range(len(b)+1):
        v = max((z for a,z in groups if a>=minimum),default=-1)
        check(v==max((z for a,z in maximal if a>=minimum),default=-1),"box graph")
        if v<0:
            break
        frontier.append(v)
    floor = summary(trace(b,"initial"))["exact"]
    spec = [(a,z) for a,z in groups if a>=floor and z>=target]
    return dict(width=n,all_tables=total,distinct_actions=unique,classes=len(states),
                graph_maxima=len(maximal),unknown=len(rows)-available.bit_count(),
                prefix_counts=levels,reverse_counts=other,counts=[[x,y,groups[x,y],designs[x,y]]
                    for x,y in sorted(groups)],b_floor=floor,c_floor=target,frontier=frontier,
                allowed_tables=sum(groups[k] for k in spec),allowed_patterns=sum(designs[k] for k in spec),
                brute3=brute(rows),mapping=pin(dump(sorted(states.items()))))


def run(folder):
    b,_ = book("B",folder/"B.json")
    c,_ = book("C",folder/"C.json")
    ref = read("gepa_C.json")
    results = {}
    for name in b:
        h = ref["groups"][name]["used"]
        target = max(v["exact"] for v in h.values())
        check(target%16==0,"integer maximum benchmark")
        results[name] = inspect(b[name],c[name],target//16)
    return dict(groups=results,code={k:digest(HERE/k) for k in
             ("gepa_boxes.py","gepa_judge.py","gepa_C.json","gepa_input_B.json","gepa_input_C.json")})


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
