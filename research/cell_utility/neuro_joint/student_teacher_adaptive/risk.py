"""Risk and frozen-adversary first-hit coefficients with conservative integer bounds."""
from contextlib import contextmanager
import ctypes as ct
from fractions import Fraction as Q
from pathlib import Path
from shutil import which
import struct
import subprocess
from tempfile import TemporaryDirectory

from ..student_teacher_recheck import fit as f

k,G,S,D,M,N,check,t=f.k,f.G,f.S,f.D,f.M,f.N,f.check,f.t
K=k.K
W=2*K+1
EPS=f.f.EPS
HERE=Path(__file__).parent


@contextmanager
def compiled():
    flags=["-std=c++17","-O3","-Wall","-Wextra","-Werror","-fPIC","-shared"]
    link=["-lgmpxx","-lgmp"]
    compiler=Path(which("g++"))
    with TemporaryDirectory() as tmp:
        target=Path(tmp)/"risk.so"
        subprocess.run([compiler,*flags,"risk.cc",*link,"-o",target],cwd=HERE,check=True)
        library=ct.CDLL(str(target))
        fn=library.solve_risk
        data,num,ptr=ct.c_char_p,ct.c_int,ct.c_void_p
        fn.argtypes=[data,num,data,data,num,data,num,ptr,num,ct.c_uint64,ptr,num,ptr,ptr]
        fn.restype=num
        meta=dict(flags=flags,link=link,version=subprocess.check_output([compiler,"-dumpfullversion"]).decode().strip(),
                  gmp=ct.c_char_p.in_dll(library,"__gmp_version").value.decode("ascii"),
                  compiler=t.sha256(compiler.read_bytes()).hexdigest(),binary=t.metadata(target.read_bytes()))
        yield fn,meta


def support(moves):
    points=set(moves)
    check(max(points)==2*K and min(points)>=-2*K)
    return bytes(int(i in points) for i in range(-2*K,2*K+1))


def solve(fn,policy,model,moves,gates,q):
    signals=support(moves)
    a,b=model["rows"]
    loss=model["error"]
    check(len(policy)==(M+1)*W and len(a)==len(b)==16*(4*K+1))
    n=len(gates)
    check(1<=n<=M and 0<=q<=D)
    check(all(0<=l<=h<=G for l,h in gates))
    lower=(ct.c_uint64*(n+1))(0,*[x[0] for x in gates])
    val=ct.c_uint64(0)
    path=ct.create_string_buffer(n*W*4)
    distribution=(ct.c_longdouble*(n+1))()
    check(ct.sizeof(ct.c_longdouble)==16 and ct.alignment(ct.c_longdouble)>=16)
    check(fn(policy,len(policy),a,b,len(a),signals,len(signals),lower,n,q,path,n*W,
             ct.byref(val),distribution)==0)
    raw=bytes(distribution)
    hits=[int.from_bytes(raw[i:i+16],"little") for i in range(16,len(raw),16)]
    check(sum(hits)<=S)
    # A supremum over controls is non-expansive. Each step loses at most one floor
    # in the convolution and one in the mixture, besides the transition row loss.
    bias=n*EPS
    gap=max(u-l for l,u in gates)
    lo=max(Q(0),Q(val.value,G)-bias)
    hi=min(Q(1),Q(val.value+gap+2*n,G)+bias+n*Q(loss,S))
    # The frozen forward path discards mass, so only TV slack is needed downwards.
    weights=[max(0,t.lo(Q(x,S)-bias)) for x in hits]
    check(sum(x*y[0] for x,y in zip(weights,gates,strict=True))<=t.hi(hi)*G)
    delayed=sum(j!=4*K for j,_ in struct.iter_unpack("<HH",path.raw))
    second=sum(b for _,b in struct.iter_unpack("<HH",path.raw))
    return dict(interval=f.span((lo,hi)),weights=weights,delayed=delayed,second=second,
                digest=t.sha256(path.raw).hexdigest(),floor=val.value),path.raw
