"""Save the independent semi-Markov control trained only on dev rows."""
import hashlib,io
import numpy as np
from six_duration import train
from six_devscore import save
def identify(w):
    if set(w)!=set("frame segment bias lengths silence gaps limits aligned".split()):raise ValueError("duration fields")
    if not all(x.dtype.str in ('<f8','<i4') and np.isfinite(x).all() for x in w.values()):raise ValueError('duration values')
    return {k:dict(shape=list(x.shape),dtype=x.dtype.str,sha256=hashlib.sha256(x.tobytes()).hexdigest())for k,x in w.items()}
def recover(p,rec):
    b=p.read_bytes()
    if len(b)!=rec['length'] or hashlib.sha256(b).hexdigest()!=rec['file']:raise ValueError("duration identity")
    with np.load(io.BytesIO(b),allow_pickle=False)as f:w=dict(f)
    if identify(w)!=rec['arrays']:raise ValueError("duration structure")
    return w
def build(z,d):
    assert len(z['meta'])==3300 and set(z['meta'][:,0]%5)=={2,3,4}
    w=train(z,np.ones(3300,bool));p=d/'duration.npz'
    with p.open('xb')as f:np.savez(f,**w)
    rec=dict(arrays=identify(w),length=p.stat().st_size,file=hashlib.sha256(p.read_bytes()).hexdigest())
    back=recover(p,rec)
    print('aligned,bytes,sha256',int(back['aligned']),rec['length'],rec['file'],flush=True)
    save(d,'control.json',rec)
