"""Cross-check each matrix orientation, lazy fallback and the previous extent failure."""
import numpy as np

from ..direct_line.dyadic import prepare
from ..direct_native.operations import LIMIT,Native,layout,transpose
from ..direct_shards.wire import N
from ..model import check
from .adapter import Packed


def audit(item,source):
    if item.forward is not None:
        check(item.forward==layout(source.a) and item.backward==layout(transpose(source.a,N))
              and item.exp==source.exponent and item.labels==source.labels,"matrix identity")
    else:
        check(item.backward is None,"paired fallback")


def synthetic():
    rng = np.random.default_rng(198724)
    for n in (0,1,512,513):
        a = np.zeros((n,N),"<f4")
        a[:,0] = 1.
        yield a,not 1<=n<=512
    a = np.zeros((3,N),"<f4")
    a[:,1] = -0.
    yield a.copy(),False
    a[0,:2] = (1.,np.nextafter(np.float32(0),np.float32(1)))
    yield a.copy(),True
    a[0,:3] = (-2**63,1.,-2**63)
    yield a.copy(),False
    a[0,:3] = (2**63,1.,-2**63)
    yield a.copy(),True
    a = np.zeros((512,N),"<f4")
    a[:,:129] = 1.
    yield a.copy(),False
    a[0,129] = 1.
    yield a.copy(),True
    for _ in range(20):
        n = rng.integers(1,150)
        a = np.zeros((n,N),"<f4")
        a[:,::8] = rng.uniform(-1.,1.,(n,len(a[0,::8])))
        a[::3] = -0.
        yield a,False


def validate(call):
    total,invalid,stopped = 0,0,[]
    for a,refuse in synthetic():
        y = np.arange(len(a))%2
        src = prepare(a,y)
        packed = Packed(a,y,call)
        check((packed.forward is None)==refuse and packed.backing is None,"lazy")
        audit(packed,src)
        x = np.ones(N,"<f4")
        r = packed.residual(x)
        check(r==src.residual(x) and packed.gradient(r)==src.gradient(r),"matrix fallback")
        check((packed.backing is not None)==refuse,"materialization")
        if len(a) in (0,513):
            old = Native(a,y,call)
            check(old.forward is None and old.backward is not None,"prior extent")
            try:
                old.gradient(r)
            except ValueError as e:
                check(str(e)=="native call","prior error")
                stopped.append(len(a))
            else:
                raise ValueError("old extent should stop")
        total += 1
        invalid += int(refuse)
    a = np.zeros((2,N),"<f4")
    a[:,0] = a[:,1] = 1.
    src = prepare(a,np.zeros(2))
    x = np.ones(N,"<f4")
    x[2] = np.nextafter(np.float32(0),np.float32(1))
    packed = Packed(a,np.zeros(2),call)
    check(packed.product(packed.forward,[LIMIT//2]*N,"boundary") is None,"strict bound")
    r = packed.residual(x)
    first = packed.backing
    check(first is not None and r==src.residual(x) and packed.gradient(r)==src.gradient(r)
          and packed.cost["forward_fallback"]==packed.cost["backward_fallback"]==1
          and first is packed.backing,"vector fallback")
    return dict(matrix_cases=total,rejected=invalid,old_stopped=stopped,vector_fallback=True)
