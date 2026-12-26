"""Independent small exact test. Compare all prediction vectors, including ties on boundaries."""
from collections import Counter
from fractions import Fraction
from itertools import combinations
from pathlib import Path
from random import Random
import json

from set_value_path import MASS,check,digest,dump,pieces,pin
from set_value_surface import LOW,transitions


def masks(n):
    return [sum(1<<i for i in entries) for k in range(1,1+n) for entries in combinations(range(n),k)]


def all_lines(law,n):
    lines = []
    for act in masks(n):
        f = sum(Fraction(2*weight*(key&act).bit_count(),act.bit_count()+key.bit_count())
                for key,weight in law.items())
        delta = f-law.get(0,0)
        slope = law.get(act,0)-f
        lines.append((delta,slope,act))
    return lines


def full_menu(cases,stats):
    choices = [all_lines(d,n) for d,n in cases]
    options = sum(choices,[])
    # All intersections, including dominated lines, between and within tasks.
    critical = {Fraction(0),Fraction(1)}
    for (a,b,_),(c,d,_) in combinations(options,2):
        if d!=b:
            x = (a-c)/(d-b)
            if 0<=x<=1:
                critical.add(x)
    samples = sorted(critical)
    frontier = set()
    for x in [*samples,*[(u+v)/2 for u,v in zip(samples,samples[1:])]]:
        menu = []
        for lines in choices:
            if not lines:
                menu.append((0,Fraction(-2*MASS)))
                continue
            top = max(a+b*x for a,b,_ in lines)
            menu.append((next(r for a,b,r in lines if a+b*x==top),top))
        for cost in {-MASS-1,*[v for z,v in menu if z]}:
            frontier.add(tuple(z if v>cost else 0 for z,v in menu))
            stats["direct_cells"] += 1
    return frontier


def canonical(cases,stats):
    rows = [[1,0,pieces(d,n),[]] for d,n in cases]
    pivots = {LOW,(0,0),*((a,b) for _,_,opts,_ in rows for a,b,z in opts)}
    frontier = set()
    for pivot in pivots:
        events = transitions(rows,pivot)
        result = [None]*len(rows)
        for t in sorted(events,key=lambda q:Fraction(*q)):
            for side in (1,2):
                for update in events[t]:
                    result[update[0]] = update[side]
                check(None not in result,"axis")
                frontier.add(tuple(result))
                stats["pivot_cells"] += 1
    return frontier


def run():
    table = []
    counters = Counter()
    rand = Random(5817)
    for index in range(60):
        if index==0:
            cases = [({0:MASS},0),({0:MASS//2,2:MASS//2},1),({1:MASS//2,2:MASS//2},2)]
        elif index==1:
            cases = [({3:MASS},1),({0:3*MASS//8,1:3*MASS//8,2:MASS//4},2),({4:MASS},2)]
        elif index==2:
            cases = [({1:MASS},2)]*3
        else:
            cases = []
            for j in range(4):
                n = rand.randrange(4)
                m = rand.choice([1,2,3,4,6,8,12,16])
                law = Counter()
                for k in range(m):
                    law[rand.randrange(1<<(n+(j&1)))] += MASS//m
                check(sum(law.values())==MASS,"synthetic law")
                cases.append((dict(law),n))
        expected = full_menu(cases,counters)
        fast = canonical(cases,counters)
        check(expected==fast,"decision surface")
        counters["batches"] += 1
        counters["cases"] += len(cases)
        counters["vectors"] += len(expected)
        table.append(sorted(expected))
    return dict(counts=counters,vectors=pin(dump(table)),source=digest(Path(__file__)))


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
