"""Reproduce the float32 expit code path with the current Python runtime's C expf."""
import ctypes
from clock_core import *
import rounding,balance
f=ctypes.CDLL(None).expf
f.argtypes=[ctypes.c_float]
f.restype=ctypes.c_float

def system_expit(x):
    z=np.fromiter((f(-float(a)) for a in x.flat),dtype='f4',count=x.size).reshape(x.shape)
    return 1/(1+z)

def dump(label,p):
    return [label,p['match_unsplit'],p['match_split'],p['proof']['original_time_sha256']]

if __name__=='__main__':
    import contextlib
    results=[]
    for name,impl,segment,op in [
        ('c_384',rounding,384,system_expit),
        ('c_320b',balance,320,system_expit),
        ('b_320b',balance,320,expit),
        ('c_384b',balance,384,system_expit)]:
        forward.coefficients.__globals__['expit']=op
        cm.reset_layer.__globals__['expit']=op
        with contextlib.redirect_stdout(io.StringIO()):
            p=impl.experiment(name,segment)
        results.append(dump(name,p))
        if p['match_split']:break
    print('arithmetic',results,flush=True)
