"""Compute exact integer risk enclosures and compare all admissible prefix budgets."""
from bisect import bisect_left
from contextlib import contextmanager
import ctypes
from pathlib import Path
from shutil import which
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from ..student_teacher_stopping import evaluate as prev

p,x,check = prev.p,prev.x,prev.check
c,l = p.c,p.l
HERE = Path(__file__).parent
LOW,HIGH = 54,118


@contextmanager
def library():
    compiler = Path(which("g++"))
    version = subprocess.check_output([compiler,"-dumpfullversion"]).decode().strip()
    source = HERE/"max.cc"
    flags = ["-std=c++17","-O3","-fPIC","-shared","-Wall","-Wextra","-Werror"]
    with TemporaryDirectory() as folder:
        path = Path(folder)/"tight.so"
        subprocess.run([compiler,*flags,source.name,"-o",path],check=True,cwd=HERE)
        fn = ctypes.CDLL(str(path)).integrate
        ip = np.ctypeslib.ndpointer(np.int32,flags="C_CONTIGUOUS")
        up = np.ctypeslib.ndpointer(np.uint64,flags="C_CONTIGUOUS")
        fn.argtypes = [ctypes.c_int]*4+[ip,ip,up,up]
        fn.restype = ctypes.c_int
        info = dict(version=version,compiler=x.digest(compiler.read_bytes()),flags=flags,
                    size=path.stat().st_size,library=x.digest(path.read_bytes()),source=x.digest(source.read_bytes()))
        yield fn,info


def integrate(fn,bits,rate,line,split=l.SHORT):
    steps = l.steps(rate)
    n = len(line)-1
    check(1<=split<=n<=l.PERIODS and line.shape==(n+1,))
    width = l.UP+n*int(steps[0])+2
    short = np.zeros((width,2),dtype=np.uint64)
    full = np.zeros_like(short)
    check(fn(bits,n,split,width,steps,line,short,full)==0)
    return short,full


def unpack(arr,bits):
    # Use Python integers so the high half is never silently truncated.
    rows = [lo+(hi<<64) for lo,hi in arr.tolist()]
    check(rows[-1]==0 and rows[0]<=1<<bits and all(a>=b for a,b in zip(rows,rows[1:])))
    return rows


def expanded(items):
    A,B,C,D,E = items
    a,b,c,d = 94*A,95*B-E,96*C-2*E,98*D-4*E
    u = max(2*a,a+b,2*c)
    return 96*E+b+u+max(a+u,3*d)


def prices(rows,limits):
    # Entries in rows and limits are integer multiples of the same risk unit.
    neg = [-v for v in rows]
    indices = [bisect_left(neg,-v) for v in limits]
    check(all(0<j<len(rows) and rows[j]<=v<rows[j-1] for j,v in zip(indices,limits,strict=True)))
    return indices


def exact_limits():
    return [(c.bound(p.q.c.unpack(j.to_bytes(2,"little")))*(1<<HIGH))//1 for j in range(p.q.c.LIMIT)]


def compact(values):
    # Encode an entire price lookup table using the smallest fixed width after
    # subtracting a common minimum. Include a four-byte base and one-byte width.
    base = min(values)
    width = (max(values)-base).bit_length()
    check(0<=base<1<<32 and width<=32)
    buf = bytearray(base.to_bytes(4,"little")+bytes([width]))
    bits = carry = 0
    for v in values:
        carry |= (v-base)<<bits
        bits += width
        while bits>=8:
            buf.append(carry&255)
            carry >>= 8
            bits -= 8
    if bits:
        buf.append(carry)
    check(len(buf)==5+(width*len(values)+7)//8)
    return bytes(buf)


def restore(data,length):
    check(len(data)>=5 and length>=1)
    base,width = int.from_bytes(data[:4],"little"),data[4]
    check(width<=32 and len(data)==5+(length*width+7)//8)
    mask = (1<<width)-1
    if length*width%8:
        check(data[-1]>>(length*width%8)==0)
    result = []
    for j in range(length):
        byte,shift = divmod(j*width,8)
        word = data[5+byte:10+byte]
        result.append(base+((int.from_bytes(word,"little")>>shift)&mask))
    return result
