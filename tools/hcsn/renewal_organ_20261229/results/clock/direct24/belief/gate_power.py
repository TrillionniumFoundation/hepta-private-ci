"""Rescale both competing likelihoods at every step. Recompute each gate independently."""
import gate_native as native
from gate_eval import SEED,N,CHUNK,draw,initial,trace,open_fields,m,families,save,sha,need,two,apply,choose,checked
import numpy as np,json,hashlib
REF='1ed0c88f4cca0c098470710c0682448b145a7f36691c74f9d7d0dcbd94a2374f'
def build(hepta,parent,path,d):
    original=native.mass
    def scaled(name,p,h,positive):
        body=original(name,p,h,positive)
        for j,v in enumerate((p,1-p)if positive else (1-p,1-(1-p)),7):
            line=lambda y:'v%d:u64 = const() {"value":%d}'%(j,native.bits(y))
            need(body.count(line(v))==1,'operand')
            body=body.replace(line(v),line(2*v))
        return body
    try:
        native.mass=scaled
        fn,r=native.build(hepta,parent,path,d)
    finally:native.mass=original
    (d/'gate.hepta').rename(d/'gate_power.hepta')
    return fn,r
def cast(f):
    r=f.astype('<f4')
    need(np.isfinite(r).all(),'F32 range')
    mag=abs(r)
    small=(mag>0)&(mag<np.finfo('f').tiny)
    empty=(r==0)&(f!=0)
    return np.r_[small.sum((0,1)),empty.sum((0,1)),
         ((r[:,:,1]>0)!=(f[:,:,1]>0)).sum(),((r[:,:,1]>=np.finfo('f').tiny)!=(f[:,:,1]>0)).sum()]
def run(d,hepta,parent,book,replay,count=N):
    b=replay.read_bytes()
    need(sha(b)==REF and 0<count<=N and count%CHUNK==0,'replay')
    ref=json.loads(b)
    fn,compiled=build(hepta,parent,book,d)
    print(compiled,flush=True)
    results={}
    rng=np.random.default_rng(SEED)
    state,decay=initial()
    root=open_fields(parent);q=checked(book)
    obs=hashlib.sha256()
    for law in families:
        raw=hashlib.sha256();scaled=hashlib.sha256();pred=hashlib.sha256()
        low=np.full(3,np.inf);high=np.zeros(3)
        casts=np.zeros((2,8),'i8');diff=np.zeros(3,'i8')
        for j in range(count//CHUNK):
            x,y=draw(rng,CHUNK,law)
            obs.update(x.tobytes());obs.update(y.tobytes())
            out,p=fn(x)
            scaled.update(out.tobytes());pred.update(p.tobytes())
            h,_=trace(x,state,decay)
            b=two(np.vstack([x,-x]))
            old,new=apply(root,q,'hcsn',m.features(np.vstack([h,-h])),b)
            score,gap=choose(b,old,new)
            for k,v in enumerate([old>0,score>0,gap>0]):
                diff[k]+=(p[:,:,k]!=v.reshape(2,-1).T).sum()
            f=out.view('<f8')
            u=f.copy()
            u[:,:,2]=np.ldexp(u[:,:,2],-x.shape[1])
            u[:,:,1]=np.where(p[:,:,2],np.ldexp(u[:,:,1],-x.shape[1]),u[:,:,1])
            raw.update(u.tobytes())
            low=np.minimum(low,abs(f).min(axis=(0,1)))
            high=np.maximum(high,abs(f).max(axis=(0,1)))
            casts[0]+=cast(u);casts[1]+=cast(f)
            if j%64==63:print(law.name,j+1,flush=True)
        z=ref['results'][law.name]
        results[law.name]=dict(differences=diff.tolist(),minimum=low.tolist(),maximum=high.tolist(),
          casts=casts.tolist(),inverse=raw.hexdigest(),scaled=scaled.hexdigest(),actions=pred.hexdigest(),
          same_raw=raw.hexdigest()==z['raw']if count==N else None,
          same_actions=pred.hexdigest()==z['actions']if count==N else None)
        print(law.name,diff.tolist(),casts.tolist(),results[law.name]['same_raw'],results[law.name]['same_actions'],flush=True)
    if count==N:need(obs.hexdigest()==ref['sample'],'pair stream')
    save(d,'gate_power.json',dict(reference=REF,sample=obs.hexdigest(),pairs=count,compiled=compiled,
         program=sha((d/'gate_power.hepta').read_bytes()),results=results))
