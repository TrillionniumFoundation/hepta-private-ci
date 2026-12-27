"""An explicit 1,890-member codebook and per-provider evaluation."""
from collections import Counter
from fractions import Fraction as F
from itertools import combinations,product
from ..direct_repeated.study import check
from ..direct_cancel_value.replay import q
from ..direct_cancel_cuts.trees import shape,STAR,TREE


MASKS = tuple(i for i in range(128) if i.bit_count()<=3)
OFF = tuple(range(1,8))


def catalogue():
    rows = []
    for near in combinations(OFF,3):
        far = [i for i in OFF if i not in near]
        for assignments in product(near,repeat=4):
            if max(Counter(assignments).values())>2:
                continue
            link = dict(zip(far,assignments,strict=True))
            p = tuple(link.get(i,0) for i in OFF)
            key,cuts,deg = shape(p)
            check(key[2:4]==(2,3) and max(deg)==3,"budget")
            rows.append((key,tuple(cuts)))
    check(len(rows)==len(set(rows))==1890,"trees")
    check(set().union(*(set(c) for _,c in rows))==set(MASKS[1:]),"mask coverage")
    return sorted(rows)


def choose(codes,gains):
    ranks = {v:i for i,v in enumerate(sorted(set(gains.values())))}
    scores = {m:ranks[v] for m,v in gains.items()}
    return max(range(len(codes)),key=lambda i:min(map(scores.__getitem__,codes[i][1])))


def summarize(values):
    worst = min(values)
    return dict(gains=list(map(q,values)),worst=q(worst),mean=q(sum(values,F(0))/7),
                worst_links=[i for i,v in enumerate(values,1) if v==worst])


def bound(codes,panels):
    # One persistent provider fails in both panels. Optimizers can
    # choose separate trees but cannot change them after the failure.
    check(len(panels) in (1,2),"panels")
    cuts = [v for k,v in codes]
    masks = sorted({i for cut in cuts for i in cut})
    if len(panels)==1:
        lookup = {(i,0):panels[0][i] for i in masks}
        others = [(0,)*7]
    else:
        lookup = {(i,j):panels[0][i]+panels[1][j] for i,j in product(masks,repeat=2)}
        others = cuts
    values = sorted(set(lookup.values()))
    inv = {v:i for i,v in enumerate(values)}
    ranks = {k:inv[v] for k,v in lookup.items()}
    freq = Counter()
    best = -1
    location = None
    for a,left in enumerate(cuts):
        for b,right in enumerate(others):
            score = min(map(ranks.__getitem__,zip(left,right,strict=True)))
            freq[score] += 1
            if score>best:
                best,location = score,(a,b)
    pairs = len(cuts)*len(others)
    check(sum(freq.values())==pairs,"joint search")
    mean_worst = sum(values[v]*f for v,f in freq.items())/pairs
    fixed = []
    for j in range(7):
        counts = Counter(r[j] for r in cuts)
        fixed.append(sum(v[i]*n for i,n in counts.items() for v in panels)/len(cuts))
    check(mean_worst<=min(fixed)<=max(fixed),"random bounds")
    return dict(joint=pairs,oracle=q(values[best]),indices=list(location[:len(panels)]),
                expected_worst=q(mean_worst),fixed=summarize(fixed))


def evaluate(codes,picks,panels):
    base = bound(codes,panels)
    arms = {}
    labels = tuple(picks[0])+("tree","star")
    for arm in labels:
        cuts = [shape(TREE if arm=="tree" else STAR)[1] if arm in ("tree","star")
                else codes[p[arm]][1] for p in picks]
        arms[arm] = [sum(v[cut[j]] for v,cut in zip(panels,cuts,strict=True)) for j in range(7)]
    effects = {}
    for arm,v in arms.items():
        row = dict(absolute=summarize(v),contrast={})
        for control in ("shape","volume","static"):
            u = arms[control]
            contrast = [a-b for a,b in zip(v,u,strict=True)]
            row["contrast"][control] = dict(**summarize(contrast),difference_of_minima=q(min(v)-min(u)))
        if arm not in ("tree","star"):
            check(row["absolute"]["worst"]<=base["oracle"],"bound")
        effects[arm] = row
    return dict(bounds=base,arms=effects,timely=q(sum(v[0] for v in panels)))