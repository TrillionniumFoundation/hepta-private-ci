"""Checks shared by native full-factor BP and native frozen-input SGD."""
from collections import Counter
from dataclasses import replace
from hashlib import sha256
import json
from random import Random
from struct import pack
import sys

from context_reference import Context,differential,reference
from native_entry import WordMachine


class Full(WordMachine):
    image="a01464a34363bbb3eb810e67f61c4f2fdfbec93d7d007190e3a4e91248f76ffa"


class Readout(WordMachine):
    image="7086bfe2453354eb5104634881a3191bede020161a96d9d5c515051d163d7261"


def need(value,case):
    if not value:
        raise ValueError(case)


def frames():
    rng=Random(52833663)
    for _ in range(144):
        v=rng.choice([2,3,4,5,7,8,16,32,64])
        d=rng.choice([1,2,3,4,7,8,13,16])
        w=tuple(rng.uniform(-.25,.25) for _ in range(3*v*d))
        xs=tuple(tuple(rng.randrange(v) for _ in range(3)) for _ in range(rng.randrange(1,16)))
        yield Context(v,d,w,xs,rng.randrange(1,18),(rng.randrange(v),rng.randrange(v)))
    for k in (0.,-0.,5.e-324,2.**-1018,2.**-575,2.**-512,2.**-20,1.):
        yield Context(2,1,(k,-k,1.,-1.,k,-k),((0,1,0),(1,0,1))*3,16,(1,1))
    yield Context(64,16,(0.,)*3072,((63,63,63),),1024,(63,63))
    yield Context(2,1,(0.,)*6,((0,1,1),)*65536,1,(1,0))


def suite(machine=None,freeze=False):
    cases=Counter()
    fingerprint=sha256()
    def oracle(f):
        return reference(f,freeze)
    run=machine or oracle
    def verify(f,want):
        truth=oracle(f)
        need(truth[0]==want,("oracle",cases[want],truth[0],want))
        data=f.input()
        fingerprint.update(pack("<2Q",want,len(data))+data+(truth[1] or b""))
        if machine:
            need(truth==machine(f),("machine",want,cases[want]))
            n,m=f.capacities()
            need(truth==machine.invoke(data,n+7,m+3,n),"extra")
        cases[want]+=1
        return truth
    for i,f in enumerate(frames()):
        truth=verify(f,0)
        at=len(f.lessons)//2
        a=replace(f,lessons=f.lessons[:at],steps=0)
        code,raw=run(a)
        need(code==0,"prefix")
        weights,_=a.parse(raw)
        b=replace(f,lessons=f.lessons[at:],weights=weights)
        need(run(b)==truth,("restart",i))
        final,state=f.parse(truth[1])
        c=replace(f,weights=final,lessons=())
        need(run(c)==truth,"detached generation")
        if freeze:
            j=f.v*f.d
            need(f.weights[:j]==final[:j] and f.weights[2*j:]==final[2*j:],"frozen")
    f=Context(2,1,(.1,)*6,((0,1,0),),1,(1,1))
    for name,k in (("v",1),("v",65),("d",0),("d",17),("steps",1025),
                   ("prompt",(2,0)),("prompt",(0,2)),("prompt",(2**46,0))):
        verify(replace(f,**{name:k}),2)
    for k in ((2,0,0),(0,2,0),(0,0,2),(1234567,0,0)):
        verify(replace(f,lessons=f.lessons+(k,)),2)
    for k in (float("inf"),-float("inf"),float("nan"),-4.1,4.1):
        for i in range(6):
            verify(replace(f,weights=f.weights[:i]+(k,)+f.weights[i+1:]),2)
    verify(replace(f,weights=(4.,)*6),3)
    verify(replace(f,lessons=f.lessons*65537),2)
    verify(Context(64,16,(0.,)*3072,((0,0,0),)*2049),1)
    cuts=0
    if machine:
        data=f.input()
        n,m=f.capacities()
        for cut in range(len(data)):
            need(machine.invoke(data[:cut],n,m)==(1,None),("cut",cut))
            cuts+=1
        for inp,a,b in ((data+b"z",n,m),(data,n-1,m),(data,n,m-1)):
            need(machine.invoke(inp,a,b)==(1,None),"capacity")
            cuts+=1
    return dict(cases=dict(cases),cuts=cuts,split=cases[0],reload=cases[0],
                sha256=fingerprint.hexdigest(),image=machine.image if machine else None)


if __name__=="__main__":
    args=sys.argv[1:]
    need(len(args) in (0,2),"full and readout")
    print(json.dumps(dict(full=suite(Full(args[0]) if args else None),
                          head=suite(Readout(args[1]) if args else None,True),
                          differences=differential()),sort_keys=True))
