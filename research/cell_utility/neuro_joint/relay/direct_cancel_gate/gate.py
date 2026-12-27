"""The buyer knows only posterior, remaining key count, label support and fee."""
import ctypes as C
from contextlib import contextmanager
from tempfile import TemporaryDirectory
from pathlib import Path
from fractions import Fraction as F
import subprocess
from ..direct_repeated.study import check
from ..direct_cancel_guard.guard import feasible
from ..direct_cancel_coin.policy import after,terms
from ..direct_cancel_dual.bound import UNIT,probability,guarantees
from ..direct_cancel_cells.model import loss,LABELS


D,B = 65536,10000


def rounding(prior):
    check(probability(prior) and len(prior)==3,"prior")
    v = tuple(t*D for t in prior)
    u = [int(t) for t in v]
    for i in sorted(range(3),key=lambda i:u[i]-v[i])[:D-sum(u)]:
        u[i] += 1
    out = tuple(F(t,D) for t in u)
    check(probability(out) and all(abs(p-q)<=F(1,D) for p,q in zip(prior,out)),"rounding")
    return out


def test(prior,base,r,p):
    check(r>=1 and probability(prior) and (not base or prior[1]==0) and p>=0,"problem")
    labels = feasible(base,r,())
    if r==1:
        return min(loss(prior,LABELS[i]) for i in labels)>p,F(0)
    k = len(labels)
    a = F(k,k-1)
    t = (loss(prior,LABELS[0])-p)/(2*a*(r-1))
    d = min(prior[0],max(F(0),t))
    return a*d*(2*prior[0]-d)>p,d


def policy(prior,base,r,d):
    if r==1:
        return (UNIT[0],UNIT[2] if base else UNIT[1],UNIT[2])
    return tuple(after(prior,base,r,"face",d,v) for v in range(3))


def floor(prior,base,r,act):
    rows = ((d,n,r-n-d) for d in range(r+1) for n in range(r+1-d))
    return min(guarantees(prior,base,r,act,rows))


def packed(prior,base,r,p):
    u,n,c = (t*D for t in prior)
    f = p*B
    check(all(t.denominator==1 for t in (u,n,c,f)) and u+n+c==D,"quantized")
    check(0<=f<=2*B and 0<=r<=4096 and (not base or n==0) and min(u,n,c)>=0,"width")
    return (r,2 if base else 3,int(u),int(n),int(f))


@contextmanager
def native():
    with TemporaryDirectory() as td:
        so = str(Path(td)/"gate.so")
        subprocess.run(["cc","-std=c17","-O3","-fPIC","-shared","-Wall","-Wextra","-Werror",
                        str(Path(__file__).with_suffix(".c")),"-o",so],check=True)
        lib = C.CDLL(so)
        lib.check_gate.restype = C.c_int
        lib.check_gate.argtypes = [C.c_uint32]*5
        lib.batch.restype = C.c_uint64
        lib.batch.argtypes = [C.POINTER(C.c_uint32),C.c_size_t,C.c_uint32]
        yield lib
