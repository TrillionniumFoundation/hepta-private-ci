"""Recompute the finite January witness with HIA integer operators and direct grading."""
import json
import os
from pathlib import Path
import sys

import numpy as np

from hour_numeric import Kernel
from january_exact import prepare
from january_margin import SITES,one,PIN,features,grade,decision,OPTIONS,mapped,check,digest,wire
from january_envelope import CONTROLS,HERE

IDS = [75346,109006,116561]


def native(root,hour,lib,x):
    episodes = json.loads((HERE/"january_margin.json").read_bytes())["entries"]
    api = Kernel(hour)
    files,calls,days = [],[],0
    try:
        fn = mapped(lib,PIN,"margin",files)
        for key in sorted(SITES):
            if episodes[key]["days"]<10:
                continue
            _,(pin,rows) = one((root,key))
            check(pin==episodes[key]["raw"])
            mask,steps,_ = features([[t,h] for t,h,y in rows],api)
            days += len(steps)
            selected = [decision(fn,mask,steps,OPTIONS[i]) for i in IDS]
            truth = [abs(h-y) for _,h,y in rows]
            hits,loss,reads = grade(mask,truth)
            check([2*hits,2*loss,2*reads]==episodes[key]["scores"]["M8"])
            site = len(calls)
            for i,action in zip(IDS,selected,strict=True):
                a,b,k = grade(action,truth)
                check(k==reads and [loss-b,a-hits]==x[i,site].tolist())
            calls.append(digest(wire([sorted(act) for act in selected])))
    finally:
        api.close()
        while files:
            os.close(files.pop())
    check(len(calls)==13)
    return dict(stations=len(calls),boundaries=days,actions=digest(wire(calls)),native_calls=days*7*len(IDS))


def trial(x,c,v,q):
    d = np.tensordot(q,x[IDS],axes=1)[None]-sum(q)*c
    margins = d.sum(1)
    won = (d[:,:,0]>0).sum(1)
    old = np.asarray(q)@v[IDS,2:]
    check(all(w>=9 for w in won) and (margins[:,0]>0).all() and (margins[:,1]>=0).all())
    check((old[::2]<=0).any() or (old[1::2]<0).any())
    return dict(mass=q,unit=sum(q),site_wins=won.tolist(),aggregate=margins.tolist(),
                least_ninth=np.sort(d[:,:,0],axis=1)[:,-9].tolist(),history=old.reshape(-1,2).tolist())


if __name__=="__main__":
    root,hour,history,lib = map(Path,sys.argv[1:])
    x,c,v = prepare(root,hour,history)
    item = native(root,hour,lib,x)
    out = [trial(x,c,v,q) for q in ([1,2,2],[1,3,3])]
    print(json.dumps(dict(controls=CONTROLS,ids=IDS,weights=[OPTIONS[i] for i in IDS],
                          replay=item,witnesses=out,posthoc=True),sort_keys=True,indent=2))
