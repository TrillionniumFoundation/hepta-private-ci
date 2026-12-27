"""Select a cue from a fixed number of fresh indexed groups per prepaid step."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

from ..student_teacher_crossbuy import buy as b

ROOT,RATE,check = b.ROOT,F(1,2),b.check
HOME = Path(__file__).parent
CASES = (*range(1,33),None)


def rank_mass(m):
    # Index j is the best rank present. The finite menu is drawn *after*
    # committing and is not carried across stages.
    if m is None:
        return (F(1),F(0),F(0),F(0))
    check(type(m) is int and m>0)
    row = tuple(F((4-j)**m-(3-j)**m,4**m) for j in range(4))
    check(sum(row)==1 and min(row)>=0)
    return row


def request(group, later, mass):
    costs = [b.charge(option,later) for option in group]
    order = tuple(sorted(range(4),key=lambda i:(costs[i],i)))
    return sum(w*costs[i] for i,w in zip(order,mass,strict=True)),order


def tables(levels,m):
    weights = rank_mass(m)
    perfect = b.price(b.KNOWN,RATE)[0]
    policy = {}
    future = [{},{},{}]
    root = []
    for t in reversed(range(b.CAP+1)):
        stage = [{},{},{}]
        for state in levels[t]:
            a,z = b.price(state,RATE)
            if t==b.CAP:
                for j,x in enumerate((a,z,perfect)):
                    stage[j][state] = x
                continue
            kernel = b.options(state,True)
            for j,stop in enumerate((a,z,a)):
                expected,order = request(kernel,future[j],weights)
                stage[j][state] = min(stop,expected)
                if j==1:
                    # Record the best positive-budget protocol, even when
                    # declining before its first step is strictly better.
                    policy[t,state] = order if t==0 or expected<stop else ()
                if t==0:
                    root.append(expected)
        future = stage
    a,z,relaxed = root
    check(relaxed<=a<=z)
    return root,policy


def evaluate(m,policy):
    mass = rank_mass(m)
    probs = Counter({ROOT:F(1)})
    stopped = [F(0)]*(b.CAP+1)
    exact = pessimistic = F(0)
    for t in range(b.CAP+1):
        more = Counter()
        for state,w in probs.items():
            order = policy[t,state] if t<b.CAP else ()
            if not order:
                stopped[t] += w
                a,z = b.price(state,RATE)
                exact += w*a
                pessimistic += w*z
            else:
                kernel = b.options(state,True)
                for p,i in zip(mass,order,strict=True):
                    if p:
                        for other,q in kernel[i]:
                            more[other] += w*p*q
        probs = more
    check(sum(stopped)==1)
    mean = sum(t*w for t,w in enumerate(stopped))
    paid = b.FEE*mean
    return stopped,mean,paid+exact,paid+pessimistic


def digest(levels,policy):
    commands = [b.PERMS.index(policy[t,row]) if policy[t,row] else 24
                for t,layer in enumerate(levels[:-1]) for row in layer]
    return sha256(bytes(commands)).hexdigest()


def solve(levels,m):
    (a,z,relaxed),policy = tables(levels,m)
    times,k,low,high = evaluate(m,policy)
    check(high==z and low>=a)
    before,after = b.price(ROOT,RATE)
    minimum,maximum = before-z,after-a
    payload = 2*k+6
    entry = dict(positive_budget=(minimum,maximum),
                 chosen_policy=(before-high,after-low),
                 unlimited_upper=after-relaxed,mean=k,fee=b.FEE*k,
                 commands=digest(levels,policy),stopping=times,
                 payload=payload,per_query=minimum/k,per_byte=minimum/payload)
    if m is not None:
        scans = k*4*(1-F(3,4)**m)
        supply = k*m
        check(k<=scans<=supply)
        entry.update(supply=supply,scans=scans,per_inspection=minimum/scans,
                     per_candidate=minimum/supply)
    return entry


def endpoints(result,prior):
    for key,name in (("1","random"),("full","targeted")):
        record = prior["profiles"]["1/2"][name]
        actual = result[key]
        check(actual["positive_budget"]==tuple(map(F,record["forced_optimum"])))
        check(actual["unlimited_upper"]==F(record["unlimited_forced_upper"]))
        check(actual["mean"]==F(record["forced_conservative"]["count"]))


GRID = 10**12


def compact(entry):
    # The exact rationals are recomputable and bound by this digest.
    raw = json.dumps(entry,sort_keys=True,separators=(",",":"),default=str).encode()
    out = dict(exact_sha256=sha256(raw).hexdigest())
    for key,x in entry.items():
        if key=="commands":
            out[key] = x
        elif key in ("positive_budget","chosen_policy"):
            out[key] = [x[0]*GRID//1,-((-x[1]*GRID)//1)]
        elif key=="stopping":
            out[key] = [i*GRID//1 for i in x]
        elif key=="unlimited_upper":
            out[key] = -((-x*GRID)//1)
        else:
            out[key] = x*GRID//1
    return out


def run():
    tick = process_time_ns(),perf_counter_ns()
    levels = b.tree()
    base = (HOME.parent/"student_teacher_crossbuy"/"results.json").read_bytes()
    cases = {str(m) if m is not None else "full":solve(levels,m) for m in CASES}
    endpoints(cases,json.loads(base))
    for i in (0,1):
        values = [p["positive_budget"][i] for p in cases.values()]
        check(values==sorted(values))
    def first(j):
        return next((m for m in CASES[:-1] if cases[str(m)]["positive_budget"][j]>0),None)
    answers = dict(source=sha256(base).hexdigest(),grid=GRID,
        cases={k:compact(v) for k,v in cases.items()},
        first_possible=first(1),first_certain=first(0),
        known_capacity_rows=sum(len(level) for level in levels[:-1]))
    return answers,dict(total=[process_time_ns()-tick[0],perf_counter_ns()-tick[1]])


if __name__=="__main__":
    check(len(sys.argv)==2)
    data,times = run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(times,sort_keys=True,indent=2),file=f)
    print(json.dumps(data,sort_keys=True,indent=2,default=str))
