"""Check both lattices by binary interval exponentiation. No log values used in acceptance."""
from fractions import Fraction as Q
from hashlib import sha256
from math import ceil,log,log1p
from pathlib import Path
import json
import struct
import sys

from ..student_teacher_separate import audit as a

HERE=Path(__file__).parent
T,E,check=a.T,a.E,a.check
S=1<<320
M=10**18
R=10**12


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def pair(x):
    return (S*x)//1,-((-S*x)//1)


def mul(x,y):
    return (x[0]*y[0])//S,-((-x[1]*y[1])//S)


def power(x,n):
    check(isinstance(n,int))
    if n<0:
        x=1/x
        n=-n
    y=pair(x)
    z=S,S
    while n:
        if n&1:
            z=mul(z,y)
        y=mul(y,y)
        n>>=1
    return z


def coefficients(states,values,base):
    masses=[power(base,j) for j in values]
    low=min(v[0] for v in masses)
    high=max(v[1] for v in masses)
    padding=2*E*(high-low)
    out=[]
    for group in (False,True):
        terms=[sum(x*hi for x,(lo,hi) in zip(row,masses,strict=True)) for hit,row in states.values() if hit==group]
        exact=(Q(max(terms),T*T)+padding)/S
        target=ceil(M*exact)
        check(0<=Q(target,M)-exact<Q(1,M))
        out.append(target)
    return out


def aggregate(first,second):
    return Q(first[0]+3*first[1],4*M),Q(second[0]+19*second[1],20*M)


def ratio(bound):
    return min(R,-((-bound[1]*R)//S))


def step(n,u,v,base):
    # A numerical proposal is followed by rigorous checks of this and the prior integer.
    z=ceil((n*log(float(u))+log(1024))/log1p(float(base-1)))
    x=mul(power(u,n),power(base,-z))
    y=mul(power(v,n),power(base,z-1))
    check(x[1]*1024<=S and x[0]*base*1024>S)
    check(20*y[1]<=S or 20*y[0]>S)
    return [z,ratio(x),ratio(y),20*y[1]<=S]


def audit(model,states,reference,affinity):
    values=model["score"]
    j=model["step"]
    base=Q(j+1,j)
    check(max(map(abs,values))<=(4095 if j==1024 else 32767))
    first=coefficients(states,values,base)
    second=coefficients(states,[-x for x in values],base)
    check((first,second)==(model["upper"],model["inverse"]))
    u,v=aggregate(first,second)
    size=reference["needed"]
    target=base/20480
    check(power(affinity,2*size)[1]<=target*S<power(affinity,2*size-2)[0])
    digest=sha256()
    passed=[]
    for n in range(1,16385):
        row=step(n,u,v,base)
        digest.update(struct.pack("<iqq?",*row))
        if str(n) in reference["rows"]:
            check(row==reference["rows"][str(n)])
        if row[-1]:
            passed.append(n)
    check(digest.hexdigest()==reference["digest"])
    check(size<=min(passed)==reference["first"] and len(passed)==reference["passed"])
    return dict(first=min(passed),necessary=size,verified=16384,decisions=digest.hexdigest())


def joint_laws(raw,packet):
    _,weights,_,_=a.old.read(raw,packet)
    _,bins=a.project(a.read("fit"),weights)
    return a.populations(bins)


def run(raw,packet):
    fit=read("fit")
    check(all(sha256((HERE/k).read_bytes()).hexdigest()==d for k,d in fit["files"].items()))
    old=read("../student_teacher_ratio/fit")
    check(fit["floor"]==old["affinity"][0] and fit["unit"]==10**15)
    rho=Q(fit["floor"],fit["unit"])
    previous=bytes.fromhex(old["packet"])
    states=joint_laws(raw,packet)
    verified={}
    for step,data in fit["results"].items():
        cfg=bytes.fromhex(data["packet"])
        model=data["model"]
        check(int(step)==model["step"] and len(cfg)==142 and cfg[:14]==previous[:14])
        values=struct.unpack("<64h",cfg[14:])
        check(list(values)==model["score"])
        verified[step]=audit(model,states,data["after"],rho)
    return dict(source=sha256((HERE/"fit.json").read_bytes()).hexdigest(),grid=S,results=verified)


if __name__=="__main__":
    print(json.dumps(run(*(Path(z).read_bytes() for z in sys.argv[1:3])),sort_keys=True,indent=2))
