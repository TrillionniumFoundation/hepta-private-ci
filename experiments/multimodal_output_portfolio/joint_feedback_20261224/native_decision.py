"""Stable Q30 dispatch across every branch of the interruption experiment."""
from pathlib import Path
import ctypes
import hashlib
import itertools
import json
import sys

import numpy as np
from interruption import design, moments, decide, assess, solutions
from switch import table, require, gather
from decision import workload, assembly

HERE=Path(__file__).resolve().parent
ELF="9ba0d9e982b07a623c9a54f13fc8f0338e26a52d84fb407ea674f82267cee951"


def bind(path):
    r=json.loads((HERE/"decision-build.json").read_bytes())
    require(r['shared']==ELF and hashlib.sha256(path.read_bytes()).hexdigest()==ELF,'image binding')
    require(r['core_admitted'] and r['backend']=='hia-direct' and not (r['llvm'] or
            r['external_assembler'] or r['adopted']),"scope")
    require([(x['claim'],x['status']) for x in r['checks']]==[
              ('core_admission','proved'),('encoding_check','proved'),
              ('lowering_refinement','proved')],"refinement")
    require(hashlib.sha256(assembly().encode()).hexdigest()==r['source'] and
            (HERE/'decide.hia').read_text()==assembly(),"source")
    w=(json.dumps(workload(),separators=(',',':'))+'\n').encode()
    require(hashlib.sha256(w).hexdigest()==r['workload'],"workload")
    lib=ctypes.CDLL(str(path.resolve()))
    fn=lib.decide
    fn.argtypes=[ctypes.c_uint32]*5
    fn.restype=ctypes.c_uint32
    require(hashlib.sha256(path.read_bytes()).hexdigest()==ELF,'changed image')
    return fn


def quant(x):
    require(x.shape[-1]==5 and np.all(np.isfinite(x)) and np.min(x)>=0 and np.max(x)<3.9,
            "Q30 domain")
    return np.rint(x*(1<<30)).astype(np.uint32)


def act(fn,x,repair=False):
    q=quant(x)
    ans=np.fromiter((fn(*a) for a in q.reshape(-1,5).tolist()),np.int64).reshape(q.shape[:-1])
    require(np.array_equal(ans,q.argmin(-1)),"integer dispatch")
    loss=gather(x,ans)-x.min(-1)
    require(np.min(loss)>=0 and np.max(loss)<=2**-30+2e-15,"local error")
    changes=int((ans!=x.argmin(-1)).sum())
    ambiguous=(q==q.min(-1,keepdims=True)).sum(-1)>1
    if repair:
        ans[ambiguous]=x[ambiguous].argmin(-1)
        require(np.array_equal(ans,x.argmin(-1)),"stable repair")
    return ans,dict(calls=int(ans.size),quantization_changes=changes,
                    max_local_loss=float(loss.max()),ambiguous=int(ambiguous.sum()),
                    output_changes=int((ans!=x.argmin(-1)).sum()))


def suite(fn):
    w=workload()['cases']
    for t in w:
        require(fn(*t['arguments'])==t['expected']['values'][0],"manifest case")
    values=[0,1,2,2**31-1,2**31,2**32-2,2**32-1]
    for r in itertools.product(values,repeat=5):
        require(fn(*r)==r.index(min(r)),"boundary ordering")
    rng=np.random.default_rng(851992)
    rnd=rng.integers(2**32,size=(65536,5)).tolist()
    for r in rnd:
        require(fn(*r)==r.index(min(r)),"random")
    x=np.r_[np.full((1,1),.5),rng.random((4096,1))+.25]+rng.random((4097,5))*2**-30
    _,close=act(fn,x,repair=True)
    require(close['quantization_changes']>0,"near ties")
    _,q,p,_=design(6129,8192,False)
    tree=table(q)
    rows={}
    for h in (0.,.4,1.):
        for independent in (False,True):
            law=moments(p,independent)
            c,root=solutions(tree,law,h)
            j,t=act(fn,c)
            r=root(gather(c,j).sum(2))
            a,s=act(fn,r)
            opt=decide(tree,law,h)
            expected,first=assess(tree,law,h,opt)
            actual,next_row=assess(tree,law,h,(a,j))
            diff=actual-expected
            require(diff.min()>=-1e-14 and diff.max()<=3*2**-30+1e-14,"root error")
            jr,tr=act(fn,c,repair=True)
            ar,sr=act(fn,root(gather(c,jr).sum(2)),repair=True)
            require(np.array_equal(jr,opt[1]) and np.array_equal(ar,opt[0]),"full repair")
            rows[f"{h}_{'separate' if independent else 'joint'}"]=dict(
                root=s,children=t,repaired=[sr,tr],max_total_loss=float(diff.max()),
                ce_difference=float(first['ce']-next_row['ce']))
    return dict(elf=ELF,workload=len(w),edge=len(values)**5,random=len(rnd),close=close,
                fitted_probabilities_used=False,forward=rows)


if __name__=='__main__':
    print(json.dumps(suite(bind(Path(sys.argv[1]))),indent=2,sort_keys=True,allow_nan=False))
