"""Audit a frozen correction over the entire positive line, including ties."""
from collections import Counter
from fractions import Fraction as F
import sys
import numpy as np
from .mass_inputs import need,code,digest
from .mass_direct import best
from .mass_menu import inputs,services
from .mass_menu_score import predict,panels
from .mass_interval import region,contains,sweep


def collect(root):
    x,_,_,_,o,sets,_,_ = inputs(root)
    ix,lab = sets["any"]
    h = services(x[ix],lab,4)
    h -= h.mean(1,keepdims=True)
    weights,_,known,_ = predict(root)
    w = weights["shift"]
    records = {}
    for name,z,y,keep in panels(root):
        six = np.arange(len(y))%10>=4
        z,y = z[six],y[six]
        b = z@w-1.e-10*np.arange(60)
        d = (z@h)[:,o]
        original = b.argmax(1)
        updated = best(z@weights["any"])
        inside = np.where(o==o[y,None],b,-np.inf).argmax(1)==y
        regs = []
        for i,k in enumerate(y):
            r = region(list(map(F,b[i].tolist())),list(map(F,d[i].tolist())),int(k))
            need(contains(r,F(0))==(original[i]==k),"zero")
            need(contains(r,F(1,2))==(updated[i]==k),"half")
            need(inside[i] or r is None,"within menu obstruction")
            regs.append(r)
        def report(mask):
            cases = Counter()
            for i in np.where(mask)[0]:
                # Is the within-menu choice right? Is the original/updated domain right?
                key = "".join(str(int(t)) for t in
                              (inside[i],o[original[i]]==o[y[i]],o[updated[i]]==o[y[i]]))
                cases[key] += 1
            return dict(cases=dict(cases),reachable=sum(r is not None for r,m in zip(regs,mask) if m),
                        ceiling=int(inside[mask].sum()),size=int(mask.sum()))
        rows = {"all":report(np.ones(len(y),bool)),"missing":report(~np.isin(y,known)),
                "covered":report(np.isin(y,known)),
                "intervals":digest([str(r) for r in regs])}
        records[name] = (rows,regs)
    return records


def bounds(slices):
    regs = sum(slices,[])
    k = len(slices)
    groups = np.concatenate([np.arange(len(s))%6+6*j for j,s in enumerate(slices)])
    base = np.array([contains(r,F(0)) for r in regs])
    counts = np.bincount(groups[base],minlength=6*k)
    results = {"all":None,"nonnegative":None,"both_strict":None,"retain":None}
    visited = 0
    for t,point,hits in sweep(regs):
        visited+=1
        ids = np.fromiter(hits,dtype=np.int64)
        delta = np.bincount(groups[ids],minlength=6*k)-counts
        sub = delta.reshape(-1,6).sum(1)
        gain = int(sub.sum())
        lost = int(base.sum()-base[ids].sum())
        safe = bool(np.all(delta>=0))
        for key,ok in (("all",True),("nonnegative",safe),("both_strict",safe and np.all(sub>0)),
                       ("retain",not lost)):
            if ok and (results[key] is None or results[key]["net"]<gain):
                results[key] = dict(gamma=str(t),endpoint=point,net=gain,per_panel=sub.tolist(),
                                    languages=delta.tolist(),new=gain+lost,lost=lost)
    for r in results.values():
        if r:
            mask = np.array([contains(q,F(r["gamma"])) for q in regs])
            need((np.bincount(groups[mask],minlength=6*k)-counts).tolist()==r["languages"],"witness")
    return dict(visited=visited,old=counts.tolist(),best=results)


def run(root):
    source = collect(root)
    return {"panels":{k:dict(strata=v,curve=bounds([r])) for k,(v,r) in source.items()},
            "joint":bounds([r for v,r in source.values()])}


if __name__=="__main__":
    print(code(run(sys.argv[1])))
