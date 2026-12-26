"""Balanced and relaxed allocation likelihoods using positive arithmetic and all prefix counts."""
from contextlib import contextmanager
import ctypes
from hashlib import sha256
from itertools import product
from math import comb
from pathlib import Path
from shutil import which
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from . import compact as c

m,p,check = c.m,c.p,c.check
HERE = Path(__file__).parent
ROWS = np.ascontiguousarray(list(product(range(8),range(8,32),range(32,96))),dtype=np.int32)
F = np.longdouble
SCALE = 1<<36


@contextmanager
def library():
    compiler = Path(which("g++"))
    version = subprocess.check_output([compiler,"-dumpfullversion"]).decode().strip()
    source = HERE/"structure.cc"
    flags = ["-std=c++17","-O3","-fPIC","-shared","-fno-fast-math","-ffp-contract=off","-Wall","-Wextra","-Werror"]
    check(ctypes.sizeof(ctypes.c_longdouble)==np.dtype(F).itemsize and np.finfo(F).nmant>=63)
    with TemporaryDirectory() as folder:
        path = Path(folder)/"law.so"
        subprocess.run([compiler,*flags,source.name,"-o",path],check=True,cwd=HERE)
        fn = ctypes.CDLL(str(path)).integrate
        values = np.ctypeslib.ndpointer(F,flags="C_CONTIGUOUS")
        indices = np.ctypeslib.ndpointer(np.int32,flags="C_CONTIGUOUS")
        fn.argtypes = [ctypes.c_int]*4+[values,indices,values,values]
        fn.restype = ctypes.c_int
        info = dict(version=version,compiler=sha256(compiler.read_bytes()).hexdigest(),flags=flags,
                    size=path.stat().st_size,library=sha256(path.read_bytes()).hexdigest(),
                    source=sha256(source.read_bytes()).hexdigest(),mantissa=np.finfo(F).nmant+1)
        yield fn,info


def evaluate(fn,ratios,balanced,triples=ROWS):
    n,d = ratios.shape
    check(n%3==0 and 3<=n<=48 and 3<=d<=96 and triples.shape[1:]==(3,))
    check(0<len(triples)<=12288 and triples.min()>=0 and triples.max()<d)
    values = np.ascontiguousarray(ratios,dtype=F)
    pairs = np.ascontiguousarray(triples,dtype=np.int32)
    total,result = np.zeros(1,dtype=F),np.zeros_like(values)
    status = fn(n//3,d,len(pairs),int(balanced),values,pairs,result,total)
    check(status==0 and 0<total[0]<F("1e29"))
    check(np.all(np.abs(result.sum(axis=1)-total[0])<F("1e-13")*total[0]))
    divisor = comb(n,n//3)*comb(2*n//3,n//3) if balanced else 3**n
    return total[0]/F(str(divisor*len(pairs))),result/total[0]


def array(raw):
    # Parse exact integers once. Scale each person independently to keep likelihoods in [0,1].
    rows = np.array([[F(str(v)) for v in row] for row in raw],dtype=F)
    check((rows.max(axis=1)>0).all())
    normalized = rows/rows.max(axis=1,keepdims=True)
    check((normalized>=0).all() and normalized[normalized>0].min()>F("1e-64"))
    return normalized


def known(ratios):
    prior = np.asarray(p.prior.BASE,dtype=F)/576
    rows = ratios*prior
    marginal = rows.sum(axis=1)
    common = ratios.prod(axis=0)*prior
    total = common.sum()
    check(total>0 and (marginal>0).all())
    return (total,np.broadcast_to(common/total,rows.shape)),(marginal.prod(),rows/marginal[:,None])


def average(*entries):
    evidence,posterior = zip(*entries,strict=True)
    totals = np.asarray(evidence,dtype=F)
    check((totals>0).all())
    weights = totals/totals.sum()
    post = sum(row*w for row,w in zip(posterior,weights,strict=True))
    check(np.abs(post.sum(axis=1)-1).max()<F("1e-12"))
    return post,weights


def binary(prob):
    check(np.isfinite(prob).all() and (prob>=0).all() and (prob<=1+F("1e-14")).all())
    return np.rint(prob*SCALE).astype(np.int64).tolist()


def means(probs):
    return binary(probs@np.arange(96,dtype=F)/256)


def projected(probs):
    indices = np.asarray(p.prior.ASSIGN,dtype=np.int32)
    columns = np.column_stack([probs[:,indices==j].sum(axis=1) for j in range(m.K)])
    scaled = columns*m.HALF
    result = np.floor(scaled).astype(np.int64)
    for j,raw in enumerate(result):
        remaining = m.HALF-int(raw.sum())
        check(0<=remaining<=m.K)
        # Quantized remainders impose a stable arm-index tie break near equality.
        rest = np.rint((scaled[j]-raw)*(1<<30)).astype(np.int64)
        raw[np.argsort(-rest,kind="stable")[:remaining]] += 1
    check((result.sum(axis=1)==m.HALF).all())
    return result
