"""Reconstruct the aggregate using exactly one own category and the delivered 47-device rank."""
from contextlib import contextmanager
import ctypes
from pathlib import Path
from shutil import which
from tempfile import TemporaryDirectory
import subprocess
import zlib

from . import train as t

a,x,p,check,HERE=t.a,t.x,t.p,t.check,t.HERE
np=a.np


@contextmanager
def compiled():
    flags=["-std=c++17","-O3","-Wall","-Wextra","-Werror","-fPIC","-shared"]
    compiler=Path(which("g++"))
    with TemporaryDirectory() as folder:
        dest=Path(folder)/"gate.so"
        subprocess.run([compiler,*flags,"gate.cc","-o",dest],cwd=HERE,check=True)
        raw=dest.read_bytes()
        ptr=lambda v:np.ctypeslib.ndpointer(v,flags="C_CONTIGUOUS")
        word=ptr(np.uint16)
        byte=ptr(np.uint8)
        integer=ctypes.c_int
        kernel=ctypes.CDLL(str(dest)).choose
        kernel.argtypes=[word,byte,integer,byte,integer,word,byte]
        kernel.restype=integer
        receipt=dict(compiler=x.digest(compiler.read_bytes()),version=subprocess.check_output(
            [compiler,"-dumpfullversion"]).decode().strip(),flags=flags,binary=x.digest(raw),
            size=len(raw),zlib=len(zlib.compress(raw,9)))
        yield kernel,receipt


def apply(kernel,peers,own,data):
    check(peers.shape==own.shape and 1<=own.size<1<<31)
    bits=np.frombuffer(data,dtype=np.uint8)
    ids=np.empty_like(peers,order="C")
    use=np.empty_like(own,order="C")
    check(kernel(peers,own,own.size,bits,bits.size,ids,use)==0)
    return ids,use
