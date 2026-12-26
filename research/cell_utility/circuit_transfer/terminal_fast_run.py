"""Exact sign filter replay, branch diagnostics, adversarial rounding contacts and timing."""
from collections import defaultdict
from fractions import Fraction as F
from itertools import chain
import json
import math
from pathlib import Path
from statistics import median
import sys
import tempfile
import time

from native_head import check
from terminal_integer_hia import build as full
from terminal_integer_run import new_cases, blocks, invalid
from terminal_reference import bits, real, value
from terminal_run import cases
from terminal_exact import more, exact, FRAME
from terminal_fast_hia import build, S, TOL, UNCERTAIN


def estimate(row):
    p,c,t = [int(S*value(x)) for x in row]
    q = abs(2*p-S)
    x = max(-S,min(S,c-t))
    return q*(7*S+5*x)-S*5*(S-abs(x))


def predict(row):
    ans = estimate(row)
    p = value(row[0])
    if p==F(1,2) or ans<=-TOL:
        return 0
    if ans>TOL:
        return 5 if p>F(1,2) else 4
    return UNCERTAIN


def edge_cases():
    # Integer witnesses with L-R equal to b*S on each side of the cutoff.
    design = [(0,0,0,2),(1,282563638,536870912,12),(-1,536870912,429496730,2),
              (43,717225984,864046336,2),(44,766958452,1073741824,2),
              (-43,596523226,536870912,2),(45,610594560,566231040,2),
              (-45,66830400,150994944,12), (44,22,0,2)]
    for b,q,d,side in design:
        x = (d-S if side==2 else S-d)/S
        c,t = max(0.,x),max(0.,-x)
        for sign in (-1,1):
            p = .5+sign*q/(2*S)
            row = tuple(map(bits,(p,c,t)))
            check(estimate(row)==b*S,"cutoff witness")
            for point in (p,math.nextafter(p,0.),math.nextafter(p,1.)):
                for C in (c,math.nextafter(c,math.inf)):
                    for T in (t,math.nextafter(t,math.inf)):
                        yield tuple(map(bits,(point,C,T))),"cutoff"


def paired(h,base,frames,gold):
    methods = [("full",lambda:blocks(base,frames,256)),
               ("filter",lambda:blocks(h,frames,256)),
               ("host",lambda:[exact(f) for f in frames])]
    for _,fn in methods:
        check(fn()==gold,"warmup")
    times = defaultdict(list)
    for i in range(12):
        j = i%3
        order = methods[j:]+methods[:j]
        for label,fn in (order if i<6 else order[::-1]):
            t = time.process_time_ns()
            out = fn()
            elapsed = time.process_time_ns()-t
            check(out==gold,"timing")
            times[label].append(elapsed)
    summary = dict(cpu_ns=times,median_ns_per_frame={k:median(v)/len(frames) for k,v in times.items()})
    for ref in ("full","host"):
        pairs = [a/b for a,b in zip(times[ref],times["filter"])]
        summary[ref+"_over_filter"] = dict(median=median(pairs),filter_faster=sum(x>1 for x in pairs))
    return summary


def run(hia,cc,source):
    with tempfile.TemporaryDirectory() as tmp:
        h,meta = build(hia,cc,source,Path(tmp))
        marker,diagnostic = build(hia,cc,source,Path(tmp),True)
        old,baseline = full(hia,cc,source,Path(tmp))
        result = dict(native=meta,diagnostic=diagnostic,baseline=baseline,rejections=invalid(h))
        rows = defaultdict(list)
        for r,g in chain(cases(),more(),new_cases(),edge_cases()):
            rows[g].append(r)
        groups,measure = {},{}
        for g,entries in rows.items():
            gold = [real(*map(value,row))[1] for row in entries]
            frames = [FRAME.pack(*r) for r in entries]
            marks = blocks(marker,frames,256)
            check(marks==[predict(r) for r in entries],"marker")
            check(all(m==UNCERTAIN or m==a for m,a in zip(marks,gold)),"filter")
            check(blocks(h,frames,256)==gold,"final")
            groups[g] = dict(n=len(entries),fallback=marks.count(UNCERTAIN),error=0)
            if len(entries)>=4096:
                measure[g] = frames,gold
        result.update(groups=groups,cost={k:paired(h,old,*v) for k,v in measure.items()})
    return result


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
