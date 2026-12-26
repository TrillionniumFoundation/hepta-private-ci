"""Compute a stopping shape and a separate worst-null crossing envelope."""
from bisect import bisect_left
from contextlib import contextmanager
import ctypes
from dataclasses import dataclass
from fractions import Fraction as Q
from pathlib import Path
from shutil import which
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from . import law as l

x,check,HERE = l.x,l.check,l.HERE
BUDGET = Q(1,x.a.BUDGET)


@contextmanager
def library():
    compiler = Path(which("g++"))
    version = subprocess.check_output([compiler,"-dumpfullversion"]).decode().strip()
    src = HERE/"bellman.cc"
    flags = ["-std=c++17","-O3","-fPIC","-shared","-Wall","-Wextra","-Werror"]
    with TemporaryDirectory() as folder:
        path = Path(folder)/"risk.so"
        subprocess.run([compiler,*flags,src.name,"-o",path],check=True,cwd=HERE)
        dll = ctypes.CDLL(str(path))
        i = ctypes.c_int
        ip = np.ctypeslib.ndpointer(np.int32,flags="C_CONTIGUOUS")
        up = np.ctypeslib.ndpointer(np.uint64,flags="C_CONTIGUOUS")
        dll.shape.argtypes = [i,ip,up,up,ip]
        dll.calibrate.argtypes = [i,i,ip,ip,up,up,up]
        dll.shape.restype = dll.calibrate.restype = i
        info = dict(version=version,compiler=x.digest(compiler.read_bytes()),flags=flags,
                    size=path.stat().st_size,library=x.digest(path.read_bytes()),source=x.digest(src.read_bytes()))
        yield dll,info


def shape(dll,rate,n=l.PERIODS):
    check(1<=n<=l.PERIODS)
    cutoff = np.zeros(n+1,dtype=np.int32)
    status = dll.shape(n,l.steps(rate),l.surrogate(rate),l.penalties(),cutoff)
    check(status==0 and cutoff.min()==0 and cutoff.max()<l.UP)
    return cutoff


def intervals(dll,rate,cutoff,split=l.SHORT):
    steps = l.steps(rate)
    n = len(cutoff)-1
    check(1<=split<=n<=l.PERIODS and cutoff.shape==(n+1,))
    width = l.UP+int(max(steps))*n+2
    left = np.zeros((width,2),dtype=np.uint64)
    right = np.zeros_like(left)
    status = dll.calibrate(n,split,steps,cutoff,l.boundary(),left,right)
    check(status==0)
    for length,row in ((split,left),(n,right)):
        check((row[:-1]>=row[1:]).all() and row[-1,1]==0)
        check((row[:,0]<=row[:,1]).all() and (row[:,1]-row[:,0]).max()<=length)
        check(row[0,1]<=l.RISK)
    return left,right


@dataclass(frozen=True)
class Choice:
    cost: Q
    price: int
    upper: int
    previous_lower: int
    previous_upper: int

    def record(self):
        return dict(cost=str(self.cost),price=self.price,risk_upper=self.upper,
                    previous_lower=self.previous_lower,previous_upper=self.previous_upper,
                    minimal=self.previous_lower>self.cost*l.RISK)


def choose(row,cost=BUDGET):
    check(0<cost<1 and row.shape[1]==2)
    limit = (l.RISK*cost)//1
    j = bisect_left(range(len(row)),-limit,key=lambda index:-int(row[index,1]))
    check(0<j<len(row) and int(row[j,1])<=limit<int(row[j-1,1]))
    return Choice(cost,j,int(row[j,1]),int(row[j-1,0]),int(row[j-1,1]))


def bound(h):
    check(len(h)==5 and all(type(v)==int and v>=0 for v in h) and sum(h)==l.m.B)
    value = BUDGET
    for count,code in zip(h,x.ALPHABET,strict=True):
        value *= x.multiplier(244,code)**count
    check(0<value<1)
    return value
