"""Development-only late fusion. Missing front view always fails all video-assisted arms."""
import numpy as np
from grid_aperture import compact,maps
from grid_head import temporal,hit,write_head,response
from grid_time import transform
from grid_stem import calibration

def folds_audio(w,A,T,k,y,name):
    scores=np.zeros((len(k),4))
    for j in (2,3,4):
        tr=(k!=j)
        norm=calibration(A[tr])
        u=transform(w,A,norm,T,name)
        head=write_head(u[tr],y[tr],.025)
        scores[~tr]=response(head,u[~tr])
    return scores
def volume(z,shape):
    if shape=='late':return z[:,8:],1.
    if shape=='word':return z[:,4:16],1.
    if shape=='all':
        t=(np.arange(12)+.5)*20/12-.5
        a=t.astype(int)
        t=(t-a)[None,:,None]
        return (z[:,a]*(1-t)+z[:,a+1]*t).astype('<f4'),20/12
    raise ValueError('clock')
def visual_features(w,x,dt,variant,norm):
    if variant=='plain':return temporal(x.astype(float),dt,'cos5')
    return transform(w,x,norm,dt,variant,'cos5')
def pairs():
    for kind in ('symmetric','spectral','motion'):
        for shape in ('late','all'):
            for variant in ('plain','ordinary','change','level'):
                yield kind,shape,variant

def panel(w,z):
    valid=z['valid'];m=valid[:,0];use=valid[m,1]
    y=z['meta'][m,2];k=z['meta'][m,0]%5;T=z['T'][m];A=z['A'][m,:,:31]
    assert len(m)==3300 and set(k.tolist())=={2,3,4}and np.all(y>=0)
    audio=folds_audio(w,A,T,k,y,'change')
    arithmetic=folds_audio(w,A,T,k,y,'ordinary')
    h=hit(audio,y);old=hit(arithmetic,y);assert (h.sum(),old.sum())==(3001,2985)
    base=maps(z['V'][m][use])
    views={kind:compact(*base,kind)for kind in {q[0]for q in pairs()}}
    vmask=k[use];Vt=T[use];Vy=y[use]
    rows=[]
    for kind,shape,variant in pairs():
        x,fac=volume(views[kind],shape)
        res={r:np.zeros_like(audio)for r in (.025,.25)}
        for j in (2,3,4):
            tr=vmask!=j
            norm=calibration(x[tr])
            u=visual_features(w,x,Vt*fac,variant,norm)
            for reg,s in res.items():
                head=write_head(u[tr],Vy[tr],reg)
                s[use&(k==j)]=response(head,u[~tr])
        for reg,s in res.items():
            for scale in (.25,.5,1.,1.5,2.,3.,4.):
                joint=hit(audio+scale*s,y)&use
                other=hit(arithmetic+scale*s,y)&use
                rows.append(dict(kind=kind,shape=shape,variant=variant,reserve=reg,scale=scale,vision=int((hit(s,y)&use).sum()),
                      total=int(joint.sum()),folds=[int((joint&(k==j)).sum())for j in (2,3,4)],
                      saved=int((~h&joint).sum()),lost=int((h&~joint).sum()),
                      control_audio_same_video=int(other.sum())))
        print(kind,shape,variant,max(r['vision']for r in rows[-14:]),max(r['total']for r in rows[-14:]),flush=True)
    return dict(rows=len(m),paired=int(use.sum()),audio=int(h.sum()),ordinary=int(old.sum()),
            candidates=sorted(rows,key=lambda r:-r['total']))
if __name__=='__main__':
    from grid_stem import load_core
    from grid_audio_scan import save
    import sys
    with np.load(sys.argv[2],allow_pickle=False)as z:data=dict(z)
    save(sys.argv[3],panel(load_core(sys.argv[1]),data))
