"""Build 15/32-person marginals once. Measure one query, edge cases and every key."""
from contextlib import contextmanager
import ctypes
from pathlib import Path
from shutil import which
from tempfile import TemporaryDirectory
import json
import resource
import subprocess
import sys

from . import packet as a

l,np,p,x,HERE,check=a.l,a.np,a.p,a.x,a.HERE,a.check
FILES=("packet.py","wire.py","shipping.json","query.cc","query.py","test_query.py",
       "../student_teacher_alphabet/rank.hpp")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


@contextmanager
def compiled():
    compiler=Path(which("g++"))
    version=subprocess.check_output([compiler,"-dumpfullversion"]).decode().strip()
    flags=["-std=c++17","-O3","-Wall","-Wextra","-Werror","-fPIC","-shared"]
    links=["-lgmpxx","-lgmp"]
    with TemporaryDirectory() as folder:
        path=Path(folder)/"query.so"
        subprocess.run([compiler,*flags,"query.cc",*links,"-o",path],check=True,cwd=HERE)
        lib=ctypes.CDLL(str(path))
        ptr=lambda t:np.ctypeslib.ndpointer(t,flags="C_CONTIGUOUS")
        lib.create.argtypes=[ptr(np.uint64),ptr(np.uint64)]
        lib.create.restype=ctypes.c_void_p
        lib.read_rows.argtypes=[ctypes.c_void_p,ctypes.c_int,ptr(np.uint16),ptr(np.uint64),
                                ptr(np.uint16),ptr(np.uint64)]
        lib.read_rows.restype=ctypes.c_int
        lib.release.argtypes=[ctypes.c_void_p]
        lib.release.restype=None
        receipt=dict(version=version,gmp=ctypes.c_char_p.in_dll(lib,"__gmp_version").value.decode("ascii"),
                     compiler=x.digest(compiler.read_bytes()),flags=flags,links=links,
                     binary=x.digest(path.read_bytes()),bytes=path.stat().st_size)
        yield lib,receipt


@contextmanager
def prepare(lib,weights):
    check(weights.shape==(96,4) and weights.dtype==np.uint64)
    memory=np.zeros(5,dtype=np.uint64)
    handle=lib.create(weights,memory)
    check(bool(handle))
    try:
        names=("integers","limb_bytes","reserved_limbs_bytes","other_bytes","limb_width")
        yield handle,dict(zip(names,memory.tolist(),strict=True))
    finally:
        lib.release(handle)


def coefficients(lib,context,keys):
    check(keys.ndim==1 and 1<=len(keys)<=a.CELLS and keys.dtype==np.uint16)
    high=np.zeros((len(keys),96),dtype=np.uint64)
    shift=np.zeros_like(high,dtype=np.uint16)
    stats=np.zeros(2,dtype=np.uint64)
    check(lib.read_rows(context,len(keys),keys,high,shift,stats)==0)
    return high,shift,dict(terms=int(stats[0]),all_columns_checked=bool(stats[1]))


def run(payload):
    start=x.source.timestamp()
    files=identity()
    receipt=json.loads((HERE/"shipping.json").read_bytes())
    check(receipt["files"]==a.identity() and x.digest(payload)==receipt["transfers"]["PKS1"]["wire"])
    _,_,info,_=a.source()
    check(receipt["lookup"]==info["lookup"])
    timing={}
    noted=x.source.timestamp()
    with compiled() as (lib,cc):
        timing["build"]=p.interval(noted)
        noted=x.source.timestamp()
        weights,correction=a.unpack(payload)
        timing["decode"]=p.interval(noted)
        noted=x.source.timestamp()
        with prepare(lib,weights) as (context,memory):
            timing["initialize"]=p.interval(noted)
            keys=[[l.rank((12,12,12,11))],[l.rank((47,0,0,0))],[l.rank((0,0,0,47))],
                  [l.rank((23,0,15,9))],[l.rank((11,12,12,12))]]
            trials=[]
            timing["single"]=[]
            for record in keys:
                noted=x.source.timestamp()
                high,shift,count=coefficients(lib,context,np.array(record,dtype=np.uint16))
                # For the chosen cuts, J counts the fourth letter only.
                # Extract J by inverting the final combinadic term, without building all row IDs.
                j=47
                while j>0 and l.comb(47-j+3,3)<=record[0]:
                    j-=1
                matrix=a.materialize(high,shift,correction,np.array([j]))
                timing["single"].append(p.interval(noted))
                trials.append(dict(id=record[0],j=j,terms=count["terms"],digest=x.digest(a.encode(matrix))))
            noted=x.source.timestamp()
            high,shift,count=coefficients(lib,context,np.arange(a.CELLS,dtype=np.uint16))
            timing["all_keys"]=p.interval(noted)
            check(count["all_columns_checked"] and count["terms"]==816*6545)
            noted=x.source.timestamp()
            groups=l.groups(4,3)
            matrix=a.materialize(high,shift,correction,groups)
            timing["normalize"]=p.interval(noted)
            noted=x.source.timestamp()
            direct=a.check_matrix(info,high,shift,matrix)
            check(x.digest(direct)==receipt["transfers"]["PKM1"]["wire"])
            for trial in trials:
                j=trial["id"]
                check(groups[j]==trial["j"] and x.digest(a.encode(matrix[j:j+1]))==trial["digest"])
            timing["verify"]=p.interval(noted)
    check(files==identity())
    timing["all"]=p.interval(start)
    timing["peak_rss_linux_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return dict(files=files,compiler=cc,model=info["lookup"],entries=matrix.size,keys=len(matrix),
                aggregate=count,tests=trials,memory=memory),timing


if __name__=="__main__":
    result,cost=run(Path(sys.argv[2]).read_bytes())
    with Path(sys.argv[1]).open("x") as target:
        print(json.dumps(cost,sort_keys=True,indent=2),file=target)
    print(json.dumps(result,sort_keys=True,indent=2))
