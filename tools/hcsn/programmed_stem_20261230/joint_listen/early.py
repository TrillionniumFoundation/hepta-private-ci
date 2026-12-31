"""Earlier FSDD-only exploratory passes. No fresh source subset."""
from pathlib import Path
import sys
old=Path(sys.argv[1])
import numpy as np, pilot as p,rhythm as r,corpus
w=corpus.fetch(old,'trial')+corpus.fetch(old,'held')
y=np.r_[corpus.labels('trial')[1],corpus.labels('held')[1]]
spec=[r.analyse(u)for u in w]
opts={'angular':dict(lifter=.25,g=1.1,norm=.45),'quasi':dict(lifter=.45,g=1,norm=.25,compress=.06),
 'low':dict(g=.1,lifter=.2,norm=.5),'robust':dict(lifter=.0,g=.8,norm=.8,f=.1),'mild':dict(n=10,g=1.,lifter=.15,norm=.6),'pitch':dict(n=8,g=.4,lifter=-.25,norm=.7)}
p.grids(spec,y,opts)

import quadric as q
import spin
import smallassign as ma
import json,time
w=corpus.fetch(old,'trial')+corpus.fetch(old,'held')
y=np.r_[corpus.labels('trial')[1],corpus.labels('held')[1]]
spec=[r.analyse(u)for u in w]
for kw in [dict(g=.1,lifter=.2,norm=.5),dict(g=.15,lifter=.35,norm=.8),dict(g=.3,compress=.07,norm=.7)]:
 seq=np.stack([r.drive(s,**kw)for s in spec])
 z=r.expose(seq)
 x=r.vectors(z,span=2)
 p=x[1800:]
 i,j=np.triu_indices(x.shape[1])
 M=np.column_stack((np.ones(len(p)),p,p[:,i]*p[:,j]))
 print('begin',kw,flush=True)
 for centered in [0.,.5,1.]:
    for shared in [0.,.1,.5]:
        out=[]
        for reg in [.0005,.001,.002,.005,.01,.025,.05,.1,.2]:
            w=q.surfaces(x[:1800],y[:1800],reg,centered,shared)
            s=M@w
            out.append([int((s.argmax(1)==y[1800:]).sum()),int(1e3*np.median(np.diff(np.sort(s)[:,-2:],axis=1)))])
        print(centered,shared,out,flush=True)
 for reg in [.15,2.,6.,12.,24.,48.,96.]:
    wt,b=ma.fit_linear(x[:1800],y[:1800],reg)
    print(reg,spin.evaluate(x[1800:]@wt+b,y[1800:],(.3,.12)),flush=True)
