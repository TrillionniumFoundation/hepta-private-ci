"""Bounded native integer histogram. No NumPy or host projection tables required."""
import ctypes
from hashlib import sha256
from pathlib import Path
import sys


def check(ok):
    if not ok:
        raise ArithmeticError("fixed projection failed")


def library(path,expected):
    check(sha256(Path(path).read_bytes()).hexdigest()==expected and sys.byteorder=="little")
    kernel=ctypes.CDLL(str(path)).hist
    integer=ctypes.c_int
    kernel.argtypes=[ctypes.POINTER(ctypes.c_uint8),integer,integer,integer,
                     ctypes.POINTER(ctypes.c_uint64),integer]
    kernel.restype=integer
    return kernel


def histograms(kernel,states,start=0,count=96):
    check(len(states)==132 and all(len(a)==4 and min(a)>=0 and sum(a)==6 for a in states))
    check(1<=count<=96 and 0<=start<=96-count)
    data=(ctypes.c_uint8*528)(*(v for a in states for v in a))
    result=(ctypes.c_uint64*(33*8*count))()
    check(kernel(data,len(data),start,count,result,len(result))==0)
    flat=bytes(result)
    values=[int.from_bytes(flat[i:i+64],"little") for i in range(0,len(flat),64)]
    rows=[values[i:i+33] for i in range(0,len(values),33)]
    check(all(sum(items)==132*24576**32 for items in rows))
    return rows


def features(histograms,four):
    flags=[sum(row[6:]) for row in histograms]
    tails=[four(row) for row in histograms]
    return flags,tails
