"""Read original SCAN assets without extracting archives or writing model files."""
from pathlib import Path
from hashlib import sha256
import sys, io, importlib.util, json, zipfile, os, time
import numpy as np
sys.dont_write_bytecode=True
DIR=Path(__file__).resolve().parent
ROOT=Path(os.environ.get('SCAN_ROOT',DIR.parents[1]/'work'))
BP=ROOT/'scan'
I=ROOT/'scaninput'
W=I/'downloads/hf/weights/instances/ncc5c260f'
V=I/'scan_grammar_bp_v2_evidence'
E=V/'experiment'
T=I/'scan_grammar_bp_v2_training_supplement'
PART=['new','old']
ARCH=BP/'archives'
def digest(p):return sha256(p.read_bytes()).hexdigest()
def require(ok,what):
    if not ok:raise ValueError(str(what))
def read(p):return json.loads(p.read_bytes())
def npz(p):
    with np.load(p,allow_pickle=False) as z:return {k:z[k] for k in z}
def canonical(m):
    d=sha256()
    for k in sorted(m):
        a=np.ascontiguousarray(m[k])
        for v in [k,a.dtype.str,','.join(map(str,a.shape))]:d.update(v.encode()+b'\0')
        d.update(a.tobytes())
    return d.hexdigest()
def reference():
    p=W/'forward.py'
    require(digest(p)=='ea46799a4674ee314adccd652eb8417604347d4ec8fd4f4ca55ba70113a897f0','forward')
    spec=importlib.util.spec_from_file_location('official_scan',p)
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.CHUNK=64
    return m
def models():
    require(digest(W/'model.npz')=='f19aa83484a31a61c13843ef736b9f2451a233e1ee6c53e7c7955d19099b25bf','model')
    base=npz(W/'model.npz')
    edit={k:v.copy() for k,v in base.items()}
    r=read(BP/'official_edit/ORIGINAL_257_NONZERO_DELTAS.json')['rows']
    for d in r:
        k=d['tensor']
        i=tuple(d['index'])
        v=float.fromhex(d['delta_float64_hex'])
        require(v==d['delta_float64'] and v!=0 and base[k][i]==edit[k][i],'delta')
        edit[k][i]=float(base[k][i])+v
    require(len(r)==sum(np.count_nonzero(base[k]!=edit[k]) for k in base)==257,'support')
    return base,edit
def restore(base,d):
    require(set(d)<=set(base),'delta keys')
    out=base.copy()
    for k,v in d.items():
        require(v.shape==base[k].shape and np.isfinite(v).all(),k)
        out[k]=(base[k].astype('f8')+v).astype(base[k].dtype)
    return out
def split():
    with zipfile.ZipFile(ARCH/'BP_SEALED_INPUT.zip') as z:
        a=npz(io.BytesIO(z.read('data/split_sealed.npz')))
    return {part:{k:v[a['part']==i] for k,v in a.items()} for i,part in enumerate(PART,1)},canonical(a)
def pred(ref,m,a):
    return {k:ref.forward(m,a[k]['x']).argmax(-1).astype('<i8') for k in PART}
def rows_ok(y,p):
    require(y.shape==p.shape and y.ndim==2 and ((y!=-1).sum(-1)==48).all(),'rows')
    return ((y==-1)|(p==y)).all(-1)
def scratch():
    p=DIR/'.scratch'
    p.mkdir(exist_ok=True)
    return p
def initial():
    a,h=split()
    ref=reference()
    print(h,[(k,len(a[k]['x']),(a[k]['y']!=-1).sum(-1).min()) for k in a],flush=True)
    for tag,m in zip(['parent','replay'],models()):
        t=time.perf_counter()
        print(tag,canonical(m),flush=True)
        p=pred(ref,m,a)
        np.savez(scratch()/(tag+'.npz'),**p)
        print(tag,time.perf_counter()-t,canonical(p),[int(rows_ok(a[k]['y'],p[k]).sum()) for k in PART],flush=True)
if __name__=='__main__':initial()
