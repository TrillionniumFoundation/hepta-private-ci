"""Byte-level replay of an entire variable-size HIA call, including all buffer boundaries."""
from collections import Counter
from dataclasses import replace
from hashlib import sha256
import json
import math
from pathlib import Path
from random import Random
import sys

from native_entry import WordMachine
from rls_reference import Frame


class RLS(WordMachine):
    image="6b7c4aa4ba36cef74d25e6298536cf1318f0969f4054516b7bb8a09e20e102e9"


def need(ok,what):
    if not ok:
        raise ValueError(what)


def cases():
    f=Frame(1,1,1,0,(1.,),(0.,),(1.,))
    yield f
    yield replace(f,op=2)
    yield replace(f,op=2,inverse=(1.-2.**-20,),weights=(1.,))
    yield replace(f,op=2,inverse=(1.-2.**-21,))
    yield replace(f,op=2,inverse=(.75,),weights=(1.,))
    yield replace(f,op=2,inverse=(2.,))
    yield replace(f,op=2,inverse=(.875,),weights=(1.,))
    yield replace(f,op=2,inverse=(.5,),weights=(-4.,))
    yield replace(f,op=1,inverse=(-.5,),weights=(4.,))
    for x in (0.,-0.,5.e-324,-5.e-324,2.**-1022,-2.**-1022,4.,-4.):
        for op in range(3):
            yield Frame(2,2,op,0,(.125,-0.,0.,.25),(x,-x,-0.,x),(x,-0.))
    for key,bad in (("c",0),("d",0),("c",65),("d",65),("label",1),("op",3),
                    ("d",2**64-1),("label",2**64-1),("op",2**64-1)):
        yield replace(f,**{key:bad})
    yield Frame(1,2,0,1,(1.,),(0.,0.),(1.,))
    for key in ("inverse","weights","x"):
        for x in (math.nan,math.inf,-math.inf,math.nextafter(4.,5.),-4.000001):
            yield replace(f,**{key:(x,)})
    r=Random(528060101)
    for n in range(200):
        d,c=(64,64) if n<3 else (r.randint(1,24),r.randint(1,24))
        op=n%3
        x=tuple(r.uniform(-.5,.5) for _ in range(d))
        p=tuple(.03125 if i==j else 0. for i in range(d) for j in range(d))
        w=tuple(r.uniform(-.125,.125) for _ in range(d*c))
        yield Frame(d,c,op,r.randrange(c) if op else 0,p,w,x)


def run(machine):
    digest=sha256()
    counts=Counter()
    bounds=0
    for i,f in enumerate(cases()):
        code,expected=f.result()
        if machine:
            # Malformed dimensions must be rejected from the header; never allocate by them.
            if not (1<=f.d<=64 and 1<=f.c<=64):
                native,raw=machine.invoke(f.input(),1024,1024)
            else:
                native,raw=machine(f)
            need(native==code and raw==expected,("native output",i,f.d,f.c,code,native))
            if code==0:
                a,b=f.capacities()
                need(machine.invoke(f.input(),a+7,b+13,a)==(code,expected),("extra",i))
        counts[code]+=1
        digest.update(f.input()+bytes([code])+(expected or b""))
    if machine:
        f=Frame(2,3,1,1,(.125,0.,0.,.125),(0.,)*6,(1.,.125))
        a,b=f.capacities()
        src=f.input()
        for n in range(len(src)):
            need(machine.invoke(src[:n],a,b)==(1,None),("short",n))
            bounds+=1
        for n in range(a):
            need(machine.invoke(src,n,b)==(1,None),("output",n))
            bounds+=1
        for n in range(b):
            need(machine.invoke(src,a,n)==(1,None),("scratch",n))
            bounds+=1
        need(machine.invoke(src+b"\0",a,b)==(1,None),"trailing")
        bounds+=1
        base=Frame(64,64,1,0,(4.,)*4096,(4.,)*4096,(4.,)*64)
        for limit in (base,replace(base,op=0),replace(base,op=2)):
            need(machine(limit)==limit.result(),"full bound")
            bounds+=1
    return dict(image=RLS.image,counts=dict(counts),extra=bounds,digest=digest.hexdigest())


if __name__=="__main__":
    print(json.dumps(run(RLS(sys.argv[1]) if len(sys.argv)>1 else None),sort_keys=True))
