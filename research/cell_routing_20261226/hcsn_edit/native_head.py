"""Fixed 33 by (33 + 256) HIA readout solve. Only for the declared training statistics."""
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

WIDTH = 33
LABELS = 256
SHAPE = (WIDTH,WIDTH+LABELS)
BYTES = 8*WIDTH*(WIDTH+LABELS)
PIN = "be913f8c4d44ce63c6f39445ed6647894f32736c490c4209ae7a5636bb83cc02"


def check(ok,label):
    if not ok:
        raise ValueError(label)


class Solver:
    def __init__(self,path):
        path = Path(path).resolve(strict=True)
        check(sys.byteorder=="little" and sha256(path.read_bytes()).hexdigest()==PIN,"native image")
        self.lib=ct.CDLL(str(path))
        self.run=self.lib.f0
        self.run.argtypes=[ct.c_void_p,ct.c_uint64]*3
        self.run.restype=ct.c_uint64

    def raw(self,payload,capacity=BYTES):
        check(len(payload)<=BYTES+8 and 0<=capacity<=BYTES+8,"frame")
        source=ct.create_string_buffer(payload+b"\x37"*32)
        out=ct.create_string_buffer(b"\x65"*(capacity+32))
        scratch=ct.create_string_buffer(b"\x4f"*32)
        code=int(self.run(source,len(payload),out,capacity,scratch,0))
        check(code in (0,1,2,3,4) and source.raw==payload+b"\x37"*32+b"\0" and
              out.raw[capacity:]==b"\x65"*32+b"\0" and scratch.raw==b"\x4f"*32+b"\0",
              "span or status")
        return code,None if code else out.raw[:capacity]

    def __call__(self,a,c):
        check(a.shape==(WIDTH,WIDTH) and c.shape==(WIDTH,LABELS) and
              a.dtype==c.dtype==np.dtype("<f8"),"inputs")
        w=np.concatenate((a,c),axis=1)
        check(np.isfinite(w).all() and np.max(np.abs(a))<=65536.,"statistics")
        tolerance=64*np.finfo(np.float64).eps*max(1.,float(np.max(np.abs(a))))
        check(float(np.max(np.abs(a.T-a)))<=tolerance,"asymmetry")
        # Validate only. Feed the original, unchanged augmented system to HIA.
        try:
            np.linalg.cholesky((a.T+a)*.5-.01*np.eye(WIDTH))
        except np.linalg.LinAlgError as err:
            raise ValueError("unqualified symmetric part") from err
        code,out=self.raw(w.tobytes(order="C"))
        check(code==0 and out is not None,"solve failed")
        full=np.frombuffer(out,dtype="<f8").reshape(SHAPE)
        check(np.isfinite(full).all() and np.max(np.abs(full[:,:WIDTH]-np.eye(WIDTH)))<1.e-9,"identity")
        return full[:,WIDTH:].copy()


def synthetic(op):
    a=np.eye(WIDTH)
    c=np.arange(WIDTH*LABELS,dtype=np.float64).reshape(WIDTH,LABELS)/1024
    check(np.array_equal(op(a,c),c),"identity")
    pivot=np.arange(1,WIDTH+1,dtype=np.float64)
    d=np.diag(pivot)
    check(np.array_equal(op(d,c),c/pivot[:,None]),"diagonal")
    raw=np.concatenate((a,c),axis=1)
    t=raw.tobytes()
    checks=[]
    for args in ((t[:-1],BYTES),(t+b"x",BYTES),(t,BYTES-1),(t,BYTES+1),(b"",0)):
        checks.append(op.raw(*args))
    for v in (np.nan,np.inf,-np.inf,-1.,0.,.0001,1e9):
        raw[0,0]=v
        checks.append(op.raw(raw.tobytes()))
    raw[0,0]=.02
    raw[0,-1]=np.finfo(np.float64).max
    checks.append(op.raw(raw.tobytes()))
    codes=[v for v,_ in checks]
    check(codes==[1]*5+[2]*3+[3]*4+[4] and all(x is None for _,x in checks),"invalid output")
    for invalid in (np.zeros_like(a), a+np.triu(a+.1,1), -a):
        try:
            op(invalid,c)
        except ValueError:
            continue
        raise ValueError("wrapper did not reject bad statistics")
    rng=np.random.default_rng(29333)
    error=[]
    for n in (1,17,33,128,1024):
        x=rng.normal(size=(n,WIDTH))
        a=.5*(x.T@x)/n+.02*np.eye(WIDTH)
        b=rng.normal(size=(WIDTH,LABELS))
        z=op(a,b)
        diff=float(np.max(np.abs(np.linalg.solve(a,b)-z)))
        res=float(np.max(np.abs(a@z-b)))
        check(max(res,diff)<1e-9,"accuracy")
        error.append([n,diff,res])
    return dict(image=PIN,known=2,failures=codes,random=error)


if __name__=="__main__":
    print(json.dumps(synthetic(Solver(sys.argv[1])),allow_nan=False,sort_keys=True,separators=(",",":")))
