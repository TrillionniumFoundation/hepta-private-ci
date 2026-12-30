"""One extra HCSN row. Frozen coefficient capture, no labels or external data."""
from pathlib import Path
from hashlib import sha256
import os,sys,math,json
from fractions import Fraction as F
from functools import lru_cache
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
ROOT=Path(__file__).resolve().parent
Q=1<<38; K=1<<24
H=16; LIMIT=32
DELAY=24
PULSES=(0,6,16,DELAY)
B=F(3,16); BOX=F(1001,1000); EPS=F(1,1<<20)
def sha(b):return sha256(b).hexdigest()
def attach(root):
    for fn,h in [('core_small.py','571a0e8c50446892df68325a2208d1962fdec2da653b3ee0d224990dd7985da1'),
                 ('mq_synapse.py','0fdc9e515acfd043ab09ac510059df23e4ae96313dab3024bc6594626d32ff41')]:
        assert sha((root/fn).read_bytes())==h
    sys.path.insert(0,str(root))
    import core_small as core, mq_synapse as mq
    assert Path(core.__file__).resolve()==root/'core_small.py'
    return core,mq
def coeffs(core,pre):
    """Take the five scalar constants actually used by the frozen step."""
    result=[]
    def capture(frame,ev,arg):
        if frame.f_code==core.step.__code__ and ev=='return':
            s=frame.f_locals
            for k in ('db','g','rb','da','ra'):
                a=np.asarray(s[k])
                if k=='db' and a.ndim==0:a=a.astype('f4')
                assert a.dtype==np.dtype('f4'),(k,a.shape,a.dtype)
                assert a.min()==a.max()
                result.append(F(float(a.flat[0])))
        return capture
    prior=sys.gettrace()
    try:
        sys.settrace(capture)
        zero=np.zeros(1024,dtype='f4')
        core.step(zero,zero,zero+np.float32(pre))
    finally:sys.settrace(prior)
    assert len(result)==5
    return tuple(result)
I=F(1),F(0),F(0),F(1),F(0)
def after(a,b):
    x,g,c,y,r=a
    u,j,k,v,s=b
    return x*u,x*j+g*v,x*k+g*s+c,y*v,y*s+r
def power(a,n):
    y=I
    while n:
        if n&1:y=after(a,y)
        n>>=1
        if n:a=after(a,a)
    return y
def bounds(a):
    x,g,c,y,r=a
    return c,c+(x+g)*BOX,r,r+y*BOX
def init(core):
    hold,pos,neg=tuple(coeffs(core,p)for p in (-32,32,-1))
    ops=(I,power(pos,PULSES[1]),power(neg,PULSES[2]),power(hold,DELAY))
    return hold,pos,neg,ops
def possible(hold,a,h):
    d=hold[0]
    lo,hi,_,_=bounds(a)
    return float(lo),float(hi),float((lo-B)*d**h),float((hi-B)*d**h)
