"""All 20,825 four-letter panel histograms, with finite support preserved by Q48 rounding."""
from contextlib import contextmanager
import ctypes
from fractions import Fraction as Q
from itertools import combinations_with_replacement
from math import comb
from pathlib import Path
from shutil import which
from tempfile import TemporaryDirectory
import json
import subprocess
import sys

from ..student_teacher_alphabet import law as l

a,x,p,np,m,check=l.a,l.x,l.p,l.np,l.m,l.check
g,bit=a.g,a.a
HERE=Path(__file__).parent
FILES=("__init__.py","PLAN.md","mass.cc","law.py","test_law.py","../student_teacher_alphabet/rank.hpp",
       "../student_teacher_alphabet/base.py","../student_teacher_alphabet/base.json",
       "../student_teacher_bit/law.py","../student_teacher_exchange/generator.py",
       "../student_teacher_exchange/projection.json")
KINDS=("hidden","one","independent","sizes")
Q48=1<<48
D=1728
TOTAL=(D*Q48)**48
EPS=Q(48*3*33,2*Q48)
N=comb(51,3)
WIDTH=360


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def states(n):
    result=[None]*comb(n+3,3)
    for i,j,k in combinations_with_replacement(range(n+1),3):
        item=(i,j-i,k-j,n-k)
        index=l.rank(item)
        check(result[index] is None)
        result[index]=item
    check(None not in result)
    return result


@contextmanager
def compiled():
    compiler=Path(which("g++"))
    flags=["-std=c++17","-O3","-Wall","-Wextra","-Werror","-fPIC","-shared"]
    links=["-lgmpxx","-lgmp"]
    with TemporaryDirectory() as folder:
        path=Path(folder)/"mass.so"
        subprocess.run([compiler,*flags,"mass.cc",*links,"-o",path],cwd=HERE,check=True)
        lib=ctypes.CDLL(str(path))
        integer=ctypes.c_int
        ptr=lambda t:np.ctypeslib.ndpointer(t,flags="C_CONTIGUOUS")
        kernel=lib.distributions
        kernel.argtypes=[ptr(np.uint64),integer,ptr(np.uint8),integer]
        kernel.restype=integer
        version=dict(compiler=x.digest(compiler.read_bytes()),version=subprocess.check_output(
            [compiler,"-dumpfullversion"]).decode().strip(),gmp=ctypes.c_char_p.in_dll(
                lib,"__gmp_version").value.decode(),binary=x.digest(path.read_bytes()),
            size=path.stat().st_size,flags=flags,links=links)
        yield kernel,version


def letters():
    projection=json.loads((g.HERE/"projection.json").read_bytes())
    check(projection["files"]==g.identity() and tuple(g.PANEL)==KINDS and m.B==32 and m.P==48)
    den,cumulative=g.tables(projection)
    check(x.digest(cumulative.astype("<u8").tobytes())==projection["cumulative"])
    edges=np.zeros((288,132,6),dtype=np.int64)
    edges[:,:,1:-1]=cumulative
    edges[:,:,-1]=den
    source=np.diff(edges,axis=2)
    check(source.min()>=0 and (source.sum(axis=2)==den).all())
    raw=l.source()
    result=[]
    errors=[]
    for j,rows in enumerate(source.tolist()):
        hist=bit.histogram(rows,den,32)
        rounded,error=a.quantize(hist,132*den**32)
        if j<96:
            check(rounded==raw["weights"][j])
        row=(rounded[0],rounded[1],sum(rounded[2:6]),sum(rounded[6:]))
        check(sum(row)==Q48 and (min(row)>0 or j%96==0))
        result.append(row)
        errors.append(error)
    check(48*max(errors)<=EPS)
    return result,max(errors)


def produce(kernel,weights):
    values=np.ascontiguousarray(weights,dtype=np.uint64)
    check(values.shape==(288,4) and values.max()<=Q48 and (values.sum(axis=1)==Q48).all())
    output=np.zeros((4,N,WIDTH),dtype=np.uint8)
    check(kernel(values,values.size,output,output.size)==0)
    return output.tobytes()


def unpack(raw):
    check(len(raw)==4*N*WIDTH)
    flat=[int.from_bytes(raw[i:i+WIDTH],"little") for i in range(0,len(raw),WIDTH)]
    rows=[flat[j:j+N] for j in range(0,len(flat),N)]
    check(all(sum(row)==TOTAL for row in rows))
    return rows


def verify(laws,weights):
    # Recompute four corners and single-letter marginals without a 48-person expansion.
    check(l.Q==Q and len(l.BASE)==96 and sum(l.BASE)==576)
    keys=states(48)
    checked=0
    for letter in range(4):
        values=[int(t[letter]) for t in weights]
        base=sum(u*v for u,v in zip(l.BASE,values[:96],strict=True))
        sizes=sum(u*v for u,v in zip(tuple(l.BASE)*3,values,strict=True))
        grouped=1
        width=1
        for lo,hi in bit.BANDS:
            grouped*=sum(v**16 for v in values[lo:hi])
            width*=hi-lo
        hidden=grouped*(D**48//width)
        shared=sum(u*v**48 for u,v in zip(l.BASE,values[:96],strict=True))*(D**48//576)
        corner=l.rank(tuple(48*int(j==letter) for j in range(4)))
        for j,expected in enumerate((hidden,shared,(base*3)**48,sizes**48)):
            check(laws[j][corner]==expected)
            moment=sum(key[letter]*w for key,w in zip(keys,laws[j],strict=True))
            check(moment*D*Q48==TOTAL*48*(sizes if j==3 else 3*base))
            checked+=1
    return checked


def run():
    files=identity()
    mark=x.source.timestamp()
    weights,err=letters()
    clocks=dict(letters=p.interval(mark))
    mark=x.source.timestamp()
    with compiled() as (kernel,cc):
        clocks["build"]=p.interval(mark)
        mark=x.source.timestamp()
        raw=produce(kernel,weights)
        clocks["integration"]=p.interval(mark)
    mark=x.source.timestamp()
    rows=unpack(raw)
    check(min(map(min,rows))>0)
    corners=verify(rows,weights)
    clocks["audit"]=p.interval(mark)
    check(files==identity())
    meta=dict(files=files,weights=weights,compiler=cc,states=N,bytes=len(raw),mass=x.digest(raw),
              bits=TOTAL.bit_length(),corners=corners,moments=corners,variation=str(EPS),single=str(err),
              min_bits={key:min(row).bit_length() for key,row in zip(KINDS,rows,strict=True)})
    return meta,clocks,raw


if __name__=="__main__":
    summary,timings,raw=run()
    with Path(sys.argv[1]).open("x") as clock,Path(sys.argv[2]).open("xb") as out:
        out.write(raw)
        print(json.dumps(timings,indent=2,sort_keys=True),file=clock)
    print(json.dumps(summary,indent=2,sort_keys=True))
