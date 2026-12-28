"""End-to-end table creation. Batch the verified decision entry without changing its ABI."""
import ctypes as c
from itertools import permutations
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import zlib
import hashlib

import numpy as np

from native_window import HERE,bind,ELF,solve,compare,require,baselines,schedule


def wrap(lib,fn):
    lib.apply_batch.argtypes=[c.POINTER(c.c_double),c.c_size_t,c.c_void_p,c.POINTER(c.c_int64)]
    lib.apply_batch.restype=c.c_int
    ptr=c.cast(fn,c.c_void_p)
    def fast(a):
        data=np.ascontiguousarray(a,np.float64)
        require(data.shape[-1]==5,"five choices")
        out=np.empty(data.shape[:-1],dtype=np.int64)
        rc=lib.apply_batch(data.ctypes.data_as(c.POINTER(c.c_double)),out.size,ptr,
                           out.ctypes.data_as(c.POINTER(c.c_int64)))
        require(rc==0,"kernel")
        return out
    return fast


def verify(training,kernel,folder):
    code=HERE/'batch_window.c'
    binary=folder/'batch.so'
    flags=['-std=c11','-O3','-Wall','-Wextra','-Werror','-fPIC','-shared']
    subprocess.run(['gcc',*flags,str(code),'-lm','-o',str(binary)],check=True)
    hia=bind(kernel)
    lib=c.CDLL(str(binary))
    methods={'vectorized':None,'compiled':wrap(lib,lib.direct),'hia':wrap(lib,hia)}
    rng=np.random.default_rng(827)
    cases=np.r_[rng.random((65536,5))*3.89,
          rng.random((8192,1))+.25+rng.random((8192,5))*2**-30,
          np.zeros((32,5)),np.array([[1.5,2.5,3.5,.5,.5]])/2**30]
    for k in ('compiled','hia'):
        require((methods[k](cases)==cases.argmin(-1)).all(),"stress")
    raw=training.read_bytes()
    manifest=json.loads((HERE/'semantic-inputs.json').read_bytes())['groups']['train']
    require(hashlib.sha256(raw).hexdigest()==manifest['sha'],"inputs")
    hist=np.frombuffer(zlib.decompress(raw),dtype='<i4').reshape(15,256,16,16)
    bank=baselines(int(hist.sum()),(hist/hist.sum((1,2,3),keepdims=True)).mean(0))
    bank['sparse']=np.eye(256).reshape(256,16,16)
    for p in bank.values():
        baseline=schedule(p)
        for method in methods.values():
            out,_=solve(p,batch=method)
            require(not any(compare(out,baseline).values()),"decision")
    p=bank['hierarchy']
    ords=list(permutations(methods))
    times={k:[] for k in methods}
    for _ in range(5):
        for j in rng.permutation(len(ords)):
            for k in ords[j]:
                tic=time.perf_counter_ns()
                solve(p,batch=methods[k])
                times[k].append((time.perf_counter_ns()-tic)/1e6)
    a=np.array(times['hia'])
    return dict(elf=ELF,compiler=subprocess.check_output(['gcc','-dumpfullversion'],text=True).strip(),
         flags=flags,rows=len(cases),contexts=256*len(bank),all_policies_match=True,
         ms=times,medians={k:float(np.median(v)) for k,v in times.items()},
         ratio={k:np.quantile(a/np.array(v),[.25,.5,.75]).tolist() for k,v in times.items() if k!='hia'})


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as d:
        print(json.dumps(verify(Path(sys.argv[1]),Path(sys.argv[2]),Path(d)),allow_nan=False,
                         indent=2,sort_keys=True))
