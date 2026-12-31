"""Secondary bounded-integer acoustic guard. The base scores are still float64."""
import json,sys
from pathlib import Path
import numpy as np
import repair as R
from package_head import receiver
from waveform import need,pin

basis=np.exp(-2j*np.pi*np.outer(np.arange(200),np.arange(4,129))/256)*np.hanning(200)[:,None]
trig=np.rint((1<<15)*np.column_stack([basis.real,basis.imag])).astype(np.int64)
need(np.abs(trig).max()<=32768)
MAXCOEF=1638400
MAXPOWER=250*MAXCOEF**2
need(5000*MAXPOWER<2**63)


def integer(w,automatic=False):
    n=len(w)
    need(200<=n<=32000 and w.dtype==np.dtype('<i2')and w.ndim==1)
    x=w.astype(np.int64)
    diff=n*x-x.sum()
    if automatic:
        denom=max(1,int(np.abs(diff).max()))
        center=(16*65535*diff+denom//2)//denom
    else:
        center=(16*diff+n//2)//n
    need(abs(center).max()<=16*65535)
    frames=np.lib.stride_tricks.sliding_window_view(
        np.pad(center,(0,(-(n-200))%80)),200)[::80]
    need(len(frames)<=399)
    y=(frames@trig+(1<<21))//(1<<22)
    need(abs(y).max()<=MAXCOEF)
    p=y[:,:125]**2+y[:,125:]**2
    total=p.sum(1)
    need(total.max()<=MAXPOWER)
    hi=p[:,80:].sum(1)
    core=p[:,3:41].sum(1)
    peak=core.max()
    if peak==0:return (False,False,False)
    pos=np.flatnonzero(100*core>=8*peak)
    v=core[pos[0]:pos[-1]+1]
    start=pos[0]
    sl=slice(max(0,start-20),start)
    hiss=(5000*hi[sl]>total.max())&(100*hi[sl]>45*total[sl])
    return (np.minimum(10*v,peak).sum()>=12*peak,R.longest(hiss)<3,2*v.sum()>=17*peak)


def compare(waves,models,keys,automatic=False):
    cfg=models['native'].fields
    e=np.stack([R.observe(w,cfg)for w in waves])
    direct=np.column_stack((e[:,0]>=12,e[:,1]<3,e[:,5]>=8.5))
    z=np.array([integer(w,automatic)for w in waves])
    pseudo=np.zeros_like(e)
    pseudo[:,0]=z[:,0]*12
    pseudo[:,1]=(~z[:,1])*3
    pseudo[:,5]=z[:,2]*8.5
    report=dict(tests=(z!=direct).sum(0).tolist(),
                changed_conjunction=int(np.sum(z.all(1)!=direct.all(1))))
    for k,model in models.items():
        s,d,_=model.reader.score(waves)
        a,b,m=R.edit(s,d,e,cfg)
        q,r,t=R.edit(s,d,pseudo,cfg)
        def stamp(x,y,v):return pin(np.column_stack([x.argmax(1),y,v]).astype('i1').tobytes())
        need(stamp(a,b,m)==keys[k])
        report[k]=dict(changed_trigger=int((m!=t).sum()),
                       changed_candidate=int((b!=r).sum()),digest=stamp(q,r,t))
    return report


def run(folder,pred):
    import new_material,offer_ready as offer
    new_material.verify()
    waves,_,origin=offer.collect(folder)
    locked=json.loads((pred/'PREDICT.json').read_bytes())
    need(all(locked[k]==v for k,v in origin.items()))
    readers={k:receiver(k)for k in ('native','small')}
    report=dict(max_coef=MAXCOEF,max_power=MAXPOWER,
                basis_i32=pin(trig.astype('<i4').tobytes()),basis_i32_bytes=trig.size*4)
    for task in ('clean','noise','padding','faster','slower'):
        pins={k:locked['predictions'][task+'_'+k+'_main']for k in readers}
        x=offer.altered(waves,task)
        report[task]={'fixed':compare(x,readers,pins),'normalized':compare(x,readers,pins,True)}
    return report


if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
