"""Exact null trees and a budget barrier for a sequential skip-versus-buy comparison."""
from collections import Counter,defaultdict
from fractions import Fraction
from itertools import product
import json
import os
from pathlib import Path
import sys

import numpy as np

from panel_run import HERE,check,digest,tasks
from quarter_bare import mapped
from specialization import run

LOCK = "7028be98a30afe8b13f8c5befb80b44b951da12764550148db003397b6539d83"
UNIT = 1<<24
MAX = 1<<43
BAD = (1<<64)-1


def fractional(x):
    return [x.numerator,x.denominator]


def oracle(value,signal,den,cap):
    if not (UNIT<=cap<=MAX and 0<=value<=cap and 0<=signal<=4352 and
            1920<=den<=65536 and den+signal>=2176):
        return BAD
    if value==cap:
        return value
    return min(cap,value*(den+signal-2176)//den)


def boundary(step):
    count = 0
    invalid = 0
    caps = (UNIT-1,UNIT,20*UNIT,245760*UNIT,MAX,MAX+1)
    for cap,den in product(caps,(0,1919,1920,2176,4096,65536,65537,BAD)):
        for value,signal in product((0,1,UNIT,cap-1,cap,cap+1,BAD),
                                    (0,1,255,256,2176,4352,4353,BAD)):
            reference = oracle(value,signal,den,cap)
            check(step(value,signal,den,cap)==reference,"invalid or endpoint")
            count += 1
            invalid += reference==BAD
    for den in (1920,2176,4096,65536):
        for signal in range(4353):
            for value in (0,UNIT,20*UNIT-1,20*UNIT):
                args = value,signal,den,20*UNIT
                ref = oracle(*args)
                check(step(*args)==ref,"complete gain range")
                invalid += ref==BAD
                count += 1
    return dict(cases=count,rejected=invalid)


def law(step):
    # Draw C1, E1 and E2 independently. C2 is nonnegative on every alternative branch.
    # Both current readings are identical given the past. Only the next truth differs.
    loss = Fraction(15,32)
    win = 1-loss
    check(loss*(-1088)+win*960==0,"fair quote")
    tree = []
    exhausted = Fraction(0)
    activation = Fraction(0)
    mass = defaultdict(Fraction)
    weights = defaultdict(Fraction)
    for code in product((0,1),repeat=3):
        a,b,c = [960 if x else -1088 for x in code]
        x = [i*16 for i in range(168)]
        for current,final in ((a,b),(960,c)):
            for gain in (960,960,current,960,960,960,960,final):
                old = x[-1]
                x.extend((old+64,old+64 if gain==960 else old))
            x.append(x[-1])
        g = tasks(np.array(x,dtype=np.int64)[:,None])
        check(g[:,0,:].tolist()==[[960,960,a,960,b],[960,960,960,960,c]],"raw witness")
        prob = loss**code.count(0)*win**code.count(1)
        funds = 4096
        wealth = UNIT
        path = []
        for j,(_,_,m,_,e) in enumerate(g[:,0].tolist()):
            start = funds
            if funds>=2176:
                funds += m
            middle = funds
            if funds>=1088:
                funds += e
            difference = start-funds
            wealth = step(wealth,difference+2176,1920,20*UNIT)
            check(wealth!=BAD,"signal")
            path.append([start,middle,funds,wealth])
            key = (j,code[:2*j])
            mass[key] += prob
            weights[key] += prob*difference
        check(run(g)["static"]["buy"]==funds-4096,"reference payments")
        exhausted += prob*(funds<1088)
        activation += prob*(wealth>=20*UNIT)
        tree.append(dict(code=list(code),probability=fractional(prob),path=path))
    check(sum(mass.values())==2 and len(mass)==5 and all(s<=0 for s in weights.values()),"null")
    check(exhausted==loss**3 and exhausted>Fraction(1,20) and activation==0,"power")
    return dict(tree=tree,conditional_means=[fractional(weights[k]/mass[k]) for k in sorted(mass)],
                exhaustion=fractional(exhausted),max_power=fractional(1/(20*exhausted)))


def barrier(step):
    # Maximise the exact integer product upper bound with a fixed denominator.
    upper = Fraction(1921,1920)**4096
    check(8<upper<9,"unreachable")
    series = []
    for shift in (1920,2176,4096,65536):
        value = UNIT
        for _ in range(4096):
            value = step(value,2177,shift,20*UNIT)
        check(Fraction(value,UNIT)<=upper,"unit losses")
        series.append([shift,value])
    return dict(upper_millionths=int(1000000*upper),unit_steps=series)


def stopped(step,den,ticks):
    # Exact probabilities in an i.i.d. two-payment zero-mean law. A separate audit with
    # no reserve checks the threshold itself can be reached by a valid nonzero transition.
    initial = (UNIT,0)
    mass = Counter({initial:1})
    reached = 0
    total = 1
    for t in range(ticks):
        incoming = Counter()
        for (value,score),freq in mass.items():
            for gain,num in ((-1920,17**2),(128,2*15*17),(2176,15**2)):
                update = step(value,gain+2176,den,20*UNIT)
                check(update==oracle(value,gain+2176,den,20*UNIT),"tail")
                incoming[update,score+gain] += num*freq
        mass = incoming
        total *= 32**2
        reached = sum(num for (value,_),num in mass.items() if value==20*UNIT)
        check(sum(mass.values())==total and 20*reached<=total,"optional crossing")
    return dict(denominator=den,states=len(mass),windows=ticks,crossed=fractional(Fraction(reached,total)))


def main(folder):
    fds = []
    try:
        step = mapped(folder,LOCK,"solvency",fds)["solvency_step"]
        return dict(checks=boundary(step),null=law(step),barrier=barrier(step),
                    tails=[stopped(step,k,12) for k in (1920,2176,4096)],
                    code={k:digest(HERE/k) for k in ("solvency.py","solvency_kernel.json",
                         "panel_run.py","specialization.py")})
    finally:
        while fds:
            os.close(fds.pop())


if __name__=="__main__":
    print(json.dumps(main(Path(sys.argv[1])),sort_keys=True,indent=2))
