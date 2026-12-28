"""Native closed-form row updates against count ratios and the old autonomous decoder."""
from collections import Counter
from dataclasses import replace
from fractions import Fraction as F
from hashlib import sha256
import json
from random import Random
from struct import pack
import sys

from native_checks import check
from native_entry import WordMachine
from native_reference import WordFrame, host


class Table(WordMachine):
    image = "da26b60b1c5e530c15fd14746c9563cbd34071e3cb30f5f6b19feae4b7526775"


def prior(v):
    return (0.,)*(v*v) + tuple(float(j==i) for i in range(v) for j in range(v))


def table(v, lessons=(), steps=0, start=0):
    return WordFrame(v, v, prior(v), lessons, steps, start)


def optimum(v, lessons):
    pair = Counter(lessons)
    margin = Counter(x for x,y in lessons)
    p = [F(pair[x,y], margin[x]) if margin[x] else F(0) for x in range(v) for y in range(v)]
    # Exact irreducible half squared error, summed over arrivals.
    error = F(len(lessons),2) - sum(F(n*n,2*margin[x]) for (x,y),n in pair.items())
    return tuple(map(float,p)) + prior(v)[v*v:], error


def direct(f):
    w, _ = optimum(f.v, f.lessons)
    return host(replace(f, weights=w, lessons=()))


def checks(engine):
    rng = Random(5282804)
    digest = sha256()
    frames = 0
    for v in range(2,17):
        for n in (0,1,3,8,31,255,1021):
            lessons = tuple((rng.randrange(v),rng.randrange(v)) for i in range(n))
            f = table(v, lessons, 19, rng.randrange(v))
            wanted = direct(f)
            check(engine(f)==wanted, ("mean",v,n))
            size,work = f.capacities()
            check(engine.invoke(f.input(),size+3,work+7,size)==wanted, "tail")
            check(engine(replace(f, lessons=lessons[::-1]))==wanted, "arrival order")
            digest.update(wanted[1])
            frames += 1
    for f in (table(2,((0,1),)*65536,7),table(2,((1,1),)*65535+((1,0),),7,1),
              table(16,((1,12),)*8192), table(8,((0,0),(0,7)),1024)):
        want = direct(f)
        check(engine(f)==want, "limit or tie")
        digest.update(want[1])
        frames += 1
    base = table(3,((0,1),(2,1),(1,2)),5,2)
    failures = 0
    for f in (replace(base, lessons=base.lessons+((0,3),)),
              replace(base, lessons=base.lessons+((2**64-1,1),)),
              replace(base, weights=(-0.,)+base.weights[1:]),
              replace(base, weights=base.weights[:-1]+(0.,)),
              replace(base, weights=base.weights[:-1]+(float("nan"),)),
              WordFrame(3,4,(0.,)*24,((1,2),))):
        check(engine(f)==(2,None), "invalid input")
        failures += 1
    raw = base.input()
    a,b = base.capacities()
    for input_data,m,n in [(raw,a,b-1),(raw,a-1,b),(raw[:-1],a,b),(raw+b"x",a,b)]:
        check(engine.invoke(input_data,m,n)==(1,None),"short")
        failures += 1
    check(engine(table(16,((0,3),)*8193))==(1,None),"budget")
    return dict(valid=frames, errors=failures+1, stream=digest.hexdigest())


if __name__=="__main__":
    print(json.dumps(checks(Table(sys.argv[1])),sort_keys=True))
