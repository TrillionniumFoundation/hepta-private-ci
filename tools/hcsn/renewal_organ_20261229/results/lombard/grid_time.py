"""One follow-up after the 99-channel control won. Keep all outputs and the stronger control."""
import numpy as np
from grid_stem import front,calibration,ticks
from grid_head import hit,temporal,write_head,response,ranked

def packs(core,x,norm,dt,*,variants):
    x=x.astype(float)
    y=front(x,*norm)[:,:,1:]
    dx=np.diff(y,axis=1,prepend=y[:,:1])
    amp=np.stack((y.mean(2),np.mean(y*y,axis=2),np.mean(abs(dx),axis=2)),axis=2)
    clock=np.column_stack((dt,np.log(dt),np.log(dt)**2))
    times=np.broadcast_to(clock[:,None,:],(*x.shape[:2],3))
    def concat(*args):return np.concatenate(args,axis=-1)
    for name in ('ordinary','timeless'):
        if name in variants:
            yield name,concat(x,y,dx,amp,times if name=='ordinary'else times*0.)
    if set(variants)<=set(('ordinary','timeless')):return
    h=ticks(core,x,norm,dt)
    d=np.diff(h,axis=1,prepend=h[:,:1])
    if 'wide' in variants:yield 'wide',concat(x,y,dx,amp,times,h)
    if 'state' in variants:yield 'state',concat(x,h[:,:,:61],h[:,:,64:],times)
    if 'change' in variants:yield 'change',concat(x,y,d[:,:,:27],h[:,:,64:],amp,times)
    if 'level' in variants:yield 'level',concat(x,h[:,:,:27],h[:,:,64:],dx,amp,times)
    if 'delta' in variants:yield 'delta',concat(x,d[:,:,:27],h[:,:,64:],dx,amp,times)
    if 'memory' in variants:yield 'memory',concat(x,y,dx,h[:,:,64:67],times)
    if 'raw_time' in variants:yield 'raw_time',concat(x,y,dx,h[:,:,64:],times)
    if 'state_reset' in variants or 'wide_reset'in variants:
        z=ticks(core,x,norm,dt,clear=True)
        if 'state_reset'in variants:yield 'state_reset',concat(x,z[:,:,:61],z[:,:,64:],times)
        if 'wide_reset'in variants:yield 'wide_reset',concat(x,y,dx,amp,times,z)
def transform(core,x,norm,dt,name,bank='theta'):
    u,=packs(core,x,norm,dt,variants=(name,))
    assert u[0]==name
    return temporal(u[1],dt,bank,core['rates'])

OPTIONS=('ordinary','timeless','state','change','level','delta','memory','raw_time','wide','state_reset','wide_reset')
def screen(core,z):
    raw=z['A'][:,:,:31];dt=z['duration'];k=z['speaker']%5;y=z['y']
    assert set(k.tolist())=={2,3,4}
    scores={};widths={}
    for j in range(2,5):
        learn=k!=j;norm=calibration(raw[learn])
        for family,signal in packs(core,raw,norm,dt,variants=OPTIONS):
            widths[family]=signal.shape[2]
            u=temporal(signal,dt,'theta',core['rates'])
            for reg in (.005,.025,.15):
                head=write_head(u[learn],y[learn],reg)
                key=(family,'theta',reg)
                if key not in scores:scores[key]=np.zeros((len(k),4))
                scores[key][~learn]=response(head,u[~learn])
    rows=ranked(scores,y,k)
    assert set(widths)==set(OPTIONS)
    for r in rows:
        r['width']=widths[r['arm']]
        ref=hit(scores[('ordinary','theta',r['reserve'])],y)
        ok=hit(scores[(r['arm'],r['bank'],r['reserve'])],y)
        r.update(gains=int((~ref&ok).sum()),losses=int((ref&~ok).sum()))
    for arm in OPTIONS:
        r=next(r for r in rows if r['arm']==arm)
        print(arm,r['total'],r['reserve'],r['folds'],r['gains'],r['losses'],flush=True)
    return dict(n=len(y),candidates=rows)
if __name__=='__main__':
    from grid_stem import load_core
    from grid_audio_scan import save
    from grid_speech import sentence
    from pathlib import Path
    import sys
    save(sys.argv[3],screen(load_core(sys.argv[1]),sentence(Path(sys.argv[2]))))
