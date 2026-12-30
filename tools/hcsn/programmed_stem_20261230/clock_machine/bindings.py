"""Local checked HIA interface. C shares its operation pointer with ThetaMemory."""
import ctypes as c
import subprocess,sys,tempfile
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from hia_theta import ThetaMemory,Q

def guard(ok):
    if not ok:raise ValueError('invalid finite clock request')

P,Z=c.c_void_p,c.c_size_t
def ptr(a,typ):
    guard(a.dtype==np.dtype(typ) and a.flags.c_contiguous and a.flags.aligned)
    return P(a.ctypes.data)

class Kernel:
    def __init__(self):
        guard(sys.byteorder=='little')
        self.mem=ThetaMemory(backend='hia')
        self.op=c.cast(self.mem._fn,P)
        self.T=np.rint(-np.expm1(-.27*self.mem.rates)*Q).astype('<u4')
        self.W=self.mem.weights
        guard(len(self.T)==len(self.W)==27 and self.T.max()<=Q)
        self.t=ptr(self.T,'<u4')
        self.w=ptr(self.W,'<f8')
        with tempfile.TemporaryDirectory(dir=HERE) as root:
            dst=Path(root)/'kernels.so'
            flags=['cc','-std=c11','-shared','-fPIC','-O3','-fno-fast-math','-ffp-contract=off',
                   '-Wall','-Wextra','-Werror']
            subprocess.run(flags+[str(HERE/'kernels.c'),'-lm','-o',str(dst)],check=True)
            self.lib=c.CDLL(str(dst))
        self.lib.expand.argtypes=[P,P,P,Z,P,P,P]
        self.lib.expand.restype=c.c_uint64
        self.lib.packed.argtypes=[P,P,Z,Z,P,P,P]
        self.lib.split.argtypes=[P,P,Z,Z,P,P,P,P]
        self.lib.minimal.argtypes=[P,P,Z,Z,P,P,P,P]
        self.lib.original.argtypes=[P,P,Z,Z,P,P,P,P]
        for x in ['original','packed','minimal','split']:getattr(self.lib,x).restype=None

    def expand(self,layout):
        guard(layout.ndim==2 and layout.shape[1]==27 and layout.max()<=Q)
        n=len(layout)
        target=np.empty((n*3,27),dtype='<u4')
        y=np.empty(n*3,dtype='<u4')
        calls=self.lib.expand(ptr(layout,'<u4'),ptr(target,'<u4'),ptr(y,'<u4'),n,self.t,self.w,self.op)
        guard(calls==81*n and target.max()<=Q and y.max()<=65536)
        return target,y,calls
