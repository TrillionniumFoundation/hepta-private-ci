"""Query-time three-pulse resynchronization under the measured FP32 norm."""
from pathlib import Path
import sys,itertools
sys.path.insert(0,str(Path(__file__).resolve().parent))
from span_test import *
AMP=np.array([.3793670189742173,1.170375811902713,1.170375811902713])
def normalize(z,width):
    x=z*np.float32(math.sqrt(width)/8)
    return x/np.sqrt((x*x).sum(-1,keepdims=True)/width+np.float32(1e-6))
def encode_control(prep,op):
    n=len(op)
    z=np.zeros((n,32),dtype='f4')
    z[np.arange(n),14+np.asarray(prep)]=1
    z[np.arange(n),18+np.asarray(op)]=1
    z[:,21:31]=1
    assert ((z*z).sum(-1)==12).all()
    return z
def normfactor(width):
    return normalize(encode_control([1],[1]),width)[0,15]
def line(core,f):
    # Three independent pulse levels near the analytic p,q,q solution.
    # Search adjacent dyadic machine values, not examples or task labels.
    f=np.float32(f)
    center=((AMP+32)/f).astype('f4')
    off=np.indices((13,161,161)).reshape(3,-1)-np.array([6,80,80])[:,None]
    weights=(center.view('u4')[:,None]+off).astype('u4').view('f4')
    drives=weights*f-np.float32(32)
    b=np.full(off.shape[1],3/16,dtype='f4')
    r=np.ones_like(b)
    for v in drives:b,r=core.step(b,r,v)
    index=np.where((b==.5)&(r==.5))[0]
    if not len(index): raise ValueError('no pulse')
    select=index[np.argmin((off[:,index]**2).sum(0))]
    aux=np.float32(np.array((64,31))/f)
    return dict(f=float(f),found=len(index),sync=weights[:,select].tolist(),
        pre=drives[:,select].tolist(),extra=aux.tolist(),physical=(aux*f-32).tolist())
