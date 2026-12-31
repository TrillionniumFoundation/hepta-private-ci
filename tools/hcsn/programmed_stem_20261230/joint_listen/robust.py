"""Combined known-source experiment. No fresh held recordings in this stage."""
from pathlib import Path
import numpy as np
import rhythm as r
import pilot,quadric as q
import spin,smallassign as ma
import json,sys
from micro import decode

PROGRAM={
    'low':dict(g=.1,lifter=.2,norm=.5),
    'slow':dict(g=.3,lifter=.3,norm=.6),
    'flat':dict(g=0.,lifter=.2,norm=.5),
    'anchor':dict(g=.1,lifter=.2,norm=.5,anchor=2.),
    'spec':dict(g=.1,lifter=.15,norm=.6,compress=-.04),
    'wide':dict(g=.1,lifter=.4,norm=.35,f=.5),
    'lowF':dict(g=.1,lifter=.2,norm=.5,f=.25),
    'pitch':dict(g=.3,lifter=-.25,norm=.5,f=.6),
}
MIX={'pair':(2.,.6,[1.,0.,.25]),'theta':(1.,.5,[1.,.7,.5]),
     'scale':(3.,.4,[1.,1.,.25]),'memory':(1.,.5,[1.,0.,1.])}

def options(code,tag,span):
    dt,p,mix=MIX[tag]
    return dict(spec=PROGRAM[code],dt=dt,power=p,mix=mix,span=span,cut=.3,gap=.12)


def paths(x,y):
    n=1800
    i,j=np.triu_indices(x.shape[1])
    p=x[n:]
    M=np.column_stack((np.ones(len(p)),p,p[:,i]*p[:,j]))
    rep={}
    for reg,center in [(.1,0.),(.01,0.),(.005,1.)]:
        w=q.surfaces(x[:n],y[:n],reg,center)
        rep['s'+str(reg)]=spin.evaluate(M@w,y[n:],(.15,.04))
    rep['k']=spin.evaluate(pilot.solve(x,y),y[n:])
    for reg in [12.,24.,48.]:
        wt,b=ma.fit_linear(x[:n],y[:n],reg)
        rep['lin'+str(reg)]=spin.evaluate(p@wt+b,y[n:],(.3,.12))
    return rep


def evaluate(spec,y,names):
    for tag in names:
        seq=np.stack([r.drive(s,**PROGRAM[tag])for s in spec])
        for state,(dt,power,mix) in MIX.items():
            if state!='pair' and tag not in ('low','slow','flat'):continue
            z=r.expose(seq,dt=dt,strength=power)
            for span in (1,2)if state=='pair'else(2,):
                x=r.vectors(z,span,mix)
                print(json.dumps([tag,state,span,paths(x,y)],separators=(',',':')),flush=True)


if __name__=='__main__':
    w,y=pilot.development(Path(sys.argv[1]))
    evaluate([r.analyse(u) for u in w],y,list(PROGRAM))
