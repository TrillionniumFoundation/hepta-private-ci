"""Cross-check all stopping-score CDFs, before adding the common uncertainty in the public law."""
import ctypes as ct
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from shutil import which
from tempfile import TemporaryDirectory
import json
import subprocess
import sys

from . import generate as g
from ..student_teacher_reserve import mass
import numpy as np

m,check,t,HERE,K=mass.m,mass.check,mass.t,g.HERE,mass.K
U=1<<63


@contextmanager
def compiled():
    compiler=Path(which("g++"))
    flags=["-std=c++17","-O3","-Wall","-Wextra","-Werror","-shared","-fPIC"]
    with TemporaryDirectory() as tmp:
        lib=Path(tmp)/"time.so"
        subprocess.run([compiler,*flags,"time.cc","-o",lib],cwd=HERE,check=True)
        meta=dict(image=sha256(lib.read_bytes()).hexdigest(),compiler=sha256(compiler.read_bytes()).hexdigest(),
                  version=subprocess.check_output([compiler,"-dumpfullversion"]).decode().strip(),flags=flags)
        dll=ct.CDLL(str(lib))
        fn=dll.direct
        data,vector,num=ct.c_char_p,ct.POINTER(ct.c_uint64),ct.c_int
        fn.argtypes=[data,num,vector,num,data,num,vector,num]
        fn.restype=num
        yield fn,meta


def tensors(totals):
    flat=[v*U//m.T for row in totals for v in row]
    check(len(flat)==4*mass.HISTORY)
    return (ct.c_uint64*len(flat))(*flat)


def read(fn,table,data,key):
    output=(ct.c_uint64*(g.N*g.A+1))()
    check(fn(table,len(table),data,len(data),bytes(key),len(key),output,len(output))==0)
    layers=np.ctypeslib.as_array(output)[:-1].reshape(g.N,g.A).copy()
    check((layers[:,0]==0).all() and (layers[:,1:]>=layers[:,:-1]).all())
    check(sum(map(int,layers[:,-1]))<=U)
    return layers,output[-1]


def indices():
    # All integer times and endpoints, independently decoding native little-endian words.
    words=np.arange(65536,dtype=np.uint16)
    allowed=words[(words%4096)<2141].astype(np.int32)
    clocks=(allowed>>12)-16*(allowed>=32768)
    rank=np.where(clocks==0,0,np.where(clocks<0,clocks+9,clocks+8))
    anchors=allowed%4096
    idx=np.argsort(rank*2141+anchors)
    check(len(idx)==34256)
    mark=anchors[:,None]+clocks[:,None]*(np.arange(7)-3)
    return np.clip(mark[idx],0,2140).T


def run(data,raw,packet):
    start=t.start()
    base=(HERE/"mass.json").read_bytes()
    published=json.loads(base)
    g.validate(data,published)
    block=np.frombuffer(data,dtype="<u8").reshape(52,34256,2)
    policy,totals,_,_=m.audit.read(raw,packet)
    original=tensors(totals)
    ranges=indices()
    flat=~ranges.any(axis=0)
    check(np.flatnonzero(flat).tolist()==[0])
    delta=m.E*7*U
    check(delta.denominator==1)
    pad=int(delta)
    maximum=overhead=0
    binary=sha256()
    with compiled() as (fn,meta):
        now=t.start()
        for key,primal in zip(published["streams"],block,strict=True):
            layers,loss=read(fn,policy,original,tuple(key))
            curve=np.take_along_axis(layers,ranges,axis=1)
            amounts=curve.sum(axis=0,dtype=np.uint64)
            check(amounts[0]==0 and int(amounts.max())<=U-loss)
            binary.update(amounts.astype("<u8").tobytes())
            overhead=max(overhead,loss)
            check(primal[0].tolist()==[0,0])
            for amount,(x,y) in zip(amounts[1:].tolist(),primal[1:].tolist(),strict=True):
                lo=max(0,((amount-pad)*g.G)//U)
                hi=min(g.G,-((-(amount+pad+loss)*g.G)//U))
                check(lo<=x<=y<=hi)
                maximum=max(maximum,x-lo,hi-y)
    check(maximum<=1)
    return dict(source=sha256(base).hexdigest(),direct=binary.hexdigest(),compiler=meta,
                entries=52*34256,rounding=overhead,slack=maximum),dict(direct=t.elapsed(now),total=t.elapsed(start))


if __name__=="__main__":
    result,clock=run(*(Path(q).read_bytes() for q in sys.argv[2:5]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,indent=2,sort_keys=True))
