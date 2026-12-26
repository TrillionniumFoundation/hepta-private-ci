"""Exact envelope sweep over all hit weights and all constant bonuses for returning no tool."""
from collections import Counter,defaultdict
from fractions import Fraction
from functools import cmp_to_key
from math import gcd
from pathlib import Path
import json
import sys

from set_value_path import LOCKED,METHODS,SCALE,actual,check,digest,dump,order,pin,read

BEGIN = (0,1)
END = (1,1)
LOW = (-SCALE-1,0)


def compare(a,b):
    return a[0]*b[1]-b[0]*a[1]


def crossings(lines):
    for i,(a,b,_) in enumerate(lines):
        for c,d,_ in lines[:i]:
            u,v = a-c,d-b
            if v<0:
                u,v = -u,-v
            if v and 0<=u<=v:
                k = gcd(u,v)
                yield u//k,v//k


def transitions(rows,pivot):
    # For every candidate trajectory, emit its changes at a root and to the right.
    events = defaultdict(list)
    for i,(weight,y,options,controls) in enumerate(rows):
        lines = [(*pivot,0),*options]
        check([order(k) for _,_,k in lines]==sorted(order(k) for _,_,k in lines),"tie order")
        prev = None
        for key in sorted({BEGIN,*crossings(lines)},key=cmp_to_key(compare)):
            u,v = key
            values = [a*v+b*u for a,b,_ in lines]
            best = max(values)
            here = values.index(best)
            right = here
            if key!=END:
                for j,val in enumerate(values):
                    if val==best and lines[j][1]>lines[right][1]:
                        right = j
            a,b = lines[here][2],lines[right][2]
            if a!=prev or b!=prev:
                events[key].append((i,a,b))
            prev = b
    return events


def metrics(rows):
    # Comparisons always exclude the evaluated proposal from the controls.
    values = []
    for w,y,opts,controls in rows:
        data = {}
        for z in [0]+[line[2] for line in opts]:
            s = actual(z,y)
            data[z] = [s,w*s,int(z==y),*(int(s>r)-int(s<r) for r in controls[1:])]
        values.append(data)
    return values


def requirements(rows):
    n = len(rows)
    total_weight = sum(w for w,*_ in rows)
    baseline = [[sum(item[-1][j] for item in rows),sum(item[0]*item[-1][j] for item in rows),
                 sum(item[-1][j]==10000 for item in rows)] for j in range(1,len(METHODS))]
    thresholds = [max(x[0] for x in baseline)+100*n+1,
                  max(x[1] for x in baseline)+100*total_weight+1,
                  max(x[2] for x in baseline)]
    stress = baseline[0]
    return thresholds,stress,total_weight


def evaluate_at(rows,pivot,x):
    values = metrics(rows)
    total = [0]*(len(METHODS)+2)
    ids = []
    # Independent rational arithmetic. Empty goes first in the common order.
    for i,(_,target,opts,_) in enumerate(rows):
        lines = [(*pivot,0),*opts]
        z = min(lines,key=lambda line:(-line[0]-line[1]*x,order(line[2])))[-1]
        ids.append(z)
        for j,value in enumerate(values[i][z]):
            total[j] += value
    return total,pin(dump(ids))


def point(u,v,right):
    # All crossing denominators are at most SCALE, so gaps are >= 1/SCALE^2.
    return Fraction(u,v)+(Fraction(1,2*SCALE*SCALE) if right else 0)


def solve(rows,phase,only_zero=False):
    values = metrics(rows)
    requirements_c,stress,den = requirements(rows)
    thresholds = [stress[0],stress[1],stress[2]] if phase=="S" else requirements_c
    pivots = [(0,0)] if only_zero else sorted({LOW,(0,0),*((a,b) for _,_,opts,_ in rows for a,b,_ in opts)})
    maxima = {}
    tested = roots = events_seen = joint = 0
    def observe(u,v,right):
        nonlocal tested,joint
        tested += 1
        f,g,h = total[:3]
        wins = min(total[3:])
        ok = (f>=thresholds[0] and g>=thresholds[1] and h>=thresholds[2] and
              (phase=="S" or wins>0))
        joint += int(ok)
        def update(key,score):
            if key not in maxima or score>maxima[key][0]:
                maxima[key] = (score,pivot,(u,v,right),total.copy())
        update("sum",(f,g,h))
        update("group",(g,f,h))
        update("hits",(h,f,g))
        if h>=thresholds[2]:
            update("sum_given_hits",(f,g,h))
        if f>=thresholds[0] and g>=thresholds[1]:
            update("hits_given_means",(h,wins,f,g))
        if ok:
            update("eligible",(f,g,h,wins))

    for pivot in pivots:
        total = [0]*(len(METHODS)+2)
        current = [None]*len(rows)
        def change(i,z):
            if current[i]==z:
                return
            before = current[i]
            current[i] = z
            if before is None:
                for j,v in enumerate(values[i][z]):
                    total[j] += v
            else:
                before_values = values[i][before]
                for j,v in enumerate(values[i][z]):
                    total[j] += v-before_values[j]
        events = transitions(rows,pivot)
        roots += len(events)
        check(len(events[BEGIN])==len(rows),"start")
        for (u,v) in sorted(events,key=cmp_to_key(compare)):
            batch = events[(u,v)]
            events_seen += len(batch)
            for i,a,b in batch:
                change(i,a)
            observe(u,v,False)
            if u!=v and any(a!=b for i,a,b in batch):
                for i,a,b in batch:
                    change(i,b)
                observe(u,v,True)
    out = {}
    seen = {}
    for key,(_,pivot,(u,v,right),expected) in maxima.items():
        x = point(u,v,right)
        if (pivot,x) not in seen:
            seen[(pivot,x)] = evaluate_at(rows,pivot,x)
        observed,stamp = seen[(pivot,x)]
        check(expected==observed,"extremum")
        out[key] = dict(hit_weight=str(x),empty_bonus=str((pivot[0]+pivot[1]*x)/SCALE),
                        sum=expected[0],hits=expected[2],group=str(Fraction(expected[1],den)),
                        mean=round(expected[0]/len(rows)/10000,10),
                        group_mean=round(expected[1]/den/10000,10),balance=expected[3:],decision=stamp)
    return dict(pivots=len(pivots),roots=roots,updates=events_seen,tests=tested,eligible=joint,
                thresholds=thresholds,weight=den,maxima=out)


def load_rows(path,p):
    ref = read("set_value_path.json")
    check(p in LOCKED and ref["locked"]==LOCKED and ref["scale"]==SCALE and
          ref["methods"]==list(METHODS) and ref["results"][p]["packet"]==digest(path/p),"private path")
    return json.loads((path/p).read_bytes())


def run(path,p):
    rows = load_rows(path,p)
    return dict(phase=p,source=digest(Path(__file__)),receipt=digest(Path(__file__).with_name("set_value_path.json")),
                mix=solve(rows,p,True),surface=solve(rows,p))


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]),sys.argv[2]),sort_keys=True,indent=2))
