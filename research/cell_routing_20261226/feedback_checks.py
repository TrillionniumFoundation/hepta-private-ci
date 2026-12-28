"""Independent integer replay and boundary tests, with the actual archived Rust answers."""
from hashlib import sha256
import json
from pathlib import Path
import random
from struct import pack
import sys

from feedback_readout import Q,S,RAW,STRICT,Readout,artifact,capacity,readback,reference,wire

INPUT="b0d73c8ec9b76ff818e40e005ddb562fe46fcdae2bec6d4cd0b4ba204547bf6a"


def need(ok,detail):
    if not ok:
        raise ValueError(detail)


def audit(image,source):
    op=Readout(image)
    count=[0]*4
    outputs=sha256()

    def compare(data,h,k,rc=None,limits=None):
        n,m=capacity(h,k)
        a,b=limits or (n,m)
        expected=reference(data,a,b)
        v,raw=op.invoke(data,a,b,expected=n)
        need((v,raw)==expected and (rc is None or v==rc),"integer comparison")
        count[v]+=1
        if raw is not None:
            outputs.update(raw)
            return readback(raw,k)

    prior=Path(source).read_bytes()
    need(sha256(prior).hexdigest()==INPUT,"source readback")
    cases=[]
    for row in json.loads(prior)["rust"]:
        model,state=bytes.fromhex(row["model"]),row["state"]
        h,k=int.from_bytes(model[12:14],"little"),4
        answer=compare(wire(model,state,RAW),h,k,0)
        need(all(row[a]==answer[a] for a in ("words","logits","drive","bits")),"Rust answer")
        accepted=not row["diagnostic_rejection"]
        need(answer["eligible"]==accepted,"numeric admissibility")
        strict=compare(wire(model,state),h,k,0 if accepted else 3)
        need(strict==(answer if accepted else None),"strict call")
        cases.append(dict(label=row["label"],answer=answer,admissible=accepted))
    need(len(cases)==8 and sum(z["admissible"] for z in cases)==6,"readouts")
    rng=random.Random(5282828)
    distribution=[0,0]
    for i in range(160):
        h,k=(1024,32) if i in (0,1) else (rng.randrange(1,66),rng.randrange(4,33))
        n=9*h+(h+1)*k
        if i==0:
            words=[-32768]*n
            x=[0]*8
        elif i==1:
            words=[32767]*(9*h)+[0]*((h+1)*k)
            x=[Q]*8
        else:
            high=32768 if i%2 else 64
            words=[rng.randrange(-high,high) for _ in range(n)]
            x=[rng.randrange(Q+1) for _ in range(8)]
        model=artifact(h,k,words)
        a=compare(wire(model,x,RAW),h,k,0)
        if i==0:
            need(a["gain"]==[1<<43]*4 and max(a["logits"])<-(1<<37),"extreme")
        if i==1:
            need(a["bits"]==2**32-1,"32 bits")
        distribution[a["eligible"]]+=1
        b=compare(wire(model,x),h,k,0 if a["eligible"] else 3)
        need(b==(a if a["eligible"] else None),"gain")
    center=[Q//2]*8
    # Expose derived hidden activation in each selected logit.
    weights=[1]+[0]*8+[S,0,0,0]+[0]*4
    x2=artifact(1,4,weights)
    for delta,expect in [(-2049,-1),(-2048,0),(-2047,0),(2047,0),(2048,1),(2049,1)]:
        a=compare(wire(x2,[Q//2+delta*S//2]+center[1:]),1,4,0)
        need(a["logits"][0]==S*expect,"signed hidden tie")
    for delta,expect in [(-1025,-1),(-1024,0),(-1023,0),(1023,0),(1024,1),(1025,1)]:
        a=compare(wire(x2,[Q//2+delta]+center[1:]),1,4,0)
        need(a["words"][0]==expect,"state ties")
    # G and J are separate gates. A large gain can still fit the noise budget.
    for first,last,reason in [(8193,2048,"gain"),(0,8193,"noise"),(4096,4096,"equal")]:
        model=artifact(1,4,[first]+[0]*8+[last]+[0]*7)
        a=compare(wire(model,center,RAW),1,4,0)
        need((max(a["gain"])>Q)==(reason=="gain") and
             (max(a["noise"])>2*Q)==(reason=="noise"),reason)
        compare(wire(model,center),1,4,0 if reason=="equal" else 3)
    frame=wire(x2,center)
    n,m=capacity(1,4)
    for l in range(len(frame)):
        compare(frame[:l],1,4,1)
    compare(frame+b"x",1,4,1)
    for i in range(n):
        compare(frame,1,4,1,(i,m))
    for j in range(m):
        compare(frame,1,4,1,(n,j))
    compare(frame,1,4,0,(n+16,m+8))
    for offset,v in [(0,b"BADTAG01"),(72,b"BADMAGIC"),(80,pack("<H",0)),(82,pack("<H",7)),
                     (84,pack("<H",0)),(84,pack("<H",1025)),(86,pack("<H",3)),
                     (86,pack("<H",33)),(88,pack("<I",4097)),(92,pack("<I",0))]:
        compare(frame[:offset]+v+frame[offset+len(v):],1,4,1 if offset==92 else 2)
    for j in range(8):
        for high in (Q+1,2**64-1):
            bad=center.copy()
            bad[j]=high
            compare(wire(x2,bad),1,4,2)
    return dict(image=op.image,source=INPUT,rust=cases,code_counts=count,
                extra_models=160,rejected_accepted=distribution,output_digest=outputs.hexdigest())


if __name__=="__main__":
    print(json.dumps(audit(*sys.argv[1:]),sort_keys=True,separators=(",",":")))
