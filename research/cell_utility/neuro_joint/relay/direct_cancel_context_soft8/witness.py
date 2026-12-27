"""A legal routed witness and an independent upper bound on every common table."""
from ..direct_repeated.study import check
from ..direct_cancel_pair_sum.schedule import JOINT
from ..direct_cancel_context8.ledger import FACTOR,UNIT,BYTE,PRICES,terms
from ..direct_cancel_wealth18.weights import Q


WEIGHT = (1<<24)-1
MASS = 10**12
DIGITS = 72
BILL = 7*DIGITS
MODES = ("sample","average")


def vector(v,z):
    check(len(v)>0 and all(type(x) is int and 0<=x<=z for x in v) and sum(v)==z,"mass")


def pack(weights):
    check(len(weights)==8,"slots")
    for row in weights:
        vector(row,WEIGHT)
        check(len(row)==4,"endpoints")
    raw = b"".join(v.to_bytes(3,"big") for row in weights for v in row[:3])
    check(len(raw)==DIGITS,"width")
    return raw


def unpack(raw):
    check(type(raw) is bytes and len(raw)==DIGITS,"width")
    rows = []
    for start in range(0,DIGITS,9):
        head = [int.from_bytes(raw[j:j+3],"big") for j in range(start,start+9,3)]
        v = head+[WEIGHT-sum(head)]
        vector(v,WEIGHT)
        rows.append(v)
    return rows


def distribute(weights):
    memory = {5:weights}
    spent = 0
    for level in JOINT:
        delayed = {}
        for action,i,j in level:
            if action=="all":
                check(i in memory and j not in memory and j not in delayed,"clock")
                message = pack(memory[i])
                delayed[j] = unpack(message)
                spent += len(message)
        memory.update(delayed)
    check(memory=={i:weights for i in range(8)} and spent==BILL,"delivery")
    return spent


def allowance(row,price):
    check(price in PRICES,"fee")
    value = terms(row,"installed" if price=="carry" else price)
    if price=="carry":
        value -= BYTE*BILL*row["panels"]
    paid = row["joint"]+(BILL*row["panels"] if price in ("carry","matched") else 0)
    rate = BYTE if price!="free" else 0
    check(value==min(FACTOR*v+rate*(0 if price=="matched" else cost-paid)
                       for v,cost in zip(row["points"],row["standalone"],strict=True)),"pure fee")
    return value


def dot(x,y):
    return sum(a*b for a,b in zip(x,y,strict=True))


def distance(g,i,j):
    return g[i][i]+g[j][j]-2*g[i][j]


def bound(frames,mode,weights,pressure):
    """Each frame is an allowance and eight exact residual Gram matrices."""
    check(mode in MODES,"mode")
    vector(pressure,MASS)
    sent = distribute(weights)
    w = WEIGHT
    vertex = [[0]*4 for _ in weights]
    offsets = 0
    margins = []
    dividends = []
    for (b,grams),alpha in zip(frames,pressure,strict=True):
        sample = mean = saving = 0
        for j,(g,row) in enumerate(zip(grams,weights,strict=True)):
            check(len(g)==4 and all(len(r)==4 for r in g),"shape")
            check(all(type(t) is int for r in g for t in r),"gram")
            check(g==[list(c) for c in zip(*g,strict=True)],"symmetry")
            check(all(distance(g,i,k)>=0 for i in range(4) for k in range(i)),"distance")
            m = [dot(r,row) for r in g]
            sample += w*sum(v*g[i][i] for i,v in enumerate(row))
            mean += dot(row,m)
            saving += sum(row[i]*row[k]*distance(g,i,k) for i in range(4) for k in range(i))
            for i in range(4):
                gradient = w*g[i][i] if mode=="sample" else 2*m[i]
                vertex[j][i] -= alpha*FACTOR*w*gradient
        check(0<=mean<=sample and sample-mean==saving,"variance")
        dividends.append(saving*FACTOR)
        choice = sample if mode=="sample" else mean
        margins.append(b*w*w-FACTOR*choice)
        offsets += alpha*(b*w*w+(0 if mode=="sample" else FACTOR*mean))
    lower = min(margins)
    upper = offsets+sum(max(row) for row in vertex)
    check(lower*MASS<=upper,"dual")
    return dict(lower=lower,upper=upper,margins=margins,dividends=dividends,
                booked=sent,weights=weights,pressure=pressure)
