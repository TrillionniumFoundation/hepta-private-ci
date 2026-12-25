"""HIA comparator on the actual serial slot protocol. No source data are archived."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

from charge.stream import trial, ROOT, TASKS
from native import relay_check as gate

BOTTOM=11
STRIDE=1<<BOTTOM
MAX=(1<<19)-1
TOP=MAX//STRIDE
ERR=F(json.loads((ROOT/"restart_bound.json").read_text())["quantized"]["charge_error"])
STEP=F(".05")/(MAX*F(".45"))
FINE=ERR-STEP*F(3,8)
assert STEP<2*ERR<2*STEP and FINE>STEP/8
assert STEP*F(3,4)-2*FINE>F(".0051")*F("1e-5")
assert 2*STEP-2*ERR>F(".0051")*F("1e-5")


def exchange(seq,n):
    # Little endian, independent row packets, exact count known by both ends.
    assert all(0<=q<1<<n for q in seq)
    pack=sum(q<<(n*i) for i,q in enumerate(seq)).to_bytes((n*len(seq)+7)//8,"little")
    raw=int.from_bytes(pack,"little")
    out=[(raw>>(n*i))&((1<<n)-1) for i in range(len(seq))]
    assert out==seq
    return out,len(pack)


def source():
    v=json.loads((gate.ROOT/"relay_verification.json").read_text())
    assert v["source"]==hashlib.sha256((gate.ROOT/"relay.hia").read_bytes()).hexdigest()
    assert all(r["status"]=="proved" for r in v["checks"])
    relay=gate.check_source()
    def above(a,b):
        assert 0<=a<2**32 and 0<=b<2**32
        return relay((a,a,0,0,0,b))
    return above,relay


def protocol(codes,above):
    # Only the two exchanges see the complete words on the producer side.
    heads,n=exchange([q>>BOTTOM for q in codes],8)
    best=0
    for x in heads:
        if above(x,best):
            best=x
    lower=[x*STRIDE for x in heads]
    # U_i+1 < L_best discards a lane, even under the calibrated error.
    # For a unique surviving lane do not ask for any low bits.
    keep=[int(not above(best*STRIDE,lo+STRIDE)) for lo in lower]
    assert sum(keep)>0
    if sum(keep)==1:
        answer=keep.index(1)
        keep=[0]*len(keep)
    else:
        answer=None
    mask,ack=exchange(keep,1)
    lows,size=exchange([x%STRIDE for x,k in zip(codes,mask,strict=True) if k],BOTTOM)
    charged=n+ack+size
    if answer is not None:
        return answer,True,charged,[]
    idx=[i for i,k in enumerate(mask) if k]
    words=[lower[i]+x for i,x in zip(idx,lows,strict=True)]
    top=0
    for i,x in enumerate(words):
        if above(x,words[top]):
            top=i
    certain=all(i==top or above(words[top],w+1) for i,w in enumerate(words))
    return idx[top],certain,charged,idx


def refine(idx,readings,codes,above):
    # Sender recomputes the subcell of its retained log reading. It does
    # not advance time or send the reading. Use the same cell including ties.
    parts=[]
    for k in idx:
        y=(F(float(readings[k]))+F(".025"))*MAX/F(".05")
        q=codes[k]
        assert q-F(1,2)<=y<=q+F(1,2)
        parts.append(min(3,int((y-q+F(1,2))*4)))
    extra,charged=exchange(parts,2)
    fine=[4*codes[k]+v for k,v in zip(idx,extra,strict=True)]
    top=0
    for i,q in enumerate(fine):
        if above(q,fine[top]):
            top=i
    ok=all(i==top or above(fine[top],q+2) for i,q in enumerate(fine))
    return idx[top],ok,charged,sorted(fine)[-1]-sorted(fine)[-2]


def unit(above):
    # Include the seam between suffixes 2047 and 0 and the maximum u19 word.
    vals=[0,1,2,STRIDE-2,STRIDE-1,STRIDE,STRIDE+1,MAX-STRIDE,MAX-1,MAX]
    for i in range(TOP+1):
        assert above(i,i)==False and above(i+1,i) and not above(i,i+1)
    for x in vals:
        for y in vals:
            for z in (0,1,STRIDE-1,STRIDE,MAX):
                best,ok,_,_=protocol([x,y,z],above)
                v=sorted([x,y,z])
                assert [x,y,z][best]==v[2] and ok==(v[2]>=v[1]+2)


def evaluate(name,idle,raw,alpha,ref,above,relay):
    assert 0<alpha<.0051 and STEP>F(".0051")*F("1e-5")
    n,c=raw.shape[:2]
    traffic=extra=returned=abstain=more=uncertain=0
    refined_gaps=[]
    gap=MAX
    for i in range(n):
        codes=[int(q) for q in raw[i,:,8]]
        j,ok,cost,idx=protocol(codes,above)
        m=len(idx)
        ranked=sorted(codes)
        diff=ranked[-1]-ranked[-2]
        assert j==ref[i] and diff>0 and ok==(diff>=2)
        gap=min(gap,diff)
        # Distinguish oracle comparison on known samples from accepted writes.
        assert (raw[i,:,9]==-.5).tolist()==[k==j for k in range(c)]
        for k,pair in enumerate(raw[i,:,13:15]):
            a,b=[int(abs(q)>.0145) for q in pair]
            assert relay((a,b,0,0,0,0))==(k==j)
        uncertain+=int(not ok)
        if m:
            ack,bytes_back=exchange([int(not ok)],1)
            more+=bytes_back
            if ack[0]:
                k,ok,additional,margin=refine(idx,raw[i,:,7],codes,above)
                more+=additional
                assert k==j
                refined_gaps.append(margin)
        abstain+=int(not ok)
        traffic+=cost
        returned+=int(m>0)
        extra+=m
    return dict(task=name,idle=idle,n=n,classes=c,raw_bytes=n*((19*c+7)//8),
                progressive_bytes=traffic,requested_rows=returned,suffixes=extra,
                minimum_code_gap=gap,uncertain_19=uncertain,refined_gaps=refined_gaps,
                guarded_bytes=traffic+more,abstain=abstain,accepted=n-abstain,
                mismatched=0,pairs=n*c)


def check(rows):
    assert [(r["idle"],r["task"]) for r in rows]==[(d,t) for d in (0,32) for t in TASKS]
    for r in rows:
        assert r["mismatched"]==0 and r["n"]==r["accepted"]+r["abstain"]
        assert 0<=r["requested_rows"]<=r["n"] and r["pairs"]==r["n"]*r["classes"]
        assert r["minimum_code_gap"]>=1
        assert (r["minimum_code_gap"]==1)==(r["uncertain_19"]>0)
        assert len(r["refined_gaps"])==r["uncertain_19"]
        assert r["abstain"]==sum(k<3 for k in r["refined_gaps"])
        assert r["guarded_bytes"]>=r["progressive_bytes"]+r["requested_rows"]+r["uncertain_19"]
        initial=r["n"]*(r["classes"]+(r["classes"]+7)//8)
        assert 11*r["suffixes"]<=8*(r["progressive_bytes"]-initial)<=11*r["suffixes"]+7*r["requested_rows"]


if __name__=="__main__":
    assert __debug__
    path=ROOT/"integer.json"
    compare,relay=source()
    unit(compare)
    if len(sys.argv)>1:
        rows=[]
        with tempfile.TemporaryDirectory() as temp:
            exe=Path(temp)/"stream"
            subprocess.run(["g++","-std=c++17","-O3","-ffp-contract=off",ROOT/"stream.cpp","-o",exe],check=True)
            for idle in (0,32):
                for name in TASKS:
                    def observe(raw,a,ref):
                        rows.append(evaluate(name,idle,raw,a,ref,compare,relay))
                    trial(sys.argv[1],exe,name,idle,observe)
                    print(rows[-1],flush=True)
        check(rows)
        if "--write" in sys.argv:
            path.write_text(json.dumps(rows,indent=2)+"\n")
        assert rows==json.loads(path.read_text())
    check(json.loads(path.read_text()))
    print("Checked HIA source, suffix decisions and traffic.")
