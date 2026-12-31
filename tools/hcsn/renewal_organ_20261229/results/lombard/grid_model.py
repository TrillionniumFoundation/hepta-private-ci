"""Direct visual readout replacement on a read-only HCSN time arm.
This file has separate interfaces for development and inference. Inference accepts numerical observations only.
"""
import hashlib,json
from pathlib import Path
import numpy as np
from grid_stem import calibration,IDENTITY
from grid_head import temporal,write_head,response
from grid_aperture import maps,compact
from grid_time import transform
from grid_pair_scan import volume

NAMES=('audio','vision','seed','edited','shuffled','ordinary','duration','plain_audio','hcsn_video','fixed_mix','zero_vision','restored')
VIDEO=('vision','seed','edited','shuffled','ordinary','hcsn_video','fixed_mix','zero_vision','restored')
def views(v):
    base=maps(v)
    early,_=volume(compact(*base,'symmetric'),'late')
    late,factor=volume(compact(*base,'spectral'),'all')
    return early,late,factor
def body(core,raw,T,norm):
    return (transform(core,raw,norm,T,'change'),transform(core,raw,norm,T,'ordinary'))
def audio_inputs(x):
    m=x['valid'][:,0]
    ok=x['valid'][:,1]
    if np.any(ok&~m):raise ValueError('bad masks')
    if not m.any()or not ok.any():raise ValueError('empty')
    raw=x['A'][m,:,:31]
    dt=x['T'][m]
    if not np.isfinite(dt).all()or not np.all(dt>0):raise ValueError('clock')
    d=np.log(dt)
    return m,ok,raw,dt,np.column_stack((d,d*d))
def fused(a,init,vision,alpha,beta):
    # Last three lanes are constant 1.0. Keep each existing F32 bias without rounding their sum.
    return np.column_stack((a[:,:-1],alpha*init[:,:-1],beta*vision[:,:-1],
                     a[:,-1],alpha*init[:,-1],beta*vision[:,-1])).astype('<f4')
def fit(core,x,metadata):
    if set((metadata[:,0]%5).tolist())!={2,3,4}or len(metadata)!=3300:raise ValueError('development only')
    m,j,A,T,D=audio_inputs(x)
    K=metadata[m,2];L=metadata[j,2]
    an=calibration(A)
    h,ordinary=body(core,A,T,an)
    v0,v,factor=views(x['V'][j])
    vn=calibration(v)
    t=x['T'][j]
    z0=temporal(v0.astype(float),t,'cos5')
    z=temporal(v.astype(float),t*factor,'cos5')
    zh=transform(core,v,vn,t*factor,'level','cos5')
    w=dict(audio_norm=an,video_norm=vn,audio=write_head(h,K,.025),plain=write_head(ordinary,K,.025),
           duration=write_head(D,K,.025),early=write_head(z0,L,.025),
           vision=write_head(z,L,.25),hcsn_video=write_head(zh,L,.25))
    w['seed']=fused(w['audio'],w['early'],w['vision'],.25,0.)
    w['edited']=fused(w['audio'],w['early'],w['vision'],0.,1.)
    audit(w)
    return w
def sha(raw):return hashlib.sha256(raw).hexdigest()
def audit(w):
    sizes=dict(audio_norm=(2,31),video_norm=(2,31),audio=(4,595),plain=(4,595),duration=(4,3),
        early=(4,156),vision=(4,156),hcsn_video=(4,496),seed=(4,907),edited=(4,907))
    if set(w)!=set(sizes):raise ValueError('weights')
    for name,a in w.items():
        if a.shape!=sizes[name]or a.dtype!=np.dtype('<f4')or not np.isfinite(a).all():raise ValueError('weight '+name)
    for n,k,l in [('seed',.25,0.),('edited',0.,1.)]:
        if w[n].tobytes()!=fused(w['audio'],w['early'],w['vision'],k,l).tobytes():raise ValueError('readout mismatch')
def dump(w):
    audit(w)
    mat={n:dict(shape=a.shape,f32=sha(a.tobytes()),values=a.tolist())for n,a in w.items()}
    return json.dumps(dict(stem=IDENTITY,weights=mat),sort_keys=True,separators=(',',':'),allow_nan=False)+'\n'
def read(data):
    d=json.loads(data)
    if d['stem']!=IDENTITY:raise ValueError('identity')
    w={}
    for n,k in d['weights'].items():
        a=np.array(k['values'],dtype='<f4')
        if sha(a.tobytes())!=k['f32']or list(a.shape)!=k['shape']:raise ValueError('data')
        a.flags.writeable=False;w[n]=a
    audit(w)
    return w
def act(s):
    if not np.isfinite(s).all():raise ValueError('score')
    return np.where((s==s.max(1,keepdims=True)).sum(1)==1,s.argmax(1),-1)
def predict(core,w,x):
    # No metadata, file names or labels. Positions only used to produce the broken-pair control.
    if set(x)!={'A','V','T','valid'}:raise ValueError('input boundary')
    audit(w)
    m,j,A,T,D=audio_inputs(x)
    out=np.full((len(m),len(NAMES)),-1,dtype=np.int8)
    def put(n,s):
        ix=j if n in VIDEO else m
        out[ix,NAMES.index(n)]=act(s)
    h,plain=body(core,A,T,w['audio_norm'])
    aa=response(w['audio'],h);p=response(w['plain'],plain)
    put('audio',aa);put('plain_audio',p);put('duration',response(w['duration'],D))
    v0,v,factor=views(x['V'][j])
    t=x['T'][j]
    z0=temporal(v0.astype(float),t,'cos5')
    z=temporal(v.astype(float),t*factor,'cos5')
    zh=transform(core,v,w['video_norm'],t*factor,'level','cos5')
    put('hcsn_video',response(w['hcsn_video'],zh))
    vscore=response(w['vision'],z)
    put('vision',vscore)
    hidx=j[m]
    put('ordinary',p[hidx]+vscore)
    put('fixed_mix',aa[hidx]+.25*vscore)
    def join(u):return np.column_stack((h[hidx],z0,u,np.ones((len(u),3))))
    def fused_score(name,u):return join(u)@w[name].astype(float).T
    old=fused_score('seed',z);new=fused_score('edited',z)
    put('seed',old);put('edited',new)
    put('zero_vision',fused_score('edited',np.zeros_like(z)))
    # Rollback re-evaluates the old F32 rows. It never subtracts an already rounded delta.
    restored=fused_score('seed',z)
    if not np.array_equal(restored,old):raise ValueError('rollback')
    put('restored',restored)
    if (not np.allclose(new,aa[hidx]+vscore,rtol=1.e-10,atol=1.e-9)
        or not np.array_equal(act(new),act(aa[hidx]+vscore))):raise ValueError('fusion arithmetic')
    idx=np.flatnonzero(j)
    if len(idx)<2:raise ValueError('cannot permute')
    perm=np.arange(len(m),dtype='<i8');perm[j]=np.roll(idx,len(idx)//2)
    put('shuffled',fused_score('edited',np.roll(z,len(idx)//2,axis=0)))
    return dict(names=np.array(NAMES),pred=out,valid=x['valid'],permutation=perm)
