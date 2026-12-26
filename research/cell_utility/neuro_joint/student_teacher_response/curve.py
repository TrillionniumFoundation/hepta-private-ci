"""Exact integer laws, floor-quantized opportunity curves, and compressed indexing."""
from contextlib import contextmanager
import ctypes
from fractions import Fraction as Q
from pathlib import Path
from shutil import which
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from ..student_teacher_stopping import evaluate as prev

p,x,check = prev.p,prev.x,prev.check
c,l,k = p.c,p.l,p.k
HERE = Path(__file__).parent
VALUES = 1<<23
COUNT = 96
DEN = 614400
MARGINS = tuple(2048-55*z for z in range(COUNT))
PRICE = DEN*VALUES*k.SCALE


@contextmanager
def library():
    compiler = Path(which("g++"))
    version = subprocess.check_output([compiler,"-dumpfullversion"]).decode().strip()
    source = HERE/"response.cc"
    flags = ["-std=c++17","-O3","-fPIC","-shared","-Wall","-Wextra","-Werror"]
    with TemporaryDirectory() as folder:
        path = Path(folder)/"opportunity.so"
        subprocess.run([compiler,*flags,source.name,"-o",path],check=True,cwd=HERE)
        fn = ctypes.CDLL(str(path)).response
        ip = np.ctypeslib.ndpointer(np.int32,flags="C_CONTIGUOUS")
        up = np.ctypeslib.ndpointer(np.uint32,flags="C_CONTIGUOUS")
        fn.argtypes = [ctypes.c_int]*3+[ip,ip,up,up]
        fn.restype = ctypes.c_int
        info = dict(version=version,compiler=x.digest(compiler.read_bytes()),flags=flags,
                    size=path.stat().st_size,library=x.digest(path.read_bytes()),source=x.digest(source.read_bytes()))
        yield fn,info


def frequencies():
    weights = np.zeros((COUNT,5),dtype=np.int64)
    for i in range(COUNT):
        for (blind,color),mult in zip(l.profiles(),l.MULTIPLICITY,strict=True):
            weights[i] += mult*((256-i)*np.asarray(blind)+i*np.asarray(color))
        check(prev.old.gain(i,1)==Q(MARGINS[i],DEN))
    check((weights.sum(axis=1)==l.MASS).all() and weights.min()>=0)
    check((np.diff(weights[:,:4],axis=0)<=0).all())
    for rate in x.RATES:
        check((weights[256-rate]==l.surrogate(rate)).all())
    return weights.astype(np.uint32)


def curves(fn,rate,line,law):
    steps = l.steps(rate)
    n = len(line)-1
    check(1<=n<=l.SHORT and line.shape==(n+1,))
    check(law.shape[1:]==(5,) and 1<=len(law)<=COUNT)
    width = l.UP+n*int(steps[0])+2
    result = np.zeros((len(law),width),dtype=np.uint32)
    check(fn(len(law),width,n,steps,line,law,result)==0)
    check(result.max()<=n*VALUES and (result[:,-1]==0).all())
    check((result[:,:-1]>=result[:,1:]).all())
    # For the ordered rows of the actual model, increasing z makes public scores smaller.
    if (law[:-1,:4]>=law[1:,:4]).all():
        check((result[:-1]>=result[1:]).all())
    return result


def remap(table,limits):
    indices = len(table)-np.searchsorted(table[::-1,1],limits,side="right")
    check(((indices>0)&(indices<len(table))).all())
    check((table[indices,1]<=limits).all() and (table[indices-1,1]>limits).all())
    distinct,inverse = np.unique(indices,return_inverse=True)
    check(len(distinct)<=65536)
    return indices.astype(np.int32),distinct.astype(np.int32),inverse.astype(np.uint16).reshape(-1)


def shrink(raw,distinct):
    # Appearing after a first prefix and near enough even to make a hit possible.
    trimmed = np.zeros((len(distinct),COUNT),dtype=np.uint32)
    reachable = distinct<raw.shape[1]
    trimmed[reachable] = raw[:,distinct[reachable]].T
    check(((~reachable).sum()==0) or raw[:,-1].max()==0)
    return trimmed
