"""Exact arithmetic for one profile, float conversion only at the training boundary."""
from contextlib import contextmanager
import ctypes as ct
from pathlib import Path
import subprocess
import tempfile

import numpy as np

from ..native_edit import engine
from ..amplitude.signals import check, Q

HERE=Path(__file__).parent
FIELDS=("inspected","full","triggers","changed","synchronized","dirty_end")
MODES=("full","patch","shortcut")


def link(path):
    dll=ct.CDLL(str(path))
    command=dll.replay
    def ary(dtype, writable=False):
        flags=("C_CONTIGUOUS","ALIGNED")+(("WRITEABLE",) if writable else ())
        return np.ctypeslib.ndpointer(dtype=dtype,flags=flags)
    byte, ro, rw, size=ary("uint8"),ary("int32"),ary("int32",True),ct.c_int
    command.argtypes=[byte,size,ro,size,ro,size,ro,size,rw,size,size,rw,size]
    command.restype=size
    return dll


@contextmanager
def backend():
    with tempfile.TemporaryDirectory(prefix="hepta-replay-") as tmp:
        path=Path(tmp)/"ticks.so"
        subprocess.run(["g++",*engine.FLAGS,str(HERE/"ticks.cpp"),"-o",str(path)],
                       check=True,stdin=subprocess.DEVNULL,timeout=120.)
        yield link(path)


def heat(dll,raw,lengths,edges,old=None,cache=None,mode="full"):
    n=len(raw)
    check(1<=n<=16384 and raw.shape==(n,64) and lengths.ndim==1 and 1<=len(lengths)<=n)
    if mode=="full":
        check(old is None and cache is None)
        cache=np.empty((n,4,64),dtype=np.int32)
        old=edges
    check(cache.shape==(n,4,64) and old.shape==edges.shape==(64,))
    stats=np.empty(len(FIELDS),dtype=np.int32)
    status=dll.replay(raw,raw.size,lengths,len(lengths),old,len(old),edges,len(edges),
                      cache,cache.size,MODES.index(mode),stats,len(stats))
    if status:
        raise ValueError("invalid replay input or certificate %d"%status)
    return cache,dict(zip(FIELDS,map(int,stats),strict=True))


def channels(raw,lengths,cache):
    x=np.empty((len(raw),4,64))
    x[:,0]=raw
    x[1:,1]=raw[:-1]
    x[np.cumsum(lengths)-lengths,1]=0
    np.divide(cache[:,:2],Q,out=x[:,2:])
    return x
