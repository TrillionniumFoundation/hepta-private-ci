"""Bounded native hitting oracle. A capped call certifies nothing."""
import ctypes as ct
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from ..student_teacher_headretain import dual as d

HERE=Path(__file__).parent
check=d.check
LIMIT=2_000_000


def build():
    flags=["-std=c++17","-O3","-fPIC","-shared","-Wall","-Wextra","-Werror"]
    with TemporaryDirectory() as folder:
        out=Path(folder)/"solve.so"
        subprocess.run(["g++",*flags,str(HERE/"signed.cc"),"-o",str(out)],check=True)
        lib=ct.CDLL(str(out))
    proc=lib.find_signed
    proc.restype=ct.c_int
    proc.argtypes=[ct.c_void_p,ct.c_int,ct.c_int,ct.c_uint64,ct.c_void_p]
    return proc


def choose(proc,groups,budget,cap=LIMIT):
    n=len(groups)
    check(n<10**6 and 0<=budget<=85 and cap>0)
    b=b"".join(int(item).to_bytes(24,"little") for item in groups)
    inputs=np.frombuffer(b,dtype="<u8").astype(np.uint64,copy=False)
    result=np.zeros(4,np.uint64)
    status=proc(inputs.ctypes.data,n,budget,cap,result.ctypes.data)
    check(status in (-1,0,1))
    answer=sum(int(x)<<(64*j) for j,x in enumerate(result[:3]))
    if status==1:
        check(answer.bit_count()<=budget and all(answer&mask for mask in groups))
        check(not (answer&(answer>>1)&int("01"*85,2)))
    return status,answer,int(result[3])


def fields(mask):
    return [(j>>1)+85*(j&1) for j in range(170) if mask&(1<<j)]
