"""Independent projection by Hamming distance and exact validation of the greedy ties."""
from collections import Counter
from fractions import Fraction as F
import json
from math import comb,lcm
from pathlib import Path
import sys

from menu_fit import WAVES,load
from menu_rules import pins,source_surface,train
from menu_score import aggregate
from menu_walsh import propose
from offspring_rules import load_table
from replay import HERE,digest,read,same


def kernel(distance,order):
    return sum((-1)**i*comb(distance,i)*comb(8-distance,j-i)
               for j in range(order+1) for i in range(j+1))


def distance_check(surface):
    # Group all input values by their Hamming distance from each output.
    distances=[]
    for m in range(256):
        groups=[0]*9
        for j,x in enumerate(surface.value):
            groups[(m^j).bit_count()]+=x
        distances.append(groups)
    for order in (1,2,4,8):
        k=[kernel(d,order) for d in range(9)]
        expect=[sum(w*q for w,q in zip(row,k,strict=True)) for row in distances]
        same(expect,surface.evaluate(order),"Hamming projection")


def exact_menu(surfaces,order):
    # Use an independent common denominator and never round, even to shortlist.
    denominators=[s.divisor for s in surfaces]
    scale=lcm(*denominators)
    rank=[s.ranks for s in surfaces]
    values=[s.evaluate(order) for s in surfaces]
    n=len(surfaces)
    chosen=[0]*n
    # Process one column at a time to bound temporary big integers.
    multiplier=[scale//d for d in denominators]
    table=[0]
    for _ in range(7):
        best=None
        for m in range(1,256):
            if m in table:
                continue
            action=[m if row[m]<row[old] else old for old,row in zip(chosen,rank,strict=True)]
            score=sum(v[j]*w for v,j,w in zip(values,action,multiplier,strict=True))
            if best is None or score<=best[0]:
                candidate=(score,sum(v[m]*w for v,w in zip(values,multiplier,strict=True)),m,action)
                if best is None or candidate<best:
                    best=candidate
        table.append(best[2])
        chosen=best[3]
    return table


def verify(archive,cache):
    total=Counter()
    history=[]
    for batch in "EFG":
        for name in read("offspring_"+batch+"_lock.json")["sources"]:
            surface=source_surface(load_table(archive,name,"masks"),load_table(archive,name,"all"))
            distance_check(surface)
            history.append(surface)
    for wave in WAVES:
        lock=read("menu_"+wave+"_lock.json")
        report=read("menu_"+wave+"_score.json")
        same(report["lock"],digest(HERE/("menu_"+wave+"_lock.json")),"evaluation commitment")
        same(lock["code"],pins(),"code pins")
        same(lock["rules"],train(wave,archive,cache,precision=17)[0],"different precision")
        for k in (0,1,2,4,8):
            same(exact_menu(history,k),propose(history,k)["masks"],"unrounded full scan")
            total["menus"]+=1
        same(exact_menu(history[-6:],2),lock["rules"]["reset"]["masks"],"reset")
        total["menus"]+=1
        comparisons,values=aggregate(lock,report["sources"])
        same(comparisons,report["comparisons"],"all held-out scores")
        same({str(k):str(v) for k,v in values.items()},report["costs"],"update")
        for key,row in report["sources"].items():
            p=cache/(key+"_all.json")
            same(digest(p),row["ceiling"],"complete archive")
            surface=source_surface(load(cache,key,"masks"),json.loads(p.read_bytes()))
            distance_check(surface)
            history.append(surface)
        total["waves"]+=1
    total["surfaces"]=len(history)
    total["projection_values"]=len(history)*256*4
    return dict(counts=dict(total),source=digest(Path(__file__)))


if __name__=="__main__":
    print(json.dumps(verify(*(Path(p).resolve() for p in sys.argv[1:])),sort_keys=True,indent=2))
