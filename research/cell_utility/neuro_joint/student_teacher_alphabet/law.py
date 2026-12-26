"""Build the conditional histogram likelihoods and certify their binary projection."""
from contextlib import contextmanager
import ctypes
import json
from math import comb
from itertools import combinations_with_replacement
from pathlib import Path
from shutil import which
import subprocess
from tempfile import TemporaryDirectory

from . import base as a,correct

check,np,p,x,HERE,m = a.check,a.np,a.p,a.x,a.HERE,a.m
Q = a.Q
SIZE,BASE,D = a.SIZE,a.a.BASE,a.a.D
F = a.bit.k.F
BYTES = 352


@contextmanager
def compiled():
    compiler = Path(which("g++"))
    version = subprocess.check_output([compiler,"-dumpfullversion"]).decode().strip()
    flags = ["-std=c++17","-O3","-Wall","-Wextra","-Werror","-fPIC","-shared"]
    links = ["-lgmpxx","-lgmp"]
    with TemporaryDirectory() as folder:
        dest = Path(folder)/"law.so"
        subprocess.run([compiler,*flags,"law.cc",*links,"-o",dest],check=True,cwd=HERE)
        kernel = ctypes.CDLL(str(dest))
        version_gmp = ctypes.c_char_p.in_dll(kernel,"__gmp_version").value.decode("ascii")
        fn = kernel.table
        ptr = lambda dtype:np.ctypeslib.ndpointer(dtype,flags="C_CONTIGUOUS")
        fn.argtypes = [ctypes.c_int]*4+[ptr(np.uint64),ptr(np.uint64),ptr(np.uint16),ptr(np.uint8)]
        fn.restype = ctypes.c_int
        yield fn,dict(version=version,gmp=version_gmp,compiler=x.digest(compiler.read_bytes()),
                      flags=flags,links=links,binary=x.digest(dest.read_bytes()),size=dest.stat().st_size)


def rank(values):
    check(len(values) in (2,3,4) and min(values)>=0)
    return sum(comb(sum(values[:j])+j-1,j) for j in range(1,len(values)))


def indices(tags,d):
    check(tags.ndim==2 and tags.shape[1]==m.P and tags.min()>=0 and tags.max()<d and d in (2,3,4))
    ranks = np.zeros_like(tags,dtype=np.int32)
    for j in range(1,d):
        seen = tags<j
        cumulative = seen.sum(axis=1,keepdims=True)-seen
        offsets = np.array([comb(k+j-1,j) for k in range(48)],dtype=np.int32)
        ranks+=offsets[cumulative]
    check(ranks.min()>=0 and ranks.max()<comb(47+d-1,d-1))
    return ranks


def evaluate(fn,weights,split,per=16):
    data = np.ascontiguousarray(weights,dtype=np.uint64)
    d = data.shape[1]
    check(data.shape==(96,d) and 1<=per<=16 and 2<=d<=4 and 1<=split<d)
    check((data<=SIZE).all() and (data.sum(axis=1)==SIZE).all())
    n = 3*per-1
    count = comb(n+d-1,d-1)
    high = np.zeros((count,96),dtype=np.uint64)
    shift = np.zeros((count,96),dtype=np.uint16)
    target = np.zeros((96,n+1,BYTES),dtype=np.uint8)
    check(fn(per,d,split,count,data,high,shift,target)==0)
    projection = [[int.from_bytes(row.tobytes(),"little") for row in column] for column in target]
    norm = 3*(D*SIZE)**n
    check(all(sum(v)==norm for v in projection))
    check(high.min()>0 and np.all((shift==0)|(high>=1<<63)))
    return high,shift,projection


def restore(high,shift):
    check(np.finfo(F).nmant>=63 and np.finfo(F).minexp<=-3000)
    maximum = shift.max(axis=1,keepdims=True).astype(np.int32)
    raw = np.ldexp(high.astype(F),shift.astype(np.int32)-maximum)
    check(raw.min()>0 and np.isfinite(raw).all())
    return raw/raw.max(axis=1,keepdims=True)


def source():
    record = json.loads((HERE/"base.json").read_bytes())
    check(record["files"]==a.identity() and record["summary"]["scale"]==SIZE)
    corrected = json.loads((HERE/"correction.json").read_bytes())
    check(corrected["files"]==correct.identity())
    previous,*_ = a.bit.sources()
    record["correction"] = a.a.restore(corrected["correction"])
    record["anchor"] = a.a.restore(previous["lookup"])
    return record


def groups(d,split,n=47):
    check(2<=d<=4 and 1<=split<d)
    result=np.full(comb(n+d-1,d-1),-1,dtype=np.int32)
    for points in combinations_with_replacement(range(n+1),d-1):
        h=(0,)+points+(n,)
        counts=tuple(y-x for x,y in zip(h,h[1:]))
        result[rank(counts)]=n-points[split-1]
    check(result.min()>=0 and result.max()==n)
    return result


def refine(coarse,correction,anchor,d,split):
    flags=groups(d,split)
    check(len(flags)==len(coarse) and correction.shape==anchor.shape==(48,96))
    if d==2:
        check(np.array_equal(flags,np.arange(47,-1,-1)))
        return np.ascontiguousarray(anchor[flags])
    values=coarse*correction[flags]
    check(values.min()>0 and np.isfinite(values).all())
    return values/values.max(axis=1,keepdims=True)


def compute(fn,model,cuts):
    start = x.source.timestamp()
    check(6 in cuts and len(cuts) in (1,2,3))
    weights = a.letters(model["weights"],cuts)
    high,shift,marginal = evaluate(fn,weights,cuts.index(6)+1)
    check(x.digest(json.dumps(marginal,separators=(",",":")).encode())==model["summary"]["binary_projection"])
    matrix = refine(restore(high,shift),model["correction"],model["anchor"],len(cuts)+1,cuts.index(6)+1)
    # One portable deployment table can use ten bytes per entry for the rounded
    # 64-bit significand and signed exponent of the final normalized matrix.
    check(np.finfo(F).nmant==63)
    mantissa,exponent=np.frexp(matrix)
    encoded=np.ldexp(mantissa,64).astype(np.uint64)
    check(np.array_equal(np.ldexp(encoded.astype(F),exponent-64),matrix))
    check(exponent.min()>=-32768 and exponent.max()<32768)
    record = dict(cuts=list(cuts),states=len(high),bytes=high.nbytes+shift.nbytes,
                  loaded_bytes=matrix.nbytes,lookup=x.digest(encoded.astype("<u8").tobytes()+exponent.astype("<i2").tobytes()),
                  mantissa=x.digest(high.astype("<u8").tobytes()),
                  exponent=x.digest(shift.astype("<u2").tobytes()))
    return matrix,record,p.interval(start)
