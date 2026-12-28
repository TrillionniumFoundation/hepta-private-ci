"""Independent scalar order and word-for-word checks for the native prefix update."""
from collections import Counter
from hashlib import sha256
import math
from random import Random
from struct import pack
import sys

from byte_mix import INITIAL
from massive_panel import body,require
from native_entry import WordMachine


class Machine(WordMachine):
    image="10a1647a987274e8e11ed679f7feb1fd02815768ab6a4ee69cd524ab0347352c"


def encode(weights,rows):
    return pack("<Q3d",len(rows),*weights)+b"".join(pack("<3d",*row) for row in rows)


def valid(value,low):
    return low<=value<=1. and math.copysign(1.,value)>0


def scalar(weights,rows):
    a,b,c=weights
    if (not 1<=len(rows)<=1024 or not all(valid(w,0.) for w in weights)
            or abs((a+b)+c-1.)>2.**-48):
        return 2,None
    out=bytearray()
    for u,z,h in rows:
        if not all(valid(p,2.**-16) for p in (u,z,h)):
            return 2,None
        first=a*u
        second=b*z
        third=c*h
        total=(first+second)+third
        a=first/total
        b=second/total
        c=third/total
        out.extend(pack("<4d",total,a,b,c))
    return 0,bytes(out)


def checks(machine):
    g=Random(528227)
    rows=[(1.,2.**-16,.5),(2.**-16,1.,1.)]
    cases=[(INITIAL,rows),(INITIAL,[]),(INITIAL,[rows[0]]*1025),
           (INITIAL,[rows[0]]*512+[rows[1]]*512)]
    for j in range(3):
        for x in (0.,-0.,1.,-1.,5.e-324,2.**-16,math.nextafter(2.**-16,0.),
                  math.nextafter(1.,2.),math.nan,math.inf,-math.inf):
            p=list(rows[1])
            p[j]=x
            cases.append((INITIAL,rows+[tuple(p)]))
            w=list(INITIAL)
            w[j]=x
            cases.append((w,rows))
    for delta in (-2.**-47,-2.**-48,2.**-48,2.**-47):
        cases.append(((.25,.25,.5+delta),rows))
    for w in ((1.,0.,5.e-324),(0.,1.,0.),(2.**-1022,0.,1.)):
        cases.append((w,rows))
    for _ in range(240):
        probs=[tuple(g.uniform(2.**-16,1.) for _ in range(3)) for _ in range(g.randint(1,64))]
        cases.append((INITIAL,probs))
    counts=Counter()
    check=sha256()
    for i,(weights,parts) in enumerate(cases):
        code,expected=scalar(weights,parts)
        data=encode(weights,parts)
        check.update(data+bytes([code])+(expected or b""))
        counts[str(code)]+=1
        if machine is None:
            continue
        size=32*len(parts)
        actual=machine.invoke(data,size,size)
        require(actual==(code,expected),f"numerical case {i}")
        if code==0:
            require(machine.invoke(data,size+7,size+3,size)==actual,"extra space")
    bounds=0
    if machine is not None:
        data=encode(INITIAL,rows)
        n=32*len(rows)
        for k in range(len(data)):
            require(machine.invoke(data[:k],n,n)==(1,None),"input truncation")
            bounds+=1
        for k in range(n):
            require(machine.invoke(data,k,n)==(1,None),"output truncation")
            require(machine.invoke(data,n,k)==(1,None),"scratch truncation")
            bounds+=2
        require(machine.invoke(data+b"x",n,n)==(1,None),"trailing")
        require(machine.invoke(pack("<Q",2**64-1)+data[8:],n,n)==(2,None),"bad count")
        bounds+=2
    return dict(counts=counts,bounds=bounds,digest=check.hexdigest(),image=Machine.image if machine else None)


if __name__=="__main__":
    machine=Machine(sys.argv[1]) if len(sys.argv)>1 else None
    sys.stdout.buffer.write(body(checks(machine))+b"\n")
