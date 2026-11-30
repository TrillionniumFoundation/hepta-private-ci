import ctypes
import numpy as np
from backend import Native,ptr
class Reverse(Native):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        fp=ctypes.POINTER(ctypes.c_double)
        self.lib.hepta_vjp.argtypes=[ctypes.c_void_p,fp,ctypes.c_int,ctypes.c_int,fp,fp,fp,fp]
        self.lib.hepta_vjp.restype=ctypes.c_int
    def vjp(self,x,gain,v):
        x=np.ascontiguousarray(x,dtype=float);gain=np.ascontiguousarray(gain,dtype=float);v=np.ascontiguousarray(v,dtype=float)
        if x.ndim!=3 or x.shape[1]!=20 or v.shape!=(len(x),20*x.shape[2]) or gain.shape!=(6,):
            raise ValueError("expected x[samples,20,channels], v[samples,20*channels] and six independent gains")
        if not np.isfinite(x).all() or not np.isfinite(v).all() or not np.isfinite(gain).all():raise ValueError("nonfinite VJP input")
        dx=np.empty_like(x);dg=np.empty(6)
        with self.lock:
            if not self.handle:raise ValueError("closed native adjoint")
            err=self.lib.hepta_vjp(self.handle,ptr(x),len(x),x.shape[2],ptr(gain),ptr(v),ptr(dx),ptr(dg))
        if err:raise ArithmeticError("backward kernel failed")
        return dx,dg
