from fractions import Fraction as F
from itertools import product
from struct import Struct

import numpy as np

from ..direct_branch.count import core,mark
from ..direct_moments.replay import tick,delta
from ..model import check


MODES = ("first","previous","hash")
REGIMES = ("task","event")
NATIVE = ("hia","c","python")
BODY = Struct("<8B")
TABLE = Struct("<4H")
Q = 255
R = 65535


def states(x,key):
    check(key in MODES and x.ndim==2 and x.shape[1]==320,"state")
    check(np.isin(x[:,[2,6,24]],(0.,1.)).all(),"binary history")
    high = mark(x,"last")
    low = x[:,6].astype("u1") if key=="previous" else mark(x,key)
    return 2*high+low


def reference(x,y):
    check(1<=len(x)==len(y)<=128 and max(x)<=3 and max(y)<=1,"flags")
    totals = [0]*8
    for b,t in zip(x,y,strict=True):
        totals[2*b+t] += 1
    return BODY.pack(*totals)


def checks(kernels,program):
    start = tick()
    initial = bytes([194])*8
    steps = []
    good = 0
    for n in (1,2,7,8,31,32,64,127,128):
        rows = [(bytes([a])*n,bytes([b])*n) for a,b in product(range(4),range(2))]
        rows.append((bytes((i//2)%4 for i in range(n)),bytes(i%2 for i in range(n))))
        for x,y in rows:
            expected = reference(x,y)
            check(all(f.invoke(x,y,initial)==(8,expected) for f in kernels.values()),"native counts")
            good += 1
        if n in (1,8,128):
            steps.append(core(program,(x,y,initial),(8,expected)))
    bad = [(b"",b"",initial),(bytes(129),bytes(129),initial),(bytes(1),bytes(2),initial)]
    for n in (1,32,128):
        x = bytes(n)
        for invalid in (4,5,128,255):
            bad.append((x[:-1]+bytes([invalid]),x,initial))
        for invalid in (2,3,5,128,255):
            bad.append((x,x[:-1]+bytes([invalid]),initial))
        bad += [(x,x,bytes(7)),(x,x,bytes(9))]
    for i,args in enumerate(bad):
        result = (0,args[-1])
        check(all(f.invoke(*args)==result for f in kernels.values()),"ignored invalid input")
        if i in (1,3,13):
            steps.append(core(program,args,result))
    return dict(good=good,bad=len(bad),steps=steps),delta(start,tick())


def summarize(rows,regime):
    check(all(sum(v)<=128 and len(v)==8 and min(v)>=0 and sum(v)>0 for v in rows),"counts")
    if regime=="event":
        check(len(rows)==1,"one event packet")
        return list(map(F,rows[0]))
    check(regime=="task" and 1<=len(rows)<=4 and max(map(sum,rows))<=32,"task bound")
    return [sum(F(row[k],sum(row)) for row in rows) for k in range(8)]


def decode(raw,regime,n):
    check(len(raw)==8,"payload length")
    values = BODY.unpack(raw)
    if regime=="event":
        check(sum(values)==n and 1<=n<=128,"event bound")
        return list(map(F,values))
    check(regime=="task" and 1<=n<=4 and abs(sum(values)-Q)<=4,"Q8 mass")
    return [F(v*n,Q) for v in values]


def probabilities(row,shrink,err=F(0)):
    check(shrink in (0,1) and len(row)==8 and sum(row)>0,"mass")
    # Binary conditional, given nonnegative reconstructed masses.
    global_p = sum(row[1::2])/sum(row)
    global_bound = min(F(1),4*err/sum(row))
    rates,bounds = [],[]
    for k in (0,4):
        mass = sum(row[k:k+4])
        parent = (row[k+1]+row[k+3])/mass if mass else global_p
        budget = min(F(1),2*err/mass) if mass else global_bound
        for j in (k,k+2):
            size = row[j]+row[j+1]
            p = (row[j+1]+shrink*parent)/(size+shrink) if size else parent
            r = min(F(1),(err+shrink*budget)/(size+shrink)) if size else budget
            rates.append(p)
            bounds.append(min(F(1),r+F(1,2*R)))
    return rates,bounds


def encoded(row,shrink):
    p,_ = probabilities(row,shrink)
    return TABLE.pack(*(round(z*R) for z in p))


def unpack(raw):
    check(len(raw)==8,"probability shape")
    return [F(z,R) for z in TABLE.unpack(raw)]
