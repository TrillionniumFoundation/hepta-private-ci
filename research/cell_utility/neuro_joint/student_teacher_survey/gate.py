"""One fixed sample size per decision. No use of private labels or held-out scores."""
from fractions import Fraction as Q
from hashlib import sha256
from itertools import product
from math import isqrt
from pathlib import Path
import json
import struct
import sys

from . import verify as v
from ..student_teacher_reserve.mass import t

HERE,read,check=v.HERE,v.read,v.check
N=(16,64,256,1024,4096)
K=(64,256,1024,4096,16384)
DROP=(0,2,5,10,25)
POP=(0,50,75,80,90,95,100)
FROZEN={75:"T-454@6",90:"T-286"}
OFF=1<<60
R=10**12
VERSION={"calibrated":6,"positive":7}
HEADER=struct.Struct("<BBHIqq")
FILES=("PLAN.md","POWER.md","contrast.json","verified.json","verify.py","gate.py","test_gate.py",
       "../student_teacher_slope/selection.json","../student_teacher_slope/verified.json",
       "../student_teacher_pilot/price.json")


def identity():
    return {name:sha256((HERE/name).read_bytes()).hexdigest() for name in FILES}


def floor(v):
    return v.numerator*R//v.denominator


def ceil(v):
    return -((-v.numerator)//v.denominator)


def compact(record):
    # Outward rounding of unnormalized integer-product moments.
    groups=[]
    for j in ("0","1"):
        a=record["groups"][j]
        u=Q(floor(Q(a["minimum"])),R)
        w=-Q(floor(-Q(a["maximum"])),R)
        z=-Q(floor(-Q(a["second"])),R)
        check(u<=w and z>=0)
        groups.append((u,w,z))
    check(groups[0][1]<groups[1][1] and groups[0][0]<groups[1][0])
    return groups


def mix(groups,p):
    check(0<=p<=1)
    x,y,z=[(1-p)*a+p*b for a,b in zip(*groups,strict=True)]
    var=z-max(x,0)**2-min(y,0)**2
    check(var>=0)
    return x,y,var


def slack(width,n):
    # ceil(width * sqrt(7 n/2)), no floating point and no division by n.
    twice=width**2*7*n
    z=isqrt(twice//2)
    if 2*z*z<twice:
        z+=1
    check(2*(z-1)**2<twice<=2*z*z)
    return z


def score(record,price,p):
    ident=FROZEN[price]
    a,b=record["results"]["main"]["winning"][ident][:2]
    return (a+b*p)/record["coefficient_grid"]


def preflight(record):
    check(record["coefficient_grid"]==64*10**30)
    table={}
    for tag,ident in FROZEN.items():
        choice=record["results"]["main"]["survey"][str(tag)]
        gain=choice["lower"]
        check(ident==choice["label"] and 0<gain==score(record,tag,Q(tag,100))*10**18//1)
        table[tag]=Q(gain,10**18)
    return table


def bill(n,bytes_,cpu):
    wire=Q(2*145*n,48)+bytes_
    elapsed=n*(2*cpu+Q(64,10**6))
    return wire,elapsed,wire/100000+elapsed/10


def cuts(n,periods,drift,law,limits,guaranteed,amount):
    low,high=limits
    d=slack(high-low,n)
    found={}
    for tag in FROZEN:
        edge=tag+drift
        if edge>100 or guaranteed[tag]*64*periods<=amount:
            found[tag]=OFF
            continue
        maximum=mix(law,Q(edge,100))[1]
        z=ceil(maximum*n)+d
        found[tag]=z if z<=high*n else OFF
        check(abs(z)<OFF and z>n*low)
    check(OFF in found.values() or found[75]<found[90])
    return found


def probability(n,limits,moments,h):
    a,b,var=moments
    low,high=limits
    if h>n*high:
        return Q(0),Q(0)
    if h<=n*low:
        return Q(1),Q(1)
    r=max(a*n-(h-1),0)
    s=max(h-b*n,0)
    # Cantelli gives both bounds. Also keep the predeclared exponential certificate.
    left=r*r/(n*var+r*r) if r else Q(0)
    right=(n*var)/(n*var+s*s) if s else Q(1)
    width=slack(high-low,n)
    if r>=width:
        left=max(left,Q(1023,1024))
    if s>=width:
        right=min(right,Q(1,1024))
    check(0<=left<=right<=1)
    return left,right


def robust(pay75,pay90,any_,major):
    # any_ covers either decision, major covers the high threshold. The two
    # events are nested because they are thresholds of the same observed sum.
    lo,hi=any_
    lower,upper=major
    check(lower<=lo and upper<=hi)
    xs={lo,hi,lower,upper}
    vertices=[(x,y) for x,y in product(xs,xs) if lo<=x<=hi and lower<=y<=upper and y<=x]
    return min((x-y)*pay75+y*pay90 for x,y in vertices)


def envelope(table,n,periods,drift,record,limits,bill_,moments):
    power=[]
    for p in POP:
        state=moments[p]
        first=probability(n,limits,state,min(table.values()))
        second=probability(n,limits,state,table[90])
        if table[75]==OFF:
            check(first==second)
        current=max(Q(0),Q(p-drift,100))
        gains=[score(record,tag,current) for tag in (75,90)]
        if table[75]==OFF:
            gains[0]=gains[1]
        # If the 75% test was disabled then both events are literally identical.
        worst=robust(*gains,first,second)
        net=worst-bill_/(64*periods)
        power.append([floor(first[0]),-floor(-first[1]),floor(second[0]),-floor(-second[1]),floor(net)])
    return power


def header(kind,n,k,drop,cuts_):
    check(kind in VERSION and n in N and k in K and drop in DROP)
    return HEADER.pack(VERSION[kind],drop,n,k,cuts_[75],cuts_[90])


def schedule(kind,proof,policy,fees,packet):
    is_binary=(kind=="positive")
    options=proof[kind]
    groups=compact(options)
    limits=options["limits"]
    values=preflight(policy)
    check(len(packet)==(0 if is_binary else 280))
    size=HEADER.size+len(packet)
    clock=Q(fees["tree"])
    histories={}
    moments={p:mix(groups,Q(p,100)) for p in POP}
    digest=sha256()
    for n in N:
        wire,hardware,cost=bill(n,size,clock)
        blocks={}
        for k in K:
            stages={}
            for shift in DROP:
                table=cuts(n,k,shift,groups,limits,values,cost)
                raw=header(kind,n,k,shift,table)+packet
                check(len(raw)==size)
                digest.update(raw)
                cash=[floor(values[tag]-cost/(64*k)) if table[tag]!=OFF else None for tag in FROZEN]
                power=envelope(table,n,k,shift,policy,limits,cost,moments)
                stages[shift]=dict(cuts=list(table.values()),net=cash,power=power)
            blocks[k]=stages
        threshold=slack(limits[1]-limits[0],n)
        needed={tag:64*(1+(cost/(values[tag]*64*64))//1) for tag in FROZEN}
        repeated={name:floor(Q(item["full_history_lower"])) for name,item in options["copied"].items()}
        histories[n]=dict(wire=str(wire),cpu=str(hardware),fee=str(cost),required_periods=needed,
                          penalty=threshold,repeat=repeated,application=blocks)
    return dict(bytes=size,configuration=digest.hexdigest(),prices=histories)


def run():
    stamp=t.start()
    files=identity()
    proof=read("verified")
    check(proof["source"]==files["contrast.json"])
    packet=bytes.fromhex(read("contrast")["packet"])
    record=read("../student_teacher_slope/selection")
    check(read("../student_teacher_slope/verified")["source"]==files["../student_teacher_slope/selection.json"])
    fees=read("../student_teacher_pilot/price")
    output={key:schedule(key,proof,record,fees,packet if key=="calibrated" else b"") for key in VERSION}
    check(files==identity())
    return dict(files=files,history=N,periods=K,drift=DROP,at=POP,policies=FROZEN,off=OFF,grid=R,
                columns=["all_low","all_high","ninety_low","ninety_high","net_lower"],
                records=output),dict(total=t.elapsed(stamp))


if __name__=="__main__":
    result,runtime=run()
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(runtime,sort_keys=True,indent=2),file=out)
    print(json.dumps(result,separators=(",",":"),sort_keys=True))
