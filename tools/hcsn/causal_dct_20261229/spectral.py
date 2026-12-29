"""Analytic DCT execution profile for the frozen causal stem.

Never interchangeable with FP32 dense checkpoints or the integer ABI.
"""
from pathlib import Path
import sys
import math
import numpy as np
import scipy.fft
ROOT=Path(__file__).resolve().parent
SEMANTIC=ROOT.parent/'causal_semantic_20261229'
BASE=ROOT.parent/'causal_stem_20261229'
sys.path[:0]=[str(SEMANTIC),str(BASE)]
from stem import Stem, F, SIZES, check, digest, codebook
from model import identities


class MatrixTranspose:
    __array_priority__=10001

    def __init__(self,m,layer,site):
        self.site=site
        s=4*layer+site+1
        self.r,self.c=17*s+1,31*s+3
        self.left=np.roll(m.phase,13*s)
        self.right=np.roll(m.phase,-7*s)
        self.scale=F((.25,.125,.25,1.)[site])
        self.double=m.double

    @property
    def T(self):
        # Adapter for Stem.run's exact expression v @ m.T.
        return self

    def __rmatmul__(self,rows):
        check(rows.ndim==2 and rows.shape[1]==len(self.left) and rows.dtype==F,'DCT input')
        v=np.roll(rows*self.right,-self.c,axis=-1)
        if self.double:
            v=v.astype('d')
        # C[j,k] = alpha(k)*cos(pi*(j+.5)*k/d); columns are DCT-II rows.
        out=scipy.fft.dct(v, type=2 if self.site==3 else 3, axis=-1,
                       norm='ortho',workers=1,overwrite_x=True)
        out=np.roll(out,self.r,axis=-1)*self.left*self.scale
        return out.astype(F,copy=False)


class Spectral(Stem):
    """Uses the same step and readout code. Only analytic affine operators change."""
    def __init__(self,size,double=True,variant='base'):
        ids=identities(size)
        check(variant in ('base','ci'),'variant')
        self.preset=size
        self.layers,d=SIZES[size]
        self.d=d
        self.double=double
        self.gain=F(.25)
        import json
        import hashlib
        base=BASE/'results'/size
        ledger=json.loads((base/'build.json').read_bytes())
        check(ledger['blob_sha256']==ids['base'],'base')
        with np.load(base/'weights.npz',allow_pickle=False) as w:
            check(str(w['preset'])==size and int(w['version'])==1 and w['gain']==self.gain,'identity')
            self.book=w['book']
            self.head=w['head']
        check(self.book.dtype==F and np.array_equal(self.book,codebook(d)),'noncanonical body')
        check(self.head.dtype==F and self.head.shape==(28,d+1) and np.isfinite(self.head).all(),'readout')
        if variant=='ci':
            self.head[8]*=F(.75)
            self.head[8,-1]+=F(.225)
            info=json.loads((base/'transfer.json').read_bytes())
            check(digest(self.head)==info['candidate'],'variant')
        rows=np.arange(d,dtype=np.int32)
        self.phase=np.where(((rows*73+rows**2*17)%199)<99,1,-1).astype(F)
        index=((2*rows[:,None]+1)*np.arange(32,dtype=np.int32))%(4*d)
        index[:,0]=4*d
        self.input=np.ascontiguousarray(self.book[index]*self.phase[:,None]*F(math.sqrt(d)/4))
        self.receipts=[]

    def matrix(self,layer,site):
        return MatrixTranspose(self,layer,site)

    def run(self,events,state=None,*,native=None,trace=None,reset_each=False):
        check(trace is None,'DCT has no dense tensor trace')
        return super().run(events,state=state,native=native,reset_each=reset_each)

    def tensors(self):
        raise ValueError("use the frozen dense model for FP32 hashes")

    def save(self,path):
        raise ValueError("analytic profile cannot overwrite the dense model")
