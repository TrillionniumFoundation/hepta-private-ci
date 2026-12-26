"""Compare explicit local writes against the trained continuous relaxation."""
from pathlib import Path
from time import process_time
import argparse
import numpy as np
from joint.frame import PREFIX,data
from joint.study import save
from joint.check import read
from sender.allocation import weights
from sender.compare import readout
from sparse.channel import settings,transmit
from sparse.packet import BUDGETS,D
from sparse.evaluate import save_results
from softgate.study import MODES,HERE as SOFT
from .write import fit,starting,capture

HERE=Path(__file__).resolve().parent
PAIRS=tuple((f'{size}/write/{mode}',f'{size}/{ref}')for size in (48,75)
            for mode,ref in [(m,'bp/'+m)for m in MODES]+
             [('hx','start/hx'),('hx','write/dpcm'),('hx','write/leak'),
              ('hx','write/poly'),('hx','write/no_risk'),('hx','write/no_call')])


def bp_parameters(table,mode,budget):
    selected=[r for r in table if r['mode']==mode and r['arm']=='full' and int(r['limit'])==budget[0]]
    assert len(selected)==2
    return np.mean([[[float(r[f'{name}{i:02}'])for i in range(D)]
                    for name in ('priority','width','scale')]for r in selected],axis=0)


def train(raw,y,who,out,bproot):
    k=.16/np.maximum(np.diff(raw,axis=1).std((0,1)),1.)
    omega=weights(raw,y,who)
    omega/=omega.mean()
    seeds=read(bproot/'lock.csv')
    trace=[];lock=[];designs=[]
    for b in BUDGETS:
        for m in MODES:
            w=settings(raw,m,b[1],k)
            start=process_time()
            p,rows=fit(raw,k,m,w,b,omega)
            secs=process_time()-start
            trace.extend([dict(mode=m,limit=b[0],**r)for r in rows])
            lock.append(dict(mode=m,limit=b[0],iterations=len(rows),calls=rows[-1]['encodes'],
                             cpu_seconds=secs,**{f'{label}{i:02}':v for label,t in
                                zip(('priority','width','scale'),p)for i,v in enumerate(t)}))
            for arm,par in [('start',starting(omega)),('write',p),('bp',bp_parameters(seeds,m,b))]:
                designs.append((m,b,w,arm,par))
            print(b[0],m,len(rows),round(secs,4),flush=True)
    save(out/'lock.csv',lock)
    save(out/'updates.csv',trace)
    return k,omega,designs


def run(root,out,release,bproot):
    x,y,who=data(root)
    n=PREFIX
    k,omega,designs=train(x[:n],y[:n],who[:n],out,bproot)
    if not release:
        return
    pred={};rows=[]
    for m,b,w,arm,par in designs:
        theta,t,q=par
        z,mask,size,err=transmit(x,m,k*np.exp(q),w*np.exp(t+q),b,np.exp(theta-2*q))
        name=f'{size}/{arm}/{m}'
        pred[name]=readout(z,y[:n])
        distortion=omega*((z[:,1:]-x[:,1:])*k)**2
        rows.append(dict(model=name,train=distortion[:n].mean(),test=distortion[n:].mean(),
                         correct=np.sum(pred[name].argmax(1)==y[n:].argmax(1)),packet_residual=err))
    save(out/'distortion.csv',rows)
    save_results(out,'',pred,y[n:],who[n:],PAIRS)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--release',action='store_true')
    p.add_argument('--output',type=Path,default=HERE)
    p.add_argument('--bp',type=Path,default=SOFT)
    args=p.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    run(args.root,args.output,args.release,args.bp)
