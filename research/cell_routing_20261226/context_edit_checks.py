"""Test the native column solver, independent squared loss, and its decoder."""
from dataclasses import replace
from hashlib import sha256
from math import fsum,inf,nan
from pathlib import Path
from struct import pack
import sys

from context_checks import Full,frames,need
from context_edit import Edit,Editor,RIDGE,loss,reference
from context_reference import Context
from massive_panel import body


def check_sweep(f,trace):
    # Re-evaluate the quadratic from the actual weights, without a residual cache.
    before=loss(f,f.weights)
    peak=0.
    for w,num,den,delta in trace:
        after=loss(f,w)
        reduction=fsum(x*(n-.5*x*d) for n,d,x in zip(num,den,delta,strict=True))
        worst=RIDGE*fsum(x*x for x in delta)
        need(after<=before-worst+1e-10*(1+before),"loss increased")
        err=abs((before-after)-reduction)/(1+before)
        peak=max(peak,err)
        need(err<1e-10,"loss identity")
        before=after
    return peak


def run(edit,bp):
    stream=sha256()
    peak=0.
    blocks=0
    clips=0
    good=0
    rejects=0
    guards=0
    for i,x in enumerate(frames()):
        f=Edit(x.v,x.d,x.weights,x.lessons,x.steps,x.prompt)
        trace=[]
        expected=reference(f,trace)
        need(expected[0]==0 and len(trace)==3*f.d,"sweep")
        actual=edit(f)
        need(actual==expected,("edit",i))
        out,temp=f.capacities()
        need(edit.invoke(f.input(),out+5,temp+3,out)==expected,("extra space",i))
        w,t=f.parse(actual[1])
        held=Context(f.v,f.d,w,(),f.steps,f.prompt)
        need(bp(held)==actual and edit(replace(f,weights=w,lessons=()))==actual,"decoder")
        stream.update(f.input()+actual[1])
        good+=1
        blocks+=len(trace)
        clips+=sum(abs(value)==4. for value in w)
        peak=max(peak,check_sweep(f,trace))
    f=Edit(2,1,(.1,)*6,((1,0,1),),5,(1,0))
    # Force real clipping with repeating evidence. Recompute the predicted
    # descent using the actual movement, not the unconstrained quotient.
    hot=replace(f,weights=(0.,0.,0.,.1,1.,0.),lessons=((1,0,1),)*48)
    trace=[]
    expected=reference(hot,trace)
    w,_=hot.parse(expected[1])
    need(w[1]==4. and edit(hot)==expected,"clip")
    clips+=1
    peak=max(peak,check_sweep(hot,trace))
    blocks+=len(trace)
    stream.update(hot.input()+expected[1])
    bads=[replace(f,**{name:value}) for name,value in (
        ("v",1),("v",65),("d",0),("d",17),("steps",1025),("prompt",(2,1)),
        ("prompt",(0,2)),("prompt",(2**40,0)),("lessons",f.lessons*65537))]
    for lesson in ((2,0,1),(0,2,1),(1,0,2),(2**40,0,0)):
        bads.append(replace(f,lessons=f.lessons+(lesson,)))
    for index in range(6):
        for z in (-4.1,4.1,inf,-inf,nan):
            bads.append(replace(f,weights=f.weights[:index]+(z,)+f.weights[index+1:]))
    for b in bads:
        need(reference(b)==(2,None) and edit.invoke(b.input(),256,512)==(2,None),"domain")
        rejects+=1
    budget=Edit(64,16,(1.,)*3072,((1,1,1),)*2049)
    need(reference(budget)==(1,None) and edit(budget)==(1,None),"budget")
    data=f.input()
    out,temp=f.capacities()
    for n in range(len(data)):
        need(edit.invoke(data[:n],out,temp)==(1,None),"truncated")
        guards+=1
    for b,n,m in ((data,out-1,temp),(data,out,temp-1),(data+b"0",out,temp)):
        need(edit.invoke(b,n,m)==(1,None),"capacity")
        guards+=1
    return dict(checked=good+1,blocks=blocks,clipping=clips,descent_relative_error=peak,
                invalid=rejects,shape=guards+1,stream=stream.hexdigest())


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(Editor(Path(sys.argv[1])),Full(Path(sys.argv[2]))))+b"\n")
