"""Separate teacher/size factors from z and compute all 32-step prefix probabilities."""
from contextlib import contextmanager
import ctypes as ct
from fractions import Fraction as Q
from hashlib import sha256
from itertools import combinations_with_replacement
from math import comb, factorial
from pathlib import Path
from shutil import which
from tempfile import TemporaryDirectory
import json
import subprocess

from ..student_teacher_decide import law as previous

l,np,check=previous.l,previous.np,previous.check
HERE=Path(__file__).parent
N,M,Z=32,132,96
W=comb(N+4,4)
D=256*6144
SCALE=1<<80
PRIOR=tuple(l.BASE)
RATES=((0,64,128,256),(0,8,32,128),(0,1,8,64))


@contextmanager
def compiled():
    binary=Path(which("g++"))
    flags=["-std=c++17","-O3","-Wall","-Wextra","-Werror","-shared","-fPIC"]
    with TemporaryDirectory() as tmp:
        target=Path(tmp)/"coefficients.so"
        subprocess.run([binary,*flags,"coefficients.cc","-o",target],cwd=HERE,check=True)
        meta=dict(compiler=sha256(binary.read_bytes()).hexdigest(),flags=flags,
                  version=subprocess.check_output([binary,"-dumpfullversion"]).decode().strip(),
                  image=sha256(target.read_bytes()).hexdigest())
        lib=ct.CDLL(str(target))
        fn=lib.coefficients
        array=lambda dtype:np.ctypeslib.ndpointer(dtype,flags="C_CONTIGUOUS")
        fn.argtypes=[array(np.uint16),ct.c_int,ct.c_int,array(np.uint64),ct.c_int]
        fn.restype=ct.c_int
        yield fn,meta


def states(n):
    out=[None]*comb(n+4,4)
    for skip in combinations_with_replacement(range(n+1),4):
        points=(0,)+skip+(n,)
        h=tuple(y-x for x,y in zip(points,points[1:]))
        index=sum(comb(z+j,j+1) for j,z in enumerate(skip))
        check(out[index] is None)
        out[index]=h
    check(None not in out)
    return out


def extract(fn,weights,n):
    check(1<=n<=32 and weights.shape==(M,5))
    result=np.empty((comb(n+4,4),7),dtype=np.uint64)
    check(fn(weights,weights.size,n,result,result.size)==0)
    body=result.astype("<u8").tobytes()
    values=[int.from_bytes(body[i:i+56],"little") for i in range(0,len(body),56)]
    check(0<sum(values)<=M*6150**n<1<<448)
    return values,sha256(body).hexdigest()


def factors(size,z):
    return [1024*(256-z)+w*z for w in RATES[size-1]]+[z]


def terms(projection,size):
    check(1<=size<=3 and projection["mass"]==6144 and len(projection["atoms"])==M)
    terms=[]
    for person in projection["atoms"]:
        check(person[4][0]==0 and all(x[0]%1024==0 for x in person[:4]))
        rule=[v[0]//1024 for v in person[:4]]+[person[4][size]]
        check(sum(rule[:4])==6 and 0<sum(rule)<=6150 and min(rule)>=0)
        for z in (0,1,95,256):
            original=[(256-z)*v[0]+z*v[size] for v in person]
            check([x*y for x,y in zip(rule,factors(size,z),strict=True)]==original)
            check(sum(original)==D)
        terms.append(rule)
    return np.asarray(terms,dtype=np.uint16)


def public():
    projection=json.loads((previous.g.HERE/"projection.json").read_bytes())
    check(projection["files"]==previous.g.identity())
    normal,cuts=previous.g.tables(projection)
    check(normal==D)
    check(sha256(cuts.astype("<u8").tobytes()).hexdigest()==projection["cumulative"])
    edges=np.zeros((3*Z,M,6),dtype=np.int64)
    edges[:,:,1:-1]=cuts
    edges[:,:,-1]=D
    return projection,np.diff(edges,axis=2)


def evaluate(weights,factor,states,n):
    # h always has five entries. Skip paths proved impossible by the teacher coefficients.
    powers=[[v**i for i in range(n+1)] for v in factor]
    p,q,r,s,t=powers
    result=[0]*len(states)
    counts=[0]*(n+1)
    for index,h in enumerate(states):
        w=weights[index]
        if w:
            h0,h1,h2,h3,h4=h
            mass=w*p[h0]*q[h1]*r[h2]*s[h3]*t[h4]
            result[index]=mass
            counts[h4]+=mass
    return result,counts


def peers(letters,den,n=47):
    check(len(letters)==4 and sum(letters)==den and min(letters)>0)
    # All floors of the single-device masses and the final rank masses err downwards.
    bins=[x*SCALE//den for x in letters]
    powers=[[v**i for i in range(n+1)] for v in bins]
    values=[]
    for a,b,c,d in previous.states(n):
        count=factorial(n)//(factorial(a)*factorial(b)*factorial(c)*factorial(d))
        weight=count*powers[0][a]*powers[1][b]*powers[2][c]*powers[3][d]
        values.append(weight//SCALE**(n-1))
    check(0<=SCALE-sum(values)<=len(values)+4*n)
    return values


def quantized(numerators,den):
    check(min(numerators)>=0)
    vals=[x*SCALE//den for x in numerators]
    check(0<=sum(numerators)*SCALE//den-sum(vals)<=len(vals))
    return vals


def digest(values):
    return sha256(b"".join(v.to_bytes(11,"little") for v in values)).hexdigest()


def high(rows):
    return sorted(range(len(rows[0])),key=lambda j:(-max(row[j] for row in rows),j))
