"""Find sharp costs for shared randomized thresholds and domain-specific thresholds."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import mass as m,hull as u

check,h,HERE = m.check,m.h,m.HERE
PRICES = (F(0),F(1,4),F(1,2),F(1),F(2),F(4))
FILES = ("PLAN.md","hull.py","mass.py","solve.py","test_hull.py")


def gain(pair,r,d):
    return pair[2*d]-r*pair[2*d+1]


def target(base,r):
    return [max([(F(0),"never",F(1))]+[
         (gain(line,r,d),k,q) for k,q,line in base]) for d in range(2)]


def relative(candidates,r,goal):
    common,free = [],[]
    for k in m.MIX:
        pts = [((k,q,q),gain(line,r,0)-goal[0][0],gain(line,r,1)-goal[1][0])
               for q,line in candidates[k]]
        common.extend(pts)
        x,a = max((x,key[1]) for key,x,y in pts)
        y,b = max((y,key[2]) for key,x,y in pts)
        free.append(((k,a,b),x,y))
    return dict(shared=common,per_domain=free)


def search(lines,base):
    solved = {}
    for r in PRICES:
        best = target(base,r)
        clouds = relative(lines,r,best)
        solved[str(r)] = dict(controls=best,**{k:u.crossing(v) for k,v in clouds.items()})
    splits = {F(0),F(4)}
    for d in range(2):
        pool = [(F(0),F(0))]+[(v[2*d],-v[2*d+1]) for k,q,v in base]
        splits.update(u.knots(pool,F(0),F(4)))
    cuts = sorted(splits)
    checks = {k:[] for k in ("shared","per_domain")}
    for r in cuts:
        clouds = relative(lines,r,target(base,r))
        for k,values in clouds.items():
            checks[k].append(u.feasible(values))
    coverage = {}
    for k,limits in checks.items():
        pieces = [u.join(a,b) for a,b in zip(limits,limits[1:])]
        global_range = (F(0),F(1))
        for piece in pieces:
            global_range = u.join(global_range,piece)
        coverage[k] = dict(cells=pieces,global_separator=global_range,
                           certified=sum(p is not None for p in pieces))
    return dict(grid=solved,cuts=cuts,certificate=coverage)


def summary(tables,lines,r):
    return {k:[dict(best=max(gain(v,r,d) for _,v in lines[k]),
                       score_only=sum((max(F(0),4*a-b-r*(a+b))
                                       for _,a,b in tables[d][k]),F(0))) for d in range(2)]
            for k in m.BASIS}


def solve(repo):
    tables,locks,clocks = m.rebuild(repo)
    start = h.now()
    files = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}
    lines,fixed = m.curves(tables)
    symmetric = [(k,q,line) for k in m.CONTROLS for q,line in lines[k]]
    asymmetric = [(k,F(1,5),fixed[k]) for k in m.CONTROLS]
    result = dict(files=files,source=locks,points={k:len(v) for k,v in lines.items()},
                  curves=m.identity([lines[k] for k in m.BASIS]),
                  bounds={str(r):summary(tables,lines,r) for r in PRICES},
                  symmetric=search(lines,symmetric),fixed_controls=search(lines,asymmetric))
    clocks["solve"] = h.elapsed(start)
    return result,clocks


if __name__=="__main__":
    check(len(sys.argv)==3)
    result,times = solve(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(times,sort_keys=True,indent=2),file=f)
    print(json.dumps(result,sort_keys=True,default=str,separators=(",",":")))
