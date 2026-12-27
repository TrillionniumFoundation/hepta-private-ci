"""Freeze outer predictions without opening the exposed evaluation panel."""
from pathlib import Path
import json
import os
from time import perf_counter_ns
import numpy as np
from threadpoolctl import threadpool_info
from .events import identity
from .archive import need
from .fit import save
from .model import clock
from .lexical import layout
from .lexical_run import read
from .stack import history,cross,packets,readout,stamp
from .nested import PENALTY,source,given,threshold,roll


def run(root):
    need(all(x["num_threads"]==1 for x in threadpool_info()),"threads")
    labels = json.loads((root/"train"/"classes.local").read_bytes())
    lock = json.loads((root/"train"/"lock.json").read_bytes())
    a,t = read(root,"train",labels,lock["input"])
    k = len(labels)
    start = perf_counter_ns()
    z = layout(a,k,False)
    h = history(a["sizes"],z[2],k)
    (msg,sizes),ns = clock(packets,z,h,k,range(8))
    time = dict(load=t,packets=ns,layout_and_state=perf_counter_ns()-start-ns,outer={})
    same,time["shortcut"] = clock(cross,z,h,k,msg,"main")
    info = dict(train=lock["input"],first=sum(sizes),folds=[],controls={},primary=8)
    held = []
    for p in sorted(msg):
        keep = {j:v for j,v in msg.items() if j!=p}
        (eq,down,w),elapsed = clock(cross,z,h,k,keep,"main")
        need(set(eq)==set(keep) and p not in eq,"outer membership")
        tick = perf_counter_ns()
        panel = source(z,h,a,p,w)
        n = len(panel["sizes"])
        fits = {q:readout(list(eq.values()),q) for q in PENALTY}
        wrong = readout([e for j,e in same[0].items() if j!=p],8)
        need(len(keep)==7,"training")
        identities = {q:stamp(w,r) for q,r in fits.items()}
        if p==0:
            need(np.array_equal(sum(keep.values()),sum(msg.values())-msg[0]),"retained")
        # The held evaluator does not need the large lexical matrix after projection.
        thin = ((None,w[0][1],w[0][2],None),w[1])
        held.append((panel,thin,dict(fits,shortcut=wrong)))
        time["outer"][p] = [elapsed,perf_counter_ns()-tick]
        info["folds"].append(dict(held=p,sources=list(keep),episodes=n,rows=len(panel["y"]),
            first_down=sum(down),second_up=sum(r[2] for r in eq.values()),
            models=identities,shortcut_delta=float(abs(wrong-fits[8]).max())))
        print(p,n,identities[8][:10],flush=True)
    before = perf_counter_ns()
    y = np.concatenate([u["y"] for u,_,__ in held])
    sizes = np.concatenate([u["sizes"] for u,_,__ in held])
    need(len(sizes)==len(a["sizes"]) and len(y)==len(a["y"]),"partition")
    for key in (*PENALTY,"shortcut"):
        seq = [given(u,w,rs[key]) for u,w,rs in held]
        pred,gap = (np.concatenate(items) for items in zip(*seq,strict=True))
        limit,expected = threshold(y,pred,gap,sizes)
        at = 0
        cols = []
        for (u,w,rs),(c,g) in zip(held,seq,strict=True):
            a1 = roll(u,w,rs[key],limit)
            need(a1["evidence"]==identity(c,g),"paired")
            cols.append(dict(digest=a1["free"]["prediction"],**{
                j:a1["free"][j] for j in ("complete","hits","false_call","correct")}))
            at += a1["free"]["complete"]
        need(at==expected,"attained")
        info["controls"][str(key)] = dict(limit=limit.hex(),complete=at,per_source=cols,
                                          evidence=identity(pred,gap))
        print(key,limit,at,flush=True)
    time["selection"] = perf_counter_ns()-before
    save(root,"nested_lock.json",info)
    save(root,"nested_fit_ns.json",time)


if __name__=="__main__":
    run(Path(os.environ["ARUN"]))
