from statistics import median
from itertools import product
from random import Random
from ..direct_poll_native.corpus import rational,describe
from ..direct_repeated.study import check
from .interface import stamp,elapsed,ct


ARMS = ("empty","c","fast_c","hia","fast_hia")
SEED = 20261225
REPEAT = 8


def artificial(dense,shuffle):
    if dense:
        active = tuple(bytes([c,s,p]) for c in range(1,4) for s in range(c+1) for p in range(1,5))
        rows = [b"".join(items) for items in product(active,repeat=3)]
    else:
        rows = [bytes(6)+bytes([c,s,p]) for c in range(69) for s in range(c+1) for p in range(69-c)]
    if shuffle:
        Random(SEED).shuffle(rows)
    return b"".join(rows),bytes(map(rational,rows))


def summary(x,y):
    return dict(**describe(x,y),fast=sum(x[j:j+6]==bytes(6) for j in range(0,len(x),9)))


def measure(ops,x,y,reverse):
    t = stamp()
    tx = ct.create_string_buffer(x,len(x))
    blank = bytes([255])*len(y)
    result = ct.create_string_buffer(blank,len(y))
    a,b = ct.addressof(tx),ct.addressof(result)
    output = {"setup":elapsed(t),"trials":{}}
    drive = ops["drive"]
    for k in ((4096,1) if reverse else (1,4096)):
        trials = {name:[] for name in ARMS}
        orders = []
        for j in range(7):
            shift = (j//2)%len(ARMS)
            order = ARMS[shift:]+ARMS[:shift]
            if (j+reverse)%2:
                order = order[::-1]
            orders.append(order)
            for name in order:
                fn = ops[name]
                result.raw = blank
                t = stamp()
                status = drive(fn,a,len(x),b,len(y),k,REPEAT)
                trials[name].append(elapsed(t))
                check(status==0 and tx.raw==x,"status or input")
                check(result.raw==(blank if name=="empty" else y),"all outputs")
        denominator = REPEAT*len(y)
        medians = {name:[median(v)/denominator for v in zip(*times,strict=True)]
                   for name,times in trials.items()}
        output["trials"][k] = dict(calls=REPEAT*((len(y)+k-1)//k),rows=denominator,
            ns=trials,median_per_row=medians,order=orders)
    return output
