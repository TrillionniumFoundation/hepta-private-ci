"""Alternate updating a fixed ridge head and rebuilding it on the same receipts."""
import sys
import numpy as np
from .mass_inputs import data,code,need,digest
from .mass_clock import solve,timed
from .mass_stream import orderings
from .mass_bank import Bank


def play(events,x,y,method):
    bank = Bank() if method=="edit" else None
    supports = {}
    out = []
    for add,k,s in events:
        if method=="batch":
            bits = supports.get(k,0)
            new = (bits|s) if add else (bits&~s)
            if new:
                supports[k] = new
            else:
                supports.pop(k,None)
            # No refit for receipts that do not change membership.
            if bool(bits)!=bool(new):
                ix = list(supports)
                w = solve(x[ix],y[ix]) if ix else np.zeros((64,60))
        else:
            if add:
                changed = bank.receive(k,x[k],int(y[k]),s)
            else:
                changed = bank.remove(k,s)
            if changed:
                w = bank.weights()
        out.append(w)
    return out


def run(root):
    x,y,lang,_,f,_ = data(root)
    results = {}
    for name,rows in orderings(y,lang,f):
        ops = [(True,k,s) for k,s in rows]
        ops += [(False,k,s) for t in (1,2,4) for k,s in rows if s==t]
        ref = np.array(play(ops,x,y,"batch"))
        ms = []
        err = 0.
        for rep in range(20):
            for m in (("edit","batch") if rep%2==0 else ("batch","edit")):
                w,t = timed(lambda:play(ops,x,y,m))
                err = max(err,float(np.max(np.abs(ref-np.asarray(w)))))
                need(err<1.e-10,"matrix")
                ms.append([m,*t])
                del w
        results[name] = dict(events=len(ops),order=digest(ops),max_abs=err,runs=ms)
    return results


if __name__=="__main__":
    print(code(run(sys.argv[1])))
