"""Decode all submitted packets and verify path moments and every shorter history."""
from bisect import bisect_left
from fractions import Fraction as Q
from hashlib import sha256
import json
from math import ceil,log
from pathlib import Path
import struct
import sys
from ..student_teacher_joint import check as c

HERE=Path(__file__).parent
S=10**79
M=10**18
R=10**12
check=c.check


def unpack(record):
    data=bytes.fromhex(record["packet"])
    check(len(data)==142 and sha256(data).hexdigest()==record["digest"])
    shape=[(data[0]&15)+1,(data[0]>>4)+1]
    check(shape==record["shape"] and min(shape)>=4)
    bits=record["width"]
    check(13<=bits<=16)
    value=int.from_bytes(data[1:],"little")
    axes=[]
    for n in shape:
        axis=[]
        for _ in range(n-1):
            axis.append((value&4095)-1070)
            value>>=12
        check(axis==sorted(set(axis)) and -1070<=axis[0] and axis[-1]<1070)
        axes.append(axis)
    scores=[]
    for _ in range(shape[0]*shape[1]):
        x=value%(1<<bits)
        if x>=1<<(bits-1):
            x-=1<<bits
        check(abs(x)<1<<(bits-1))
        scores.append(x)
        value>>=bits
    check(value==0)
    return axes,scores


def path_laws(rows,axes):
    profiles=[]
    for cuts in axes:
        table=[[0]*(1+len(cuts)) for _ in range(4)]
        for idx,row in enumerate(rows):
            b=bisect_left(cuts,idx-1070)
            for k,w in enumerate(row):
                table[k][b]+=w
        check(all(sum(z)==c.T for z in table))
        profiles.append(table)
    laws=[]
    for i,x in enumerate(profiles[0]):
        for j,y in enumerate(profiles[1]):
            if i==j or (i<2)!=(j<2):
                laws.append((i>=2>j,[a*b for a in x for b in y]))
    check(len(laws)==12 and sum(flag for flag,row in laws)==4)
    return laws


def upward(a,b):
    return (a+b-1)//b


def pair(q):
    return (q*S)//1,ceil(q*S)


def times(x,y):
    return x[0]*y[0]//S,upward(x[1]*y[1],S)


def power(b,t):
    if t<0:
        b,t=1/b,-t
    if not t:
        return S,S
    # Left-to-right binary exponentiation, with decimal interval margins.
    z=pair(b)
    f=z
    for digit in bin(t)[3:]:
        z=times(z,z)
        if digit=="1":
            z=times(z,f)
    return z


def side(laws,scores,base):
    values=[power(base,x) for x in scores]
    gap=2*c.E*(max(v[1] for v in values)-min(v[0] for v in values))
    results=[]
    for group in (False,True):
        best=0
        for label,row in laws:
            if label==group:
                mass=sum(z*v[1] for z,v in zip(row,values,strict=True))
                best=max(best,mass)
        results.append(ceil((Q(best,c.T*c.T)+gap)*M/S))
    return results


def caps(record,table):
    axes,score=unpack(record)
    states=path_laws(table,axes)
    t=record["tilt"]
    check(t in (50,60))
    den=51200<<(record["width"]-13)
    a=1+Q(t,den)
    b=1+Q(100-t,den)
    pinned=record["proof"]
    check(list(map(Q,pinned["bases"]))==[a,b])
    p=side(states,score,a)
    q=side(states,[-z for z in score],b)
    check(p==pinned["plus"] and q==pinned["minus"])
    u=max(Q(p[0],M),Q(p[0]+3*p[1],4*M))
    v=max(Q(q[1],M),Q(q[0]+19*q[1],20*M))
    return a,b,u,v


def frequencies(record,table):
    a,b,u,v=caps(record,table)
    anchor=record["proof"]
    n=anchor["length"]
    check(type(n)==int and 1<=n<32768)
    # Move the integer threshold and the two marginal risks together.
    x,y=(S,S),pair(1/b)
    k=0
    steps={}
    digest=sha256()
    lines=[]
    for t in range(1,n+1):
        h=ceil((log(1024)+t*log(u))/log(a))
        shift=h-k
        if shift not in steps:
            steps[shift]=(times(pair(u),power(a,-shift)),times(pair(v),power(b,shift)))
        rx,ry=steps[shift]
        x,y=times(x,rx),times(y,ry)
        check(1024*x[1]<=S<1024*a*x[0])
        check((20*y[0]>S) if t<n else (20*y[1]<=S))
        errors=[min(R,upward(z[1]*R,S)) for z in (x,y)]
        digest.update(struct.pack("<iqq",h,*errors))
        if t>=n-1:
            lines.append([t,h,*errors])
        k=h
    check(h==anchor["threshold"] and errors==anchor["errors"])
    return dict(verified=n,rows=lines,digest=digest.hexdigest())


def run(raw,packet):
    now=c.tick()
    data=(HERE/"design.json").read_bytes()
    report=json.loads(data)
    check(report["moments"]==M and report["unit"]==R and len(report["records"])==57)
    check(all(sha256((HERE/k).read_bytes()).hexdigest()==v for k,v in report["files"].items()))
    table=c.observations(raw,packet)["integer"]
    entries={}
    for key,record in report["records"].items():
        entries[key]=frequencies(record,table)
    chosen=min(entries,key=lambda k:(entries[k]["verified"],k))
    check(chosen==report["chosen"])
    axes,score=unpack(report["records"][chosen])
    return dict(source=sha256(data).hexdigest(),verified=sum(e["verified"] for e in entries.values()),
                chosen=chosen,axes=axes,range=[min(score),max(score)],results=entries),dict(total=c.clock(now))


if __name__=="__main__":
    answer,elapsed=run(*(Path(v).read_bytes() for v in sys.argv[2:4]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(elapsed,indent=2,sort_keys=True),file=out)
    print(json.dumps(answer,indent=2,sort_keys=True))
