"""Gross measurements. Never subtract a null path to claim pure arithmetic."""
from statistics import median
from .interface import stamp,elapsed,ct
from ..direct_repeated.study import check


def measure(ops,x,y,reverse):
    t = stamp()
    tx = ct.create_string_buffer(x,len(x))
    blank = bytes([255])*len(y)
    result = ct.create_string_buffer(blank,len(y))
    a,b = ct.addressof(tx),ct.addressof(result)
    m = len(y)
    pointers = {}
    for k in (1,4096):
        pointers[k] = [(a+9*j,9*min(m-j,k),b+j,min(m-j,k)) for j in range(0,m,k)]
    output = {"setup":elapsed(t),"trials":{}}
    drive = ops["drive"]
    for mode in ("ffi","driver"):
        for k in (1,4096):
            args = pointers[k]
            repeats = 1 if mode=="ffi" and k==1 else 32
            trials = {name:[] for name in ("empty","c","hia")}
            orders = []
            for j in range(7):
                order = list(trials)
                if (j+reverse)%2:
                    order.reverse()
                orders.append(order)
                for name in order:
                    fn = ops[name]
                    result.raw = blank
                    t = stamp()
                    if mode=="ffi":
                        status = 0
                        for _ in range(repeats):
                            for row in args:
                                status |= fn(*row)
                    else:
                        status = drive(fn,a,len(x),b,m,k,repeats)
                    trials[name].append(elapsed(t))
                    check(status==0 and tx.raw==x,"status or input")
                    check(result.raw==(blank if name=="empty" else y),"every byte")
            denominator = repeats*m
            medians = {name:[median(v)/denominator for v in zip(*times,strict=True)]
                       for name,times in trials.items()}
            output["trials"][f"{mode}/{k}"] = dict(calls=len(args)*repeats,rows=denominator,
                ns=trials,median_per_row=medians,order=orders)
    return output
