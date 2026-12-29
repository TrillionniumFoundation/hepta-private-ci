"""Independent secondary audit. Use approximate multipliers, exact integer inequalities."""
import os
os.environ.update(OPENBLAS_NUM_THREADS='2', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1')
import argparse
from pathlib import Path
import json
import resource
from time import perf_counter
import numpy as np
from scipy.linalg import lstsq
from probes import (verify,verified_model,make,sha,digest,check,SIZES,HERE,ANCHORS,TOL)


def dyadic(h):
    check(h.dtype==np.float32 and np.isfinite(h).all(),'input precision')
    minimum=np.min(abs(h),where=h!=0,initial=np.float32(8))
    r=max(0,24-int(np.frexp(minimum)[1]))
    check(np.ldexp(float(abs(h).max()),r)<2**62,'fixed conversion')
    v=np.ldexp(h.astype('d'),r).astype(np.int64)
    check(np.array_equal(h,np.ldexp(v.astype('d'),-r)),'lossless dyadic')
    return v,r


def exact(h,y,z):
    # The low limbs are unsigned. Arithmetic right shift leaves a signed
    # final limb, so two's-complement negative values are reconstructed too.
    check(z.dtype==np.int64 and len(h)==len(z)<=4096 and int(abs(z).max())<=2**36,'multipliers')
    check(np.array_equal(y,(y*32).astype(np.int64)/32),'dyadic targets')
    v,r=dyadic(h)
    adj=np.zeros((h.shape[1],y.shape[1]),dtype=object)
    shift=0
    while abs(v).max()>=4096:
        # Every partial product is bounded by 2^12 * 2^12 * 2^36 = 2^60.
        adj+=((v&4095).T@z).astype(object)*(1<<shift)
        v>>=12
        shift+=12
    adj+=(v.T@z).astype(object)*(1<<shift)
    squared=sum(int(a)**2 for a in adj.flat)
    pairing32=sum(int(x)*int(a) for x,a in zip((32*y).flat,z.flat,strict=True))
    l1=sum(abs(int(a)) for a in z.flat)
    check(TOL==1/50000,'tolerance')
    margin=50000*pairing32-32*l1
    def separates(budget):
        return margin>0 and (margin<<r)**2>(budget*32*50000)**2*squared
    return dict(z=digest(z),binary_shift=r,adjoint_squared_integer=str(squared),
                pairing32=pairing32,l1=l1,excludes_1=separates(1),excludes_160=separates(160))


def witness(h,y,delta):
    # QR, not the primary SVD. The witness need not be optimal.
    if len(h)<=h.shape[1]:
        multipliers=lstsq(h.astype('d').T,delta.T,lapack_driver='gelsy')[0]
    else:
        approx=lstsq(h.astype('d'),y,lapack_driver='gelsy')[0]
        multipliers=y-h.astype('d')@approx
    return np.rint(multipliers/abs(multipliers).max()*2**36).astype(np.int64)


def inspect(size,keys,folder):
    f=folder/(size+'-capacity.json')
    r=json.loads(f.read_bytes())
    p=folder/(size+'-diagnostics.npz')
    check(sha(p)==r['diagnostics_sha256'],'head identity')
    w=verified_model(size).head[24:28]
    check(digest(w)==r['parent'],'parent')
    with np.load(keys/(size+'.npz'),allow_pickle=False) as inp:
        h=inp['h']
    check(digest(h)==json.loads((folder/(size+'-forward.json')).read_bytes())['keys'],'keys')
    _,y,_=make()
    start=perf_counter()
    rows=[]
    with np.load(p,allow_pickle=False) as candidates:
        for case in r['rows']:
            n=case['pair_constraints']
            stop=ANCHORS+n
            a=candidates['diagnostic_'+str(n)]
            z=witness(h[:stop],y[:stop],a.astype('d')-w)
            cert=exact(h[:stop],y[:stop],z)
            rows.append(dict(m=n,**cert))
            print(size,n,cert['excludes_1'],cert['excludes_160'],flush=True)
    return dict(size=size,primary_sha256=sha(f),elapsed_s=perf_counter()-start,rows=rows)


def run(keys,folder):
    verify()
    rec=dict(script=sha(__file__),models=[inspect(k,keys,folder) for k in SIZES])
    rec['peak_KiB']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    with (folder/'dual.json').open('x') as f:
        json.dump(rec,f,indent=2,allow_nan=False)
        f.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('keys',type=Path)
    p.add_argument('results',type=Path)
    args=p.parse_args()
    run(args.keys,args.results)
