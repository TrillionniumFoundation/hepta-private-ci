"""Verify the 9x9 action on the complete interleaved-clock trial using integer enclosures."""
from audit import load,root,sha
from local import enclosure
from kernels import compile_c,vectorized
from fractions import Fraction as Q
from functools import lru_cache
from collections import Counter
import json,math,struct,tempfile
import numpy as np

@lru_cache(maxsize=None)
def truth(a,x):
    return enclosure(np.frombuffer(a,dtype='<f8').reshape(9,9),np.frombuffer(x,dtype='<f8').reshape(3,7))
@lru_cache(maxsize=None)
def interval(a,x,y):
    ref,tail=truth(a,x)
    approx=struct.unpack('<27d',y)
    err=max(abs(u-Q(v)) for u,v in zip(ref,approx,strict=True))
    return max(Q(0),err-tail),err+tail,tail
def up(x):return math.nextafter(float(x),math.inf)
def down(x):return max(0.,math.nextafter(float(x),-math.inf))
def main():
    receipt,meta,tracks,items,_=load()
    checks={}
    raw={}
    keys=('native','padded','split','poly')
    with tempfile.TemporaryDirectory() as tmp:
        C,compiler=compile_c(tmp)
        for name,v in items.items():
            n=len(v['features'])
            A=v['augmented'].reshape(n,9,9)
            X=v['written'].reshape(n,3,7)
            Y=np.concatenate((v['density'].reshape(n,3,7),v['increments'].reshape(n,3,2)),axis=2)
            errors=[interval(a.tobytes(),x.tobytes(),y.tobytes()) for a,x,y in zip(A,X,Y,strict=True)]
            mode=name.split('-')[0]
            raw.setdefault(mode,[]).extend(errors)
            checks[name]=dict(rows=n,lower=down(max(e[0] for e in errors)),upper=up(max(e[1] for e in errors)))
            if mode=='poly':
                direct=C(A,X)
                comp=[C(A,X,2),vectorized(A,X),Y]
                counts=[int(np.count_nonzero(u.view('<u8')!=direct.view('<u8'))) for u in comp]
                checks[name].update(local_dense_vs_direct=counts[0],local_numpy_vs_direct=counts[1],cloud_vs_local_C=counts[2],scalars=direct.size)
    maxima={k:dict(rows=len(raw[k]),lower=down(max(x[0] for x in raw[k])),upper=up(max(x[1] for x in raw[k])),
                tail=up(max(x[2] for x in raw[k]))) for k in keys}
    results=dict(trace_sha256=receipt['trace_sha256'],source=sha(__import__('pathlib').Path(__file__).read_bytes()),
            unique_inputs=truth.cache_info().currsize,distinct_triplets=interval.cache_info().currsize,
            per_track=checks,per_method=maxima)
    print(results['unique_inputs'],results['distinct_triplets'],maxima)
    print('poly all layout discrepancies',[(name,d['local_dense_vs_direct'],d['local_numpy_vs_direct'],d['cloud_vs_local_C']) for name,d in checks.items() if name.startswith('poly-')])
    dst=root/'ACTION_CHECK.json'
    if dst.exists():assert json.loads(dst.read_bytes())==results
    else:
        with dst.open('x') as f:json.dump(results,f,indent=2)
if __name__=='__main__':main()
