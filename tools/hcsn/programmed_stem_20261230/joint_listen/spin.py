"""Closed form pilot on previously inspected material. The 120 clips are never fit."""
import sys, json
from pathlib import Path
import numpy as np
import rhythm as r
from pilot import development,solve
import smallassign as ma
from micro import decode,decision

def evaluate(scores,y,gate=(.4,.18)):
    pred=scores.argmax(1)
    active=decision(scores,*gate,True)
    def summary(sub):
        ok=pred[sub]==y[sub]
        answer=active[sub]>=0
        return [int(a.sum())for a in (ok,ok&answer,~ok&answer)]
    return summary(slice(0,1000))+summary(slice(1000,None))


def spin(seq,y,dt,p,mix,span):
    state=r.expose(seq,dt=dt,strength=p)
    x=r.vectors(state,span,mix)
    summary={}
    for reg in [.15,2.,12.,48.,128.]:
        w,b=ma.fit_linear(x[:1800],y[:1800],reg)
        summary['lin'+str(reg)]=evaluate(x[1800:]@w+b,y[1800:],(.3,.12))
    for reg in [.15,1.,6.]:
        for width in [.1,1.]:
            q=solve(x,y,reg,width)
            summary[f'quad-{reg}-{width}']=evaluate(q,y[1800:])
    return summary


def shortlist(spec,y,program):
    for tag,kw in program.items():
        seq=np.stack([r.drive(s,**kw)for s in spec])
        for dt,p,mix,span in [(2.,.6,(1,0,.25),1),(2.,.6,(1,0,.25),2),
                (1.,.5,(1,.7,.5),2),(.5,.4,(1,.2,1),2),(3.,.35,(1,1,.25),2)]:
            s=spin(seq,y,dt,p,mix,span)
            print(json.dumps([tag,dt,p,mix,span,s],separators=(',',':')),flush=True)


if __name__=='__main__':
    w,y=development(Path(sys.argv[1]))
    spec=[r.analyse(u)for u in w]
    shortlist(spec,y,json.loads(sys.argv[2]))
