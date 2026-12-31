"""Match the 99 channel budget, separate time, reset and input effects."""
import numpy as np
from grid_stem import front,calibration,ticks
from grid_head import temporal,write_head,response,hit,ranked
def project(core,x,norm,dt,variant):
    n,t,p=x.shape
    if not (p==31 and t==12 and np.all(dt>0)):raise ValueError('task input')
    x=x.astype(float)
    if variant=='fixed':dt=np.full_like(dt,.25)
    if variant=='duration':
        d=np.log(dt)
        return np.column_stack((d,d*d))
    if variant=='ordinary':
        # Thirty-one raw, 31 bounded, 31 first differences, 3 local and 3 timing summaries.
        y=front(x,*norm)[:,:,1:]
        dx=np.diff(y,axis=1,prepend=y[:,:1])
        extra=np.stack((y.mean(2),np.mean(y*y,axis=2),np.mean(abs(dx),axis=2)),axis=-1)
        clock=np.column_stack((dt,np.log(dt),np.log(dt)**2))
        z=np.concatenate((x,y,dx,extra,np.broadcast_to(clock[:,None,:],(n,t,3))),axis=-1)
    elif variant in ('skip','reset','fixed','zero_mem','normal_clock'):
        inner=dt if variant!='normal_clock'else np.full_like(dt,.25)
        h=ticks(core,x,norm,inner,clear=(variant=='reset'))
        if variant=='zero_mem':h[:,:,64:]=0.
        z=np.concatenate((x,h),axis=-1)
    else:raise ValueError('version')
    if z.shape!=(n,12,99):raise ValueError('channel budget')
    return temporal(z,dt,'theta',core['rates'])
VERSIONS=('skip','duration','ordinary','reset','fixed','zero_mem','normal_clock')
def screen(core,z):
    raw=z['A'][:,:,:31];dt=z['duration'];k=z['speaker']%5;y=z['y']
    assert set(k.tolist())=={2,3,4}
    scores={};rows=[]
    for family in VERSIONS:
        for fold in range(2,5):
            learn=k!=fold
            norm=calibration(raw[learn])
            u=project(core,raw,norm,dt,family)
            for reg in (.025,.15,.5,2.):
                head=write_head(u[learn],y[learn],reg)
                key=(family,'theta'if family!='duration'else 'none',reg)
                if key not in scores:scores[key]=np.zeros((len(k),4))
                scores[key][~learn]=response(head,u[~learn])
    rows=ranked(scores,y,k)
    reference=hit(scores[('skip','theta',.025)],y)
    for r in rows:
        other=hit(scores[(r['arm'],r['bank'],r['reserve'])],y)
        r.update(skip_rescues=int((reference&~other).sum()),skip_loses=int((~reference&other).sum()))
    for arm in VERSIONS:print(next(r for r in rows if r['arm']==arm),flush=True)
    return dict(n=len(y),candidates=rows)
if __name__=='__main__':
    from grid_stem import load_core
    from grid_audio_scan import save
    from grid_speech import sentence
    from pathlib import Path
    import sys
    save(sys.argv[3],screen(load_core(sys.argv[1]),sentence(Path(sys.argv[2]))))
