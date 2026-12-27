"""Input types and pinned local dependencies."""
import os,sys
from pathlib import Path
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
sys.dont_write_bytecode=True
if not __debug__:raise RuntimeError('Do not disable assertions')
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'e6_circuit_blind'))
import decode as alg
import integer as fp
from decode import np
from itertools import product
from typing import NamedTuple
from hashlib import sha256
import json
U=fp.U
K=32
GUARD=100000


class Samples(NamedTuple):
    x:np.ndarray
    y:np.ndarray
    bits:int


class Diagnosis(NamedTuple):
    bridge:tuple
    terms:tuple  # WAIT, READ, REPAIR, Belief in that order. Each is (column, slope, bias).


def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def digest(p):return sha256((HERE/p).read_bytes()).hexdigest()


def arrays(net):return [np.asarray(net[k])for k in ('w1','b1','w2','b2')]


def mapping(w,b,v,d):
    return {k:z.tolist()for k,z in zip(('w1','b1','w2','b2'),(w,b,v,d),strict=True)}


def amend(net,diag,bridge=True,head=True):
    w,b,v,d=(z.copy()for z in arrays(net))
    if bridge:
        i,j=diag.bridge
        if i!=j:w[:,[i,j]]=w[:,[j,i]]
    if head:
        for a,(j,u,z)in enumerate(diag.terms):
            v[a,j]+=u
            d[a]+=z
    return mapping(w,b,v,d)
