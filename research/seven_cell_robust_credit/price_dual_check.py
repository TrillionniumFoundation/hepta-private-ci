"""Rebuild all outcomes with scalar features and right derivatives instead of mediants."""
from collections import Counter,defaultdict
from fractions import Fraction
from hashlib import sha256
from heapq import nlargest
import json
from pathlib import Path
from struct import pack
import sys

import numpy as np
from sklearn.ensemble import ExtraTreesRegressor

from coverage_check import raw_table as second
from price_memory_check import scalar
from retention_check import raw_table as first
from weekly_verify import construct,prices,read_json,require


def policy(lines,parent,x,y,right=False):
    q = len(parent)
    def key(i):
        a,b = lines[i]
        return (a*y+b*x,b if right else 0,i in parent,-i)
    return set(nlargest(q,range(len(lines)),key=key))


def knots(lines):
    values = {Fraction(0)}
    for a,b in lines:
        for c,d in lines:
            if d>b and a>=c:
                values.add(Fraction(a-c,d-b))
    return sorted(values)


def terms(row):
    price = max(1,sum(row[:112])//1120)
    delta = Counter()
    for i,x in enumerate(row[:112]):
        delta[x] += abs(x-row[i+28])-price
    best = (0,1)  # cut -1, stored as its negative
    value = 0
    for x,t in sorted(delta.items()):
        value += t
        best = min(best,(value,-x))
    return price,-best[1]


def data(table,cols,meta,train):
    design,targets = [],[]
    for col in cols:
        seq = table[col]
        price,h = meta[col]
        for j in range(0,len(seq)-28,28):
            x = seq[j:j+28]
            block = construct(x,None,price)
            block[:,[16,17,18,19,20,31,32,33,34]] = scalar(x,seq[:j],price,"M")
            design.append(block)
            errors = [abs(z-seq[j+28+v]) for v,z in enumerate(x)]
            if train:
                z = sum(errors)+28*price
                targets.extend([[(d/z)*28,2*int(d>price)] for d in errors])
            else:
                targets.append((errors,price,{i for i,v in enumerate(x) if v>h}))
    return np.concatenate(design),targets


def audit(a,b,c,g,meta,expected,tallies):
    cols = range(1+g,371,10)
    xa,ya = data(a,cols,meta,True)
    xb,yb = data(b,cols,meta,True)
    xc,items = data(c,cols,meta,False)
    f = ExtraTreesRegressor(n_estimators=48,max_features=.75,random_state=32150+g,
                            min_samples_leaf=12,n_jobs=1)
    f.fit(np.concatenate([xa,xb]),np.asarray(ya+yb))
    digest = sha256()
    for tree in f.estimators_:
        for name in ("children_left","children_right","feature","threshold","value"):
            digest.update(getattr(tree.tree_,name).tobytes())
    require(digest.hexdigest()==expected["model"],"forest")
    raw = f.predict(xc)
    sums = sum(tree.predict(xc) for tree in f.estimators_)
    require(np.array_equal(raw,sums/48),"forest prediction")
    # Match the specified binary64 operation order. Audit dividing before scaling separately.
    pts = np.rint(sums*(1000000/48)).astype("<i8").reshape(-1,28,2)
    alt = np.rint(raw*10**6).astype("<i8").reshape(-1,28,2)
    changed = np.any(pts!=alt,axis=(1,2))
    tallies["alternate_changed_components"] += int(np.count_nonzero(pts!=alt))
    tallies["alternate_changed_active"] += sum(bool(k) and 0<len(t[-1])<28 for k,t in zip(changed,items,strict=True))
    if np.any(changed):
        for i in np.flatnonzero(changed):
            parent = items[i][-1]
            if len(parent) in (0,28):
                continue
            u,v = pts[i].tolist(),alt[i].tolist()
            test = set(knots(u)) | set(knots(v))
            differs = policy(u,parent,1,0)!=policy(v,parent,1,0) or any(
                policy(u,parent,z.numerator,z.denominator,s)!=policy(v,parent,z.numerator,z.denominator,s)
                for z in test for s in range(2))
            tallies["alternate_changed_actions"] += int(differs)
    tape = sha256(pts.tobytes())
    totals = {k:[0,0] for k in ("zero","one","hits")}
    changes = defaultdict(lambda:[0,0])
    reads = 0
    for lines,(errors,p,parent) in zip(pts.tolist(),items,strict=True):
        reads += len(parent)
        def grade(a):
            loss = sum(p if i in a else d for i,d in enumerate(errors))
            ok = sum((d>p)==(i in a) for i,d in enumerate(errors))
            return loss*10**6//(sum(errors)+28*p),ok
        for k,x,y in (("zero",0,1),("one",1,1),("hits",1,0)):
            a0 = policy(lines,parent,x,y)
            tape.update(bytes(i in a0 for i in range(28)))
            for j,v in enumerate(grade(a0)):
                totals[k][j] += v
        tallies["weeks"] += 1
        if len(parent) in (0,28):
            continue
        tallies["variable"] += 1
        prev = None
        for z in knots(lines):
            x,y = z.numerator,z.denominator
            for side in range(2):
                a0 = policy(lines,parent,x,y,side)
                tallies["ranks"] += 1
                if a0!=prev:
                    tape.update(pack("<qqq",x,y,side)+bytes(i in a0 for i in range(28)))
                    if prev is not None:
                        for j,(s,t) in enumerate(zip(grade(a0),grade(prev),strict=True)):
                            changes[z,side][j] += s-t
                        tallies["switches"] += 1
                    prev = a0
    events = [[v.numerator,v.denominator,s,*changes[v,s]] for v,s in sorted(changes)]
    require(events==expected["events"] and reads==expected["reads"],"path")
    require(tape.hexdigest()==expected["trace"] and totals==expected["totals"],"trace")
    tallies["forests"] += 1


def verify(root):
    # At 1/2 the middle line can win on parent priority only at the tie itself.
    lines = [(2,0),(1,2),(0,4)]
    require([policy(lines,{1},x,y,k) for x,y,k in [(0,1,0),(1,2,0),(1,2,1)]]==[{0},{1},{2}],"triple")
    require(policy([(2,1),(1,1)],{1},10**9,1)=={0} and
            policy([(2,1),(1,1)],{1},1,0)=={1},"slope")
    require(terms([j%2*100 for j in range(5) for _ in range(28)])==(5,-1),"empty prefix")
    results = {}
    for label,reader in (("retention",first),("coverage",second)):
        tallies = Counter(alternate_changed_actions=0)
        for w in range(3):
            a,b,c = [reader(root/label/"parts",w,k,n) for k,n in [("A",140),("B",112),("C",168)]]
            meta = {k:terms(v) for k,v in a.items()}
            require(meta==prices(a),"terms")
            report = read_json(f"price_dual_{label}{w}.json")
            for g,expected in enumerate(report["groups"]):
                audit(a,b,c,g,meta,expected,tallies)
        require(tallies["forests"]==30 and tallies["weeks"]==5550,"cohort")
        results[label] = tallies
    return results


if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1])),sort_keys=True,indent=2))
