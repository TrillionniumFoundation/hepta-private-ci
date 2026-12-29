"""Same paired experiment through a CPU AVX2/FMA reference instead of NumPy BLAS."""
import argparse
import json
from pathlib import Path
from unittest.mock import patch
import numpy as np
from mapped import check, Mapped, Device, SIZES
import evaluate


def compare(size,path,host,device):
    def select(model,weights,backend=None):
        return Mapped(model,weights,host if backend is None else backend)
    with patch.object(evaluate,'Mapped',select):
        result=evaluate.evaluate(size,path,device)
    result['cpu_calls']=host.calls
    result['cpu_backend']='host.cpp AVX2 FMA'
    check(host.calls==device.calls==(4*SIZES[size][0]+2)*3+1,'matrix coverage')
    return result


def test(lib):
    host=Device(lib)
    rng=np.random.default_rng(20261229)
    for n,d,c in [(4,32,16),(8,193,176),(1,1,1),(5,32,28),(16,1025,28),(64,128,256),(8,2560,32)]:
        a=rng.uniform(-1,1,(n,d)).astype('f')
        b=rng.uniform(-1,1,(c,d)).astype('f')
        ref=np.zeros((n,c),np.float32)
        for k in range(d):
            ref=(ref+a[:,k,None].astype('d')*b[None,:,k]).astype('f')
        check(np.array_equal(host(a,b),ref),'CPU FMA')
    return 7


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('size',choices=SIZES)
    p.add_argument('file',type=Path)
    p.add_argument('hostlib',type=Path)
    p.add_argument('gpulib',type=Path)
    p.add_argument('out',type=Path)
    a=p.parse_args()
    count=test(a.hostlib)
    res=compare(a.size,a.file,Device(a.hostlib),Device(a.gpulib))
    res['cpu_tests']=count
    with a.out.open('x') as f:
        json.dump(res,f,indent=2,allow_nan=False)
        f.write('\n')
    print(a.size,res['passed'],res['calls'],[r['scores']['max'] for r in res['results']])
