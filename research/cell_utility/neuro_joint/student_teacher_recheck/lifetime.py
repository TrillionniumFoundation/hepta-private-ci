"""Worst duration from a reset, shorter timeouts for early admission, no test samples."""
from contextlib import contextmanager
import ctypes as ct
from fractions import Fraction as Q
from pathlib import Path
from shutil import which
import subprocess
from tempfile import TemporaryDirectory

from ..student_teacher_pollution import solve as s

k,t,f,D,check=s.k,s.t,s.f,s.D,s.check
S,N,M=k.S,k.N,k.M
HERE=Path(__file__).parent
DELTAS=(0,10**5,10**7,5*10**7,10**8,2*10**8,5*10**8)
MAIN=10**8
GOAL=8
LEVEL=Q(1,20)


@contextmanager
def compiled():
    flags=["-std=c++17","-O3","-fPIC","-shared","-Wall","-Wextra","-Werror"]
    links=["-lgmpxx","-lgmp"]
    compiler=Path(which("g++"))
    with TemporaryDirectory() as tmp:
        target=Path(tmp)/"life.so"
        subprocess.run([compiler,*flags,"lifetime.cc",*links,"-o",target],cwd=HERE,check=True)
        dll=ct.CDLL(str(target))
        data=ct.c_char_p
        num=ct.c_int
        fn=dll.lifetime
        fn.argtypes=[data,data,num,ct.c_uint64,num,num,ct.c_void_p]
        fn.restype=num
        yield fn,t.metadata(target.read_bytes())


def lifetime(fn,scenario,q,width,horizon):
    left,right=scenario["rows"]
    check(len(left)==len(right)==16*(4*k.K+1))
    check(0<=q<=D and 1<=width<=k.L and 1<=horizon<=N-1)
    value=ct.create_string_buffer(16)
    check(fn(left,right,len(left),q,width,horizon,value)==0)
    result=int.from_bytes(value.raw,"little")
    arithmetic=2*horizon+horizon*(horizon-1)//2*scenario["error"]
    dependency=horizon*horizon*f.EPS
    return max(Q(0),Q(result,S)-dependency),min(Q(horizon),Q(result+arithmetic,S)+dependency)


def choose(fn,scenario,q):
    cache={}
    def interval(width):
        if width not in cache:
            cache[width]=lifetime(fn,scenario,q,width,N-1)
        return cache[width]
    old=interval(k.L)
    if old[1]<=GOAL:
        return k.L,old,None
    lo,hi=0,k.L
    while hi-lo>1:
        mid=(lo+hi)//2
        if interval(mid)[1]<=GOAL:
            lo=mid
        else:
            hi=mid
    return lo,interval(lo) if lo else (Q(1),Q(1)),interval(hi)


def shorten(policy,timeout):
    check(1<=timeout<=M and len(policy)==(M+1)*k.WIDTH)
    updated=bytearray(policy)
    for j in range(timeout*k.WIDTH,(timeout+1)*k.WIDTH):
        if updated[j]==f.d.ASK:
            updated[j]=f.d.LOCAL
    return bytes(updated)


def risks(kernel,policy,scenario,q):
    values={}
    for timeout in range(1,M+1):
        data=shorten(policy,timeout)
        result,_=k.run(kernel,data,scenario["rows"],False,q)
        values[timeout]=s.interval(result,scenario["error"],False)
    check(all(values[h][0]<=values[h+1][0] for h in range(1,M)))
    return values
