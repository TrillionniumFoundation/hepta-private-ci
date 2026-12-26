"""The evaluator and synthetic source know these parameters. The decision rule only gets scores."""
from random import Random

from . import protocol as p

m = p.basis.previous
d,s,check = m.d,m.t.s,p.check
EXPOSED,STANDARD,VARIED = "exposed","standard","varied"
COUNTS = {EXPOSED:1,STANDARD:16,VARIED:16}
CASES = {k:(rate*16,size) for k,(rate,size) in s.CASES.items()}


def rng(seed,mode,k,suffix):
    return Random(f"teacher-switch-v1/{seed}/{mode}/{k}/{suffix}")


def cohort(seed,mode,k):
    check(mode in COUNTS and 0<=k<COUNTS[mode])
    rows = []
    specs = rng(seed,mode,k,"spec")
    for slot in range(p.SLOTS):
        if mode==VARIED:
            rate = specs.randrange(32) if slot<24 else specs.randrange(32,257)
            row = (rate,specs.randrange(1,4))
        else:
            row = CASES[d.source(slot)[0]]
        rows.append((slot,*row))
    if mode==EXPOSED:
        return tuple(rows[i] for i in m.m.order_map())
    rng(seed,mode,k,"shuffle").shuffle(rows)
    return tuple(rows)


def draw(generator,rate,size):
    check(0<=rate<=256 and 0<=size<=3)
    target,peer = generator.sample(range(4),2)
    before = generator.randrange(2)
    color = generator.randrange(256)<rate
    kind = "color" if color else "blind"
    rows = []
    for j in range(4):
        count = size if size else generator.randrange(1,4)
        products = [(generator.randrange(4),generator.randrange(3)) for _ in range(count)]
        if j==target:
            products[generator.randrange(count)] = (0,0)
        fields = (int(color and any(v==0 for v,c in products)),int(color and any(c==0 for v,c in products)),
                  int(color and (0,0) in products))
        rows.append(s.z.p.order(kind,j,before,(target,peer),fields))
    return s.z.p.World(kind,before,(False,)*4,tuple(rows),1<<target)


def sequence(seed,mode,k,row):
    slot,rate,size = row
    count = p.PREFIX+p.FIT
    if mode==EXPOSED:
        return s.stream(seed,*d.source(slot),count)
    stream = rng(seed,mode,k,slot)
    return (draw(stream,rate,size) for _ in range(count))
