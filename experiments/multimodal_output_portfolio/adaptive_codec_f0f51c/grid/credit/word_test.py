"""Independent integer oracle, exact rational enclosures and full train/dev replay."""

import argparse
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path
import struct
import time

import numpy as np

import credit_lock as lock
import exposures
import fit_words
import holdout as h
import interval_words as iw
import marginal
import native_word
import receiver

SEED=751151


def oracle(blob):
    u=struct.unpack("<324I",blob)
    if max(u)>2**28:
        return 65535,None
    v=[x-2**27 for x in u]
    x=v[:64]
    limits=[]
    for i in range(4):
        start=64+65*i
        w=v[start:start+64]
        b=v[start+64]
        s=sum(p*q for p,q in zip(x,w,strict=True))+(b<<22)
        d=sum(map(abs,x))+sum(map(abs,w))+32+2**22+2**17
        y=2*s-d,2*s+d
        if max(map(abs,y))>=2**63:
            raise ArithmeticError("range")
        limits.append(y)
    winners=[j for j,t in enumerate(limits)
             if all(i==j or t[0]>a[1] for i,a in enumerate(limits))]
    return (winners+[4])[0],limits


def exact(blob,x,w,b):
    want,limits=oracle(blob)
    f=Fraction.from_float
    value=[]
    for j,(a,z) in enumerate(limits):
        score=f(b[j])+sum(f(float(r))*f(float(s)) for r,s in zip(x,w[j],strict=True))
        if not a<=score*2**45<=z:
            raise ArithmeticError("interval")
        value.append(score)
    if want!=4 and value[want]<=max(t for j,t in enumerate(value) if j!=want):
        raise ArithmeticError("exact rank")


def generated(gate):
    gen=np.random.default_rng(SEED)
    counts=Counter()
    other=Counter()
    z=np.zeros(64)
    val=iw.pack(z)+iw.pack(np.zeros((4,65)))
    for raw in (b"",val[:-1],val+b"x",bytearray(val)):
        try:
            gate.admit(raw)
        except ValueError:
            other["host_reject"]+=1
        else:
            raise ArithmeticError("shape")
    for i in range(324):
        for k in [2**28+1,2**32-1]:
            blob=val[:4*i]+struct.pack("<I",k)+val[4*i+4:]
            if gate.pick(blob,len(blob))!=65535:
                raise ArithmeticError(("bounds",i))
            try:
                gate.admit(blob)
            except ValueError:
                other["word_reject"]+=1
            else:
                raise ArithmeticError("malformed")
    for i in range(1536):
        x=gen.uniform(-32,32,64)
        w=gen.uniform(-32,32,(4,64))
        b=gen.uniform(-32,32,4)
        if i%6==0:
            x=np.sign(x)*32
            w=np.stack([x,-x,-x,-x])
            w=np.roll(w,(i//6)%4,0)
            b=np.sign(b)*32
        elif i%6==1:
            w[:]=w[0]
            b[:]=b[0]
            b[i%4]=np.nextafter(b[0],0)
        elif i%6==2:
            x=(gen.integers(-1024,1024,64)+.5)*2.**-22
            w[:]=(np.rint(w)+.5)*2.**-22
            b[:]=(np.rint(b)+.5)*2.**-22
        elif i%6==3:
            x[:]=0
            w[:]=0
            b[:]=0
            b[(i//6)%4]=((i//6)%5)*2.**-22
        elif i%6==4:
            x[:]=32
            w[:]=-32
            b[:]=-32
            b[(i//6)%4]+=1
        blob=iw.pack(x)+iw.pack(np.column_stack((w,b)))
        act=gate.admit(blob)
        if act!=oracle(blob)[0] or (act!=4 and (w@x+b).argmax()!=act):
            raise ArithmeticError(("oracle",i))
        counts[act]+=1
        if i<240:
            exact(blob,x,w,b)
            other["rational"]+=1
        if i%6==1:
            ident=iw.Words(gate,{"text.weight":np.vstack((w,w)),"text.bias":np.tile(b,2)})
            want=(x[None,:]@ident.w.T+ident.b)[0,:4].argmax()
            if ident.choose(x,0)!=want or ident.undecided!=1:
                raise ArithmeticError("fallback")
            other["fallback"]+=1
    control=iw.Words(gate,{"text.weight":np.zeros((8,64)),"text.bias":np.arange(8.)})
    if control.choose(z+33,0)!=3 or control.range_miss!=1:
        raise ArithmeticError("range")
    for x,q in [(z,np.int64(0)),(z,False),(z,-1),(z,2),(z.astype("f"),1),
                (z[:63],1),(z+np.nan,0),(z+np.inf,1)]:
        try:
            control.choose(x,q)
        except ValueError:
            other["invalid_input"]+=1
        else:
            raise ArithmeticError("unchecked host input")
    if set(counts)!=set(range(5)):
        raise ArithmeticError("unreached branch")
    return dict(outputs={str(k):v for k,v in counts.items()},**other)


def run(home,old,assets,out,binary,token):
    t=time.perf_counter()
    c=time.process_time()
    selection=lock.selected(home,old,out,token)
    gate=native_word.Gate(binary)
    stress=generated(gate)
    groups={}
    totals=Counter()
    for slot in exposures.SLOTS:
        for stage in ("train","dev"):
            data,meta=exposures.load(home,old,out,slot,stage)
            result={}
            for label,review in selection["reviews"][slot]["rows"].items():
                if "model" not in review:
                    continue
                f=lock.verify_model(home,assets,out,slot,label,review["model"])
                model=receiver.load(f,review["model"])
                head=iw.Words(gate,model)
                words=head.batch(data["features"],data["request"]%2)
                expected=marginal.answer(data,model)
                if not np.array_equal(expected,words):
                    raise ArithmeticError("different words")
                result[label]=head.counts()
                if sum(result[label].values())!=len(words):
                    raise ArithmeticError("lost sample")
                totals.update(result[label])
            groups[slot+"-"+stage]=dict(states=meta["archive"],models=result)
    if selection!=lock.selected(home,old,out,token):
        raise ValueError("selection drift")
    sources=[__file__,iw.__file__,native_word.__file__,native_word.LOCK]
    print(json.dumps(dict(
        lock=token,stress=stress,groups=groups,counts=totals,seed=SEED,
        source={Path(p).name:h.rg.sha(Path(p)) for p in sources},
        elapsed=time.perf_counter()-t,cpu=time.process_time()-c,
    ),sort_keys=True))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for key in ("home","old","assets","out","binary"):
        parser.add_argument(key,type=Path)
    parser.add_argument("token")
    run(**vars(parser.parse_args()))
