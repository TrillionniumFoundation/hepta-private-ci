"""Checked NumPy shapes for local, caller-owned arrays. Build in a private temporary directory."""
import ctypes
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from ..model import check,sigmoid
from ..reduction.tree import readout


HERE = Path(__file__).parent
FLAGS = ("-std=c11","-O3","-fPIC","-shared","-march=x86-64-v3","-ffp-contract=off",
         "-fno-fast-math","-Wall","-Wextra","-Werror")


def ptr(dtype):
    return np.ctypeslib.ndpointer(dtype=dtype,flags=("C_CONTIGUOUS","ALIGNED"))


class Native:
    def __init__(self):
        with TemporaryDirectory(prefix="relay_local_") as tmp:
            library = Path(tmp)/"local.so"
            subprocess.run(["gcc",*FLAGS,str(HERE/"kernels.c"),"-o",str(library),"-lm"],check=True)
            self.lib = ctypes.CDLL(str(library))
        f,d,b = ptr(np.float32),ptr(np.float64),ptr(np.int8)
        for k,types in (("emit",(f,d,d,d,b)),("expand",(d,b,d,f,d)),
                        ("project_bp",(f,f,f)),("gradient_bp",(f,f,f))):
            fun = getattr(self.lib,k)
            fun.argtypes = (ctypes.c_int,*types)
            fun.restype = ctypes.c_int

    @staticmethod
    def shape(x,w):
        n = len(x)
        check(0<n<=1_000_000 and x.shape==(n,320) and w.shape==(320,5),"projection")
        return n

    def emit(self,x,w,step):
        n = self.shape(x,w)
        check(step.shape==(7,5),"scales")
        root = np.empty((n,5))
        codes = np.empty((n,35),np.int8)
        check(self.lib.emit(n,x,w,step,root,codes)==0,"encode")
        return root,codes.tobytes()

    def expand(self,root,raw,step):
        n = len(root)
        check(0<n<=1_000_000 and root.shape==(n,5) and len(raw)==35*n and step.shape==(7,5),
              "decode shape")
        codes = np.frombuffer(raw,np.int8)
        z,total = np.empty((n,241),np.float32),np.empty((n,5))
        check(self.lib.expand(n,root,codes,step,z,total)==0,"decode")
        return z,total

    def features(self,x,p,hi):
        step = np.ascontiguousarray(hi/127.)
        local,raw = self.emit(x,p["w"],step)
        features,total = self.expand(local,raw,step)
        return features,sigmoid(readout(total,p)[0])

    def project_bp(self,x,w):
        n = self.shape(x,w)
        out = np.empty((8,n,5),np.float32)
        check(self.lib.project_bp(n,x,w,out)==0,"BP projection")
        return out

    def gradient_bp(self,x,delta):
        n = len(x)
        check(0<n<=1_000_000 and x.shape==(n,320) and delta.shape==(8,n,5),"gradient")
        out = np.empty((320,5),np.float32)
        check(self.lib.gradient_bp(n,x,delta,out)==0,"BP gradient")
        return out
