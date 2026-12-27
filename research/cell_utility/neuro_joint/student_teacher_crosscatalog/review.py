"""Second derivation from cue coverage, integer value layers and unnormalized histories."""
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from itertools import permutations
import json
from math import comb,lcm
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

from ..student_teacher_crossbuy.audit import check,edges,stop,ROOT,FEE,LAST

HOME = Path(__file__).parent
HAZARD = F(1,2)
ORDERS = tuple(permutations(range(4)))
FULL = (0,)*5+(1,)


@lru_cache(None)
def menu(m):
    if m is None:
        return ((15,1),)
    masks = []
    for mask in range(1,16):
        k = mask.bit_count()
        ways = sum((-1)**(k-j)*comb(k,j)*j**m for j in range(k+1))
        if ways:
            masks.append((mask,ways))
    check(sum(x for _,x in masks)==4**m)
    return tuple(masks)


@lru_cache(None)
def counts(order,m):
    # Select the first item in the priority order among the set present in
    # the menu. Each subset gets its exact number of onto sequences.
    wins = [0]*4
    for mask,n in menu(m):
        chosen = next(i for i in order if mask>>i&1)
        wins[chosen] += n
    return tuple(wins)


@lru_cache(None)
def kernel(state):
    moves = []
    for option in edges(state,True):
        check(all(num%sum(v)==0 for v,num in option.items()))
        moves.append(tuple((v,num//sum(v)) for v,num in option.items()))
    return tuple(moves)


def states():
    layers = [[ROOT]]
    for _ in range(LAST):
        layers.append(sorted({after for now in layers[-1] for group in kernel(now)
                              for after,_ in group}))
    return layers


def prepare(layers):
    costs = {}
    unit = FEE.denominator
    reveal = stop(FULL,HAZARD)[0]
    for v in layers[-1]:
        lo,hi = stop(v,HAZARD)
        costs[v] = (lo*sum(v),hi*sum(v),reveal*sum(v))
        unit = lcm(unit,*(x.denominator for x in costs[v]))
    return unit,{v:tuple(int(x*unit) for x in c) for v,c in costs.items()}


def choose(remaining,m,layers,numbers,unit,factor):
    selected = []
    policy = {}
    scale = unit
    values = numbers
    for t in reversed(range(remaining)):
        scale *= factor
        power = scale//unit
        one = {}
        for v in layers[t]:
            k = kernel(v)
            request_fee = scale//25*2*sum(v)
            dest = []
            for j in range(3):
                weighted = tuple(sum(mass*values[u][j] for u,mass in branch) for branch in k)
                order = tuple(sorted(range(4),key=weighted.__getitem__))
                purchased = request_fee+sum(w*c for w,c in zip(weighted,counts(order,m),strict=True))
                end = numbers[v][j%2]*power
                dest.append(min(purchased,end))
                if j==1:
                    policy[t,v] = order if t==0 or purchased<end else ()
                if t==0:
                    selected.append(F(purchased,scale*sum(ROOT)))
            one[v] = tuple(dest)
        values = one
    return selected,policy


def forward(layers,m,policy,factor):
    # Unnormalized mass assigned to each hidden map at v is weight*v[g].
    paths = Counter({ROOT:1})
    stopping = []
    low = high = 0
    storage = bytearray()
    divisor = sum(ROOT)
    for t,layer in enumerate(layers):
        later = Counter()
        done = 0
        for v in layer:
            order = () if t==LAST else policy[t,v]
            if t<LAST:
                storage.append(ORDERS.index(order) if order else 24)
            n = paths[v]
            if not n:
                continue
            if order:
                for count,moves in zip(counts(order,m),kernel(v),strict=True):
                    for new,w in moves:
                        later[new] += n*w*count
            else:
                mass = n*sum(v)
                done += mass
                a,z = stop(v,HAZARD)
                low += F(mass,divisor)*a
                high += F(mass,divisor)*z
        stopping.append(F(done,divisor))
        paths = later
        divisor *= factor
    check(sum(stopping)==1 and not paths)
    return stopping,low,high,sha256(storage).hexdigest()


def reproduce(layers,m,numbers,unit):
    factor = 8*sum(v for _,v in menu(m))
    (a,z,free),policy = choose(LAST,m,layers,numbers,unit,factor)
    times,lo,hi,trace = forward(layers,m,policy,factor)
    k = sum(t*p for t,p in enumerate(times))
    check(z==hi+k*FEE and a<=lo+k*FEE)
    l,h = stop(ROOT,HAZARD)
    gain = l-z
    item = dict(positive_budget=(gain,h-a),chosen_policy=(gain,h-lo-k*FEE),
                unlimited_upper=h-free,mean=k,fee=FEE*k,commands=trace,
                stopping=times,payload=2*k+6,per_query=gain/k,per_byte=gain/(2*k+6))
    if m is not None:
        seen = k*sum(F(3,4)**j for j in range(m))
        item.update(supply=m*k,scans=seen,per_inspection=gain/seen,per_candidate=gain/(m*k))
    return item


def compare(item,record,grid):
    code = json.dumps(item,sort_keys=True,default=str,separators=(",",":")).encode()
    check(sha256(code).hexdigest()==record["exact_sha256"])
    check(set(record)==set(item)|{"exact_sha256"})
    for key,x in item.items():
        if key=="commands":
            check(record[key]==x)
            continue
        both = isinstance(x,(list,tuple))
        for i,(number,q) in enumerate(zip(x if both else [x],record[key] if both else [record[key]],strict=True)):
            upper = key=="unlimited_upper" or key in ("positive_budget","chosen_policy") and i==1
            check(-1<grid*number-q<=0 if upper else 0<=grid*number-q<1)


def run():
    tick = process_time_ns(),perf_counter_ns()
    raw = (HOME/"results.json").read_bytes()
    report = json.loads(raw)
    layers = states()
    unit,numbers = prepare(layers)
    check(report["known_capacity_rows"]==sum(map(len,layers[:-1])))
    rows = {}
    counts_seen = 0
    for m in (*range(1,33),None):
        item = reproduce(layers,m,numbers,unit)
        compare(item,report["cases"][str(m) if m else "full"],report["grid"])
        rows[m] = item["positive_budget"]
        counts_seen += len(menu(m))
    for idx,key in enumerate(("first_certain","first_possible")):
        check(report[key]==next((m for m,x in rows.items() if m and x[idx]>0),None))
    out = dict(source=sha256(raw).hexdigest(),support_subsets=counts_seen,
               cases=len(rows),state_cases=len(rows)*sum(map(len,layers)),
               common_denominator_bits=unit.bit_length())
    return out,dict(total=[process_time_ns()-tick[0],perf_counter_ns()-tick[1]])


if __name__=="__main__":
    check(len(sys.argv)==2)
    result,times = run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(times,sort_keys=True,indent=2),file=f)
    print(json.dumps(result,sort_keys=True,indent=2))
