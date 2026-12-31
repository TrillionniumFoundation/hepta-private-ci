"""Reconstruct the speech heads and all four edits on the development speakers."""
from pathlib import Path
import json,hashlib,io,time
import numpy as np
from six_align import marks,refit,relabel
from six_field import expand
from six_child import sha,read,write
from six_devscore import save
STEM='592f2fef8a840e2c2495f27b5afcfd4713e21a2a6b7a3373f6ef5f585d0c0087'
ARMS=('hdiff','ediff')
def load_child(p,path):
    b=Path(path).read_bytes()
    if sha(b)!=STEM or b!=write(p).encode():raise ValueError('child core')
    return read(p,b)
def inspect(w):
    dim=dict(emit=(459,187),center=(186,),project=(186,32),curve=(459,561),leave=(51,),gaps=(2,7))
    if set(w)!=set(dim):raise ValueError('names')
    ret={}
    for k,shape in dim.items():
        x=w[k]
        if x.shape!=shape or x.dtype.str!=('<f8'if k in ('leave','gaps')else'<f4') or not np.isfinite(x).all():
            raise ValueError('bad shape or type '+k)
        ret[k]=dict(dtype=x.dtype.str,shape=list(x.shape),sha256=sha(x.tobytes()))
    return ret
def reopen(path,receipt):
    raw=Path(path).read_bytes()
    if sha(raw)!=receipt['file']or len(raw)!=receipt['length']:raise ValueError('weight identity')
    with np.load(io.BytesIO(raw),allow_pickle=False)as a:w=dict(a)
    if inspect(w)!=receipt['arrays']:raise ValueError('arrays')
    return w
def run(z,p,core,d):
    t=time.monotonic()
    assert len(z['meta'])==3300 and set((z['meta'][:,0]%5).tolist())=={2,3,4}
    kid=load_child(p,core)
    frames=z['frames'];off=z['offset'];mask=np.ones(len(z['meta']),bool)
    reps=expand(kid,frames,off,ARMS)
    init,prior=marks(z,mask,9)
    out={}
    for name,x in reps.items():
        tags=init
        before=None
        for r in range(5):
            w=refit(x,tags,prior,9,.08,32,.1)
            key=name+str(r)
            path=d/(key+'.npz')
            with path.open('xb')as f:np.savez(f,**w)
            rec=dict(arrays=inspect(w),file=sha(path.read_bytes()),length=path.stat().st_size,
                states=sha(tags.astype('<i4').tobytes()),reassigned_from_initial=int((tags!=init).sum()),
                changed={k:int(np.sum(w[k]!=before[k]))for k in w}if before is not None else {})
            out[key]=rec
            before=reopen(path,rec)
            print(key,rec['length'],rec['file'],round(time.monotonic()-t,2),flush=True)
            if r<4:
                tags=relabel(before,x,z,mask,9,.35,.35)
                assert np.all((init<0)==(tags<0))
    save(d,'readouts.json',dict(stem=STEM,heads=out,training_rows=int(np.sum(z['alignment'][:,0,0]>=0)),
        development=len(mask),development_frames=len(tags),fitting_frames=int(np.sum(init>=0))))
