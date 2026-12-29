"""Closed-form byte readout. Keep the existing control model and HIA ABI sealed."""
import argparse
import json
import sys
import tempfile
import time
from pathlib import Path
import numpy as np
from english import Field

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'causal_dct_20261229'))
from spectral import Spectral, BASE
from stem import F, check, digest, basis
from infer import verified_model
from model import sha, save
from native import Native

SIZES=('0.1B','0.5B','1B')


class Port:
    __array_priority__=10001

    def __init__(self,m):
        c=basis(m.book,m.d)
        self.rows=np.ascontiguousarray((c*m.phase[:,None]*F(np.sqrt(m.d)/4)).T)
        check(np.array_equal(self.rows[:32],m.input.T),'control embedding compatibility')
        self.table=np.pad(self.rows,((1,0),(0,0)))

    @property
    def T(self):
        return self

    def __rmatmul__(self,x):
        check(x.dtype==F and x.ndim==2 and x.shape[1]==32 and
              np.all((x==0)|(x==1)) and not np.any(x[:,12:]),'port format')
        ids=x[:,:12].astype('i')@(1<<np.arange(12))
        check(ids.max()<len(self.table),'port index')
        return self.table[ids]


def events(ids):
    ids=np.asarray(ids)
    check(ids.ndim==2 and ids.dtype.kind in 'iu' and
          ids.min()>=-1 and ids.max()<4095,'lexical ids')
    return (((ids.astype('i')+1)[...,None]>>np.arange(32))&1).astype(F)


def init(size,dense=False):
    check(size in SIZES,'preset')
    m=verified_model(size) if dense else Spectral(size,double=True)
    m.input=Port(m)
    f=Field(m.d)
    return m,f


def identity(m,f):
    return dict(profile=m.preset,base=sha(BASE/'results'/m.preset/'weights.npz'),
                original_head=digest(m.head),source=sha(HERE/'english.py'),
                projection=digest(m.input.rows),logits=digest(f.y),bias=digest(f.bias))


def build(size,op,folder):
    start=time.monotonic()
    m,f=init(size)
    d=m.d
    # Empirical displacement from rest for every authored symbol. No book I/O.
    keys=[]
    for start_id in range(-1,d,128):
        probe=np.arange(start_id,min(d,start_id+128))[:,None]
        keys.append(m.run(events(probe),native=op)[0][:,0,:])
    h=np.concatenate(keys).astype('d')
    a=h[1:,:-1]-h[:1,:-1]
    y=f.y-f.bias
    w0=(16/d)*m.input.rows.astype('d').T@y
    delta=np.linalg.solve(a,y-a@w0)
    v=w0+delta
    b=f.bias-h[0,:-1]@v
    w=np.ascontiguousarray(np.vstack([v,b]).T,dtype='<f4')
    ideal=np.vstack([f.bias,f.y])
    err=np.abs(h@w.T-ideal).max()
    check(err<2e-5 and np.isfinite(w).all(),'editor residual')
    # Sufficient condition for invertibility via ||A-E||2 <= ||A-E||F.
    e=m.input.rows.astype('d')
    gram=np.linalg.norm((16/d)*e.T@e-np.eye(d))
    r=np.linalg.norm(a-e)*4/np.sqrt(d)
    floor=np.sqrt(1-gram)-r
    result=dict(identity=identity(m,f),words=f.vocab,
        prefix=sum(i[0]=='p' for i in f.index),suffix=sum(i[0]=='s' for i in f.index),
        state_count=d,rest_key=digest(h[0]),keys=digest(h),position_only_error=float(np.max(abs(a@w0-y))),
        max_abs_logit_error=float(err),gram_error_F=float(gram),body_perturbation_F_ratio=float(r),
        scaled_sigma_min_lower=float(floor),condition_bound=float((np.sqrt(1+gram)+r)/floor) if floor>0 else None,
        correction_F=float(np.linalg.norm(delta)),matrix=digest(w),matrix_count=w.size,
        retained_control_and_byte_coefficients=json.loads((BASE/'results'/size/'manifest.json').read_bytes())['weights']+w.size+d*d,
        hia=dict(op.report) if op else None,seconds=time.monotonic()-start)
    folder.mkdir(parents=True,exist_ok=True)
    for j in range(0,256,32):
        with (folder/f'rows{j:03}.npy').open('xb') as dst:
            np.save(dst,w[j:j+32],allow_pickle=False)
    save(folder/'build.json',result)
    check(np.array_equal(load(size,folder)[2],w),'reload')
    return result


def load(size,folder=None,dense=False):
    m,f=init(size,dense)
    folder=HERE/'results'/size if folder is None else Path(folder)
    receipt=json.loads((folder/'build.json').read_bytes())
    check(receipt['identity']==identity(m,f),'byte identity')
    rows=[np.load(folder/f'rows{j:03}.npy',allow_pickle=False) for j in range(0,256,32)]
    check(all(x.shape==(32,m.d+1) and x.dtype=='<f4' for x in rows),'readout shape')
    w=np.vstack(rows)
    check(digest(w)==receipt['matrix'] and np.isfinite(w).all(),'readout hash')
    return m,f,w


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('size',choices=SIZES)
    p.add_argument('--out',type=Path)
    args=p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        print(build(args.size,Native(tmp),args.out or HERE/'results'/args.size))
