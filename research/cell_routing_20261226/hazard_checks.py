"""Exact binary64 replay of compact HIA input, including class/width combinations."""
from hashlib import sha256
from random import Random
from struct import pack
import sys

from hazard_replay import frame
from massive_panel import body,require
from native_entry import WordMachine


class Machine(WordMachine):
    image="0617013249b8517dc4524bc0483910ec5f6a67c85c1a10a8f07548649b9eae29"


def decode(rows):
    t=s=b=0
    for token in rows:
        stop=int(token==0)
        yield min(t//4,15),min(s//4,15),b,stop
        if stop:
            t=s=b=0
        else:
            b=token%4
            t+=1
            s+=token//4


def ref(first,second):
    for stream,limit in ((first,65536),(second,4000)):
        if len(stream)>limit or (stream and stream[-1]!=0):
            return 2,None
        if any(x and (x>19 or x<5 or x%4==0) for x in stream):
            return 2,None
    bins=[[[0,0] for _ in range(4)] for _ in range(32)]
    for i,j,c,end in decode(first):
        for index in (i,16+j):
            stats=bins[index][c]
            stats[0]+=1
            stats[1]+=end
    out=bytearray()
    head=[]
    for block in bins:
        trials,ends=[sum(v) for v in zip(*block)]
        parent=(ends+1.)/(trials+24.)
        head.append([(e+16.*parent)/(b+16.) for b,e in block])
        for pair in block:
            out.extend(pack("<QQ",*pair))
    for row in head:
        out.extend(pack("<4d",*row))
    initial=(.25,.375,.375)
    w=initial
    for i,j,c,end in decode(second):
        h=(1/24,head[i][c],head[16+j][c])
        likelihood=h if end else [1.-x for x in h]
        a,b,d=[u*v for u,v in zip(w,likelihood,strict=True)]
        p=(a+b)+d
        w=(a/p,b/p,d/p)
        out.extend(pack("<4d",p,*w))
        if end:
            w=initial
    return 0,bytes(out)


def checks(machine=None):
    rng=Random(528428)
    alphabet=[4*i+c for i in range(1,5) for c in range(1,4)]
    def stream(count):
        return [rng.choice([0,0,*alphabet]) for _ in range(count-1)]+[0] if count else []
    cases=[([],[]),([0],[0]),([],[0]*4000),([0]*65536,[7,0]),([19]*65535+[0],[5]*3999+[0]),
           (alphabet+[0],alphabet[::-1]+[0]),([7,0],[0,7,0]),([0]*65537,[]),([],[0]*4001)]
    for bad in (1,2,3,4,8,12,16,20,21,255,1<<60,2**64-1):
        cases.extend([([0,bad,0],[0]),([7,0],[0,15,bad,0])])
    for x in alphabet:
        cases.extend([([0,x],[0]),([0],[19,0,x])])
    for _ in range(180):
        cases.append((stream(rng.randrange(480)),stream(rng.randrange(150))))
    check=sha256()
    stats=dict(valid=0,rejected=0,shape=0,events=0)
    for n,(a,b) in enumerate(cases):
        data=frame(a,b)
        expected=ref(a,b)
        size=3072+min(len(b),4000)*32
        if machine is not None:
            answer=machine.invoke(data,min(1<<17,size+7),min(1<<17,size+11),expected=size)
            if answer!=expected:
                j=next((i for i,(x,y) in enumerate(zip(answer[1] or b"",expected[1] or b"")) if x!=y),-1)
                raise ValueError(("mismatch",n,answer[0],expected[0],j))
        check.update(data+bytes([expected[0]])+(expected[1] or b""))
        stats["valid" if expected[0]==0 else "rejected"]+=1
        if expected[0]==0:
            stats["events"]+=len(b)
    size=3072+32*3
    raw=frame([0,7,0],[7,6,0])
    errors=[(raw[:i],size,size,1) for i in range(len(raw))]
    errors.extend([(raw+b"\0",size,size,1),(raw,size-1,size,1),(raw,size,size-1,1),
                   (raw,0,0,1),(pack("<2Q",2**64-1,0),size,size,2),
                   (pack("<2Q",0,2**64-1),size,size,2)])
    for data,out,work,rc in errors:
        if machine is not None:
            require(machine.invoke(data,out,work)==(rc,None),"invalid frame")
        check.update(pack("<QQQ",out,work,rc)+data)
        stats["shape"]+=1
    return dict(cases=stats,sha256=check.hexdigest())


if __name__=="__main__":
    machine=Machine(sys.argv[1]) if len(sys.argv)>1 else None
    sys.stdout.buffer.write(body(checks(machine))+b"\n")
