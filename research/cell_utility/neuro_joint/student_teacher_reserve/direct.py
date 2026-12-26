"""Cross-check all stopping-score CDFs, before adding the common uncertainty in the public law."""
import ctypes as ct
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from shutil import which
from tempfile import TemporaryDirectory
import json
import subprocess
import sys

from . import mass

m,check,t,HERE,K=mass.m,mass.check,mass.t,mass.HERE,mass.K
U=1<<63


@contextmanager
def compiled():
    compiler=Path(which("g++"))
    flags=["-std=c++17","-O3","-Wall","-Wextra","-Werror","-shared","-fPIC"]
    with TemporaryDirectory() as tmp:
        lib=Path(tmp)/"direct.so"
        subprocess.run([compiler,*flags,"direct.cc","-o",lib],cwd=HERE,check=True)
        meta=dict(image=sha256(lib.read_bytes()).hexdigest(),compiler=sha256(compiler.read_bytes()).hexdigest(),
                  version=subprocess.check_output([compiler,"-dumpfullversion"]).decode().strip(),flags=flags)
        dll=ct.CDLL(str(lib))
        fn=dll.direct
        data,vector,num=ct.c_char_p,ct.POINTER(ct.c_uint64),ct.c_int
        fn.argtypes=[data,num,vector,num,data,num,vector,num]
        fn.restype=num
        yield fn,meta


def tensors(totals):
    flat=[v*U//m.T for row in totals for v in row]
    check(len(flat)==4*mass.HISTORY)
    return (ct.c_uint64*len(flat))(*flat)


def check_one(fn,table,data,seq):
    result=(ct.c_uint64*(mass.HISTORY+1))()
    check(fn(table,len(table),data,len(data),bytes(seq),len(seq),result,len(result))==0)
    return result[:-1],result[-1]


def run(binary,raw,packet):
    stamp=t.start()
    basis=(HERE/"mass.json").read_bytes()
    record=json.loads(basis)
    curves=mass.pieces(binary,record)
    table,totals,_,rows=m.audit.read(raw,packet)
    history=mass.Branches(table,rows)
    data=tensors(totals)
    active=mass.prefixes()
    stored={}
    for name,path in active.items():
        for key,series in zip(path,curves[name],strict=True):
            check(key not in stored or stored[key]==series)
            stored[key]=series
    clock=dict(prepare=t.elapsed(stamp))
    largest=hits=loss=0
    delta=mass.N*mass.E
    common=mass.S//U
    check(common*U==mass.S)
    with compiled() as (fn,meta):
        mark=t.start()
        for key,reported in sorted(stored.items()):
            early,missed=check_one(fn,table,data,key)
            _,stopped,wins=history.path(key)
            residual=mass.S-wins-sum(stopped)
            loss=max(loss,missed)
            prior=0
            for i,(v,z,cell) in enumerate(zip(early,stopped,reported,strict=True)):
                prior+=z
                check(v*common<=prior<=prior+residual<=(v+missed)*common)
                # Independent integer calculations of both ends after CDF and TV rounding.
                slack=delta.numerator*U
                den=delta.denominator
                lo=max(0,((v*den-slack)*mass.G)//(U*den))
                hi=min(mass.G,-((-((v+missed)*den+slack)*mass.G)//(U*den))) if i else 0
                check(lo<=cell[0]<=cell[1]<=hi)
                largest=max(largest,cell[0]-lo,hi-cell[1])
                hits+=1
        clock["rebuild"]=t.elapsed(mark)
    check(hits==52*2141)
    clock["total"]=t.elapsed(stamp)
    return dict(source=sha256(basis).hexdigest(),binary=record["binary"],compiler=meta,
                scale=U,terminal=hits,worst_rounding=loss,endpoint_gap=largest),clock


if __name__=="__main__":
    result,clock=run(*(Path(v).read_bytes() for v in sys.argv[2:5]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,sort_keys=True,indent=2))
