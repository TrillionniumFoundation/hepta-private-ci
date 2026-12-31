"""Independent finite-domain controller checks and a replay of the two projected bit planes."""
from pathlib import Path
from collections import Counter
from itertools import product
from fractions import Fraction
import json
import numpy as np
from equation_fields import D,E,JOINT,Field,sha,from_layers,from_tape,tables,logic,CONTROLLER,UNITS
from equation_cell import STATES

REPORT={
    "05":"87c7ef2cf177ba04e289285d8d043b407f256f64018a0fd536d1dfc5b015744f",
    "10":"a8977087d325a7b8301c6cc7a987a93e7d90d692b9291676a747044371deef67",
}

def projected(work,key):
    raw=(JOINT/("PROJECT_"+key+".json")).read_bytes()
    if sha(raw)!=REPORT[key]:raise ValueError("unbound readback report")
    report=json.loads(raw)
    raw=(work/"joint"/("read"+key+".u8")).read_bytes()
    digest=sha(raw)
    assert digest==report["expected"]==report["target"] and len(raw)==report["bits"]
    layout=logic.Layout(key)
    layers=np.frombuffer(raw,"u1").reshape(layout.L,layout.W,28)
    c,u=from_layers(layers)
    row_order=logic.order(layout)
    tape=layers.reshape(-1,28)[row_order]
    assert all(np.array_equal(x,y) for x,y in zip((c,u),from_tape(tape),strict=True))
    assert all(np.array_equal(x,y) for x,y in zip((c,u),tables(),strict=True))
    return c,u,dict(image=digest,refs=REPORT[key],logical=sha(tape.tobytes()),tier=report["tier"],
                    projection_min=report["min_score"],controller=sha(c.tobytes()),units=sha(u.tobytes()))

def value(op,x,y):
    return (lambda:x+y,lambda:x-y,lambda:x*y,lambda:x/y)[op]()

def unit(op,x,y):
    if op<2:
        if x!=y:return 2,None,None
        z=x
    elif op==2:z=tuple(a+b for a,b in zip(x,y,strict=True))
    else:z=tuple(a-b for a,b in zip(x,y,strict=True))
    if max(map(abs,z))>8:return 3,None,None
    return 0,op,z

def reference_state(op,known,same,zero,conflict):
    if conflict or not zero<=known:return "conflict"
    if len(known)>=2 and op<2 and not same:return "unit_mismatch"
    if op==3 and 1 in zero:return "undefined"
    if len(known)==3:return "check"
    if len(known)<2:return "waiting"
    missing=({0,1,2}-known).pop()
    # Multiplication cannot identify a missing factor if the other one is zero.
    if op==2 and missing!=2 and zero&{0,1}:return "undefined"
    # Solving for a divisor requires both dividend and quotient to be non-zero.
    if op==3 and missing==1 and (0 in zero or 2 in zero):return "undefined"
    return "produce"

def audit(field,machine):
    statuses=Counter()
    probes=0
    for key in range(4096):
        relation=key%16
        op=relation%4
        known={i for i in range(3) if key&(16<<i)}
        zero={i for i in range(3) if key&(256<<i)}
        same=bool(key&128)
        state,command,a,b,dst=field.control(key)
        answer=reference_state(op,known,same,zero,key>=2048)
        assert STATES[state]==answer,(key,answer,field.control(key))
        statuses[answer]+=1
        if state==2:assert (command,a,b,dst)==(op,0,1,2)
        elif state==1:
            assert {a,b}==known and {a,b,dst}=={0,1,2}
            for x,y in ((3,-5),(-7,11),(13,17)):
                v={a:Fraction(0 if a in zero else x),b:Fraction(0 if b in zero else y)}
                v[dst]=value(command,v[a],v[b])
                assert value(op,v[0],v[1])==v[2]
                probes+=1
        else:assert (command,a,b,dst)==(0,0,0,0)
    counts=Counter()
    for axis,op,i,j in product(range(6),range(4),range(-8,9),range(-8,9)):
        def one(x):return (0,)*axis+(x,)+(0,)*(5-axis)
        x,y=one(i),one(j)
        ref=unit(op,x,y)
        assert ref==field.unit(op,x,y)==machine.gate(op,x,y)
        counts[("accepted","invalid","unit_mismatch","exponent_overflow")[ref[0]]]+=1
    return dict(words=statuses,exact_substitutions=probes,units=counts)

def corruption():
    c,u=tables()
    trials=[]
    for noisy in (c[:,:27],c.copy().astype("i1"),c[::-1],c[:,::-1]):
        trials.append((noisy,u))
    for noisy in (u[:,:16],u.copy().astype("f4"),u[::-1],u[:,:,:,::-1]):
        trials.append((c,noisy))
    for col in range(28):
        noisy=c.copy()
        noisy[0,col]^=1
        trials.append((noisy,u))
    for col in range(8):
        noisy=u.copy()
        noisy[0,8,8,col]^=1
        trials.append((c,noisy))
    for a,b in trials:
        try:Field(a,b)
        except ValueError:continue
        raise AssertionError("accepted corrupted field")
    a,b=c.copy(),u.copy()
    f=Field(a,b)
    a[:]=0
    b[:]=0
    assert f.controls==Field(c,u).controls and f.exponents==Field(c,u).exponents
    return dict(rejected=len(trials),isolated=True)
