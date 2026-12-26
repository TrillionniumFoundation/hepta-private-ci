"""Retrospective reachability under progressively relaxed scoring rules."""
from collections import Counter
from fractions import Fraction
from itertools import combinations,product
import json
from pathlib import Path

from meter_paths import arms,read
from meter_review import HERE,check


def options(j):
    return [j]+sorted([j^1,j^2,j^4])


def discrete(f,parent,vertices,has_history):
    # Vertices contain the sum of five weeks, 5*worst, 5*prior.
    def score(k):
        a,b,c = vertices[k]
        value = 3*a
        if f%2:
            value += b-a
        weight = 15
        if f>=4 and has_history:
            value += 3*(c//5)
            weight += 3
        if f in (2,3,6,7) and k!=parent:
            value += weight*10000
        return value
    return min(options(parent),key=score)


def achievable(parent,child,vertices):
    if parent==child:
        return True  # any sufficiently large common switching cost
    # x,y,1-x-y weight mean, worst and historical mean.
    # Every inequality is A*x+B*y+C >= 0, strict where ties go to a rival.
    lines = [(1,0,0,False),(0,1,0,False),(-1,-1,1,False)]
    for other in options(parent):
        if other==child:
            continue
        a,b,c = [x-y for x,y in zip(vertices[other],vertices[child],strict=True)]
        lines.append((a-c,b-c,c,other==parent or other<child))
    corners = set()
    for (a,b,c,_),(d,e,h,_) in combinations(lines,2):
        det = a*e-d*b
        if not det:
            continue
        x,y = Fraction(b*h-e*c,det),Fraction(c*d-h*a,det)
        if all(u*x+v*y+w>=0 for u,v,w,_ in lines):
            corners.add((x,y))
    if not corners:
        return False
    # The barycentre is strictly feasible iff each strict constraint is
    # positive at some vertex. This includes line and singleton regions.
    x = sum(q for q,_ in corners)/len(corners)
    y = sum(q for _,q in corners)/len(corners)
    return all(a*x+b*y+c>0 for a,b,c,strict in lines if strict)


def graphs(rows):
    fixed,relaxed = [],[]
    for g,r in enumerate(rows[:-1]):
        scores = []
        for i,weeks in enumerate(r["weeks"]):
            past = rows[g-1]["after"]["rules"][i]//(185*g) if g else 0
            total = sum(weeks)
            scores.append((total,max(weeks)*5,5*past if g else total))
        grid = {}
        simplex = {}
        for parent in range(8):
            winners = [discrete(f,parent,scores,g>0) for f in range(8)]
            check(winners[parent]==r["successors"][parent],"published choice")
            grid[parent] = sorted(set(winners))
            simplex[parent] = [i for i in options(parent) if achievable(parent,i,scores)]
            check(set(grid[parent])<=set(simplex[parent]),"relaxation")
        fixed.append(grid)
        relaxed.append(simplex)
    return fixed,relaxed


def sweep(records):
    fixed,relaxed = graphs(records)
    base = arms(records[1:])
    low = min(q["cost"] for q in base.values())
    best = [q for q in base.values() if q["cost"]==low]
    reads,hits = min(x["reads"] for x in best),max(x["hits"] for x in best)
    counts = {k:Counter() for k in ("bits","simplex","adjacent")}
    costs = {}
    successes = {}
    for flips in product((0,1,2,4),repeat=9):
        node = 0
        route = [node]
        grid = flex = True
        value = used = correct = changes = wins = switched = 0
        for g,flip in enumerate(flips):
            j = node^flip
            grid = grid and j in fixed[g][node]
            flex = flex and j in relaxed[g][node]
            choices = records[g+1]["learners"]
            current = choices[j]
            value += current["cost"]
            used += current["reads"]
            correct += current["hits"]
            changes += current["actions"]!=choices[node]["actions"]
            switched += current["cost"]-choices[node]["cost"]
            wins += current["cost"]<choices[0]["cost"]
            node = j
            route.append(j)
        test = value<low and used<=reads and correct>=hits and changes>=2 and wins>=6 and switched<0
        for tag,allowed in (("bits",grid),("simplex",flex),("adjacent",True)):
            if allowed:
                t = counts[tag]
                t["paths"] += 1
                t["cheaper"] += int(value<low)
                t["full"] += int(test)
                if tag not in costs or value<costs[tag]["loss"]:
                    costs[tag] = dict(loss=value,path=route,excess=value-low)
                if test and (tag not in successes or value<successes[tag]["loss"]):
                    successes[tag] = dict(loss=value,path=route,wins=wins,delta=switched,
                                          hits=correct,reads=used,changes=changes)
    prior = json.loads((HERE/"meter_paths.json").read_bytes())
    check(counts["adjacent"]["full"]==prior["oracle_counts"]["all_pass"] and
          costs["adjacent"]["loss"]==prior["witness"]["all"]["cost"],"path oracle")
    return dict(counts=counts,best=costs,feasible=successes,control=low,
                discrete=fixed,continuum=relaxed)


if __name__=="__main__":
    print(json.dumps(sweep(read()),sort_keys=True,indent=2))
