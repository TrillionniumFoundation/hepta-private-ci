"""Try to reconstruct the missing Rust Q24 vectors. Always check both result hashes."""
import argparse
from ctypes import CDLL,c_int
from pathlib import Path
from time import perf_counter_ns
import json
import subprocess
import tempfile
from hashlib import sha256

import numpy as np
from stage import Q,B,D,L,HEADS,PARENT,require,digest,inputs,lane0,Local,quant,ORIGINALS


def compute(args):
    repo=args.repo
    panel,_=inputs(repo)
    pin=next(row for row in map(json.loads,(repo/'research/hcsn_internal_edit_20261228/build.jsonl')
                                 .read_text().splitlines()) if row['size']=='0.1B')
    src=Path(__file__).resolve().with_name('mirror.c')
    flags=['-std=c11','-O2','-ffp-contract=off','-fno-fast-math','-fPIC','-shared']
    if args.system:
        flags.append('-DSYSTEM_EXPM1')
    start=perf_counter_ns()
    with tempfile.TemporaryDirectory() as tmp, Local(
             args.models/'0.1B',args.installed/'0.1B',pin['manifest']) as model:
        so=Path(tmp)/'reference.so'
        subprocess.run(['cc',*flags,str(src),'-lm','-o',str(so)],check=True)
        code=CDLL(str(so))
        arr=np.ctypeslib.ndpointer(dtype='<f4',shape=(B,16,D),flags='C_CONTIGUOUS')
        mat=np.ctypeslib.ndpointer(dtype='<f4',flags='C_CONTIGUOUS')
        code.affine.argtypes=[c_int,mat,mat,mat,arr]
        code.rms.argtypes=code.update.argtypes=[arr]*2
        code.scan.argtypes=[arr]*4
        code.affine.restype=code.rms.restype=code.update.restype=None
        code.scan.restype=c_int
        def empty():
            return np.empty((B,16,D),dtype='<f4')
        q=np.array([np.vstack([lane0(t,k) for k in [4,8,12,16]]) for t in panel])
        acc=sha256()
        def read(name):
            w,b=model.pair(name)
            acc.update(w.data)
            acc.update(b.data)
            return w,b
        def linear(x,name):
            w,b=read(name)
            k=x.shape[-1]
            require(x.shape==(B,16,k) and w.shape==(D,k) and b.shape==(D,),'shapes')
            out=empty()
            code.affine(k,x,w,b,out)
            return out
        h=linear((q/Q).astype('<f4'),'input_projection')
        z=empty()
        mixed=empty()
        for layer in range(L):
            code.rms(h,z)
            key=f'blocks.{layer}.'
            feats=[linear(z,key+k) for k in ('drive','time','gate')]
            require(code.scan(*feats,mixed)==0,'reference scan range')
            code.update(h,linear(mixed,key+'out'))
        for name in HEADS:
            read('heads.'+name)
        require(acc.hexdigest()==PARENT and len(model.used)==208 and
                model.modified=={'blocks.0.drive.weight'},'mirror weights')
        res=quant(h)
        with args.output.open('x') as f:
            for task,row in zip(panel,res):
                print(json.dumps(dict(repo=task['repo'],h=row.tolist(),sha256=digest(row)),
                                 separators=(',',':')),file=f)
        print(json.dumps(dict(source=digest(src),flags=flags,compiler=subprocess.check_output(
            ['cc','--version'],text=True).splitlines()[0],binary=digest(so),
            model=acc.hexdigest(),rust=ORIGINALS['rust_consume_20261228/model.rs'],
            output=digest(args.output),elapsed_ns=perf_counter_ns()-start),indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for key in ('repo','models','installed','output'):
        p.add_argument(key,type=Path)
    p.add_argument('--system',action='store_true',help='use host expm1f instead of the reduced approximation')
    compute(p.parse_args())
