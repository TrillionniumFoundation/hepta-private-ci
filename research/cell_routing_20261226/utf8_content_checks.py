"""Cross-check the HIA learner, next-state transitions and inverse-CDF choices."""
from collections import Counter
from hashlib import sha256
from random import Random
from struct import pack
import sys

from massive_panel import body,require
from utf8_content import (IMAGE,Kernel,LETTERS,LIMIT,Prefix,SIZE,STOP,UNIT,
                          encode,frame,oracle,size,train)

# A reachable prefix for each state, including all four exceptional second bytes.
STARTS=([],[194],[225],[241],[224],[237],[240],[244])


def checked(kernel=None):
    counts=Counter()
    transcript=sha256()
    def run(name,first,second,sample=0,pad=0):
        payload=frame(first,second,sample)
        length=size(len(second))
        ref=oracle(first,second,sample)
        counts[name+str(ref[0])]+=1
        if kernel:
            capacity=min(length+pad,1<<17)
            actual=kernel.invoke(payload,capacity,capacity,length)
            require(actual==ref,f"{name} mismatch {counts} {actual[0]} {ref[0]}")
        transcript.update(sha256(payload).digest())
        transcript.update(bytes([ref[0]]) if ref[0] else sha256(ref[1]).digest())
    for s,pre in enumerate(STARTS):
        state=Prefix()
        for x in pre:
            state.append(x)
        require(state.slot()[0]==s,"state")
        for x in [*range(258),1<<32,2**64-1]:
            valid=x in LETTERS[s]
            tail=[]
            if valid:
                q=Prefix()
                for a in [*pre,x]:
                    q.append(a)
                while q.slot()[0]:
                    a=LETTERS[q.slot()[0]][0]
                    tail.append(a)
                    q.append(a)
            word=[*pre,x,*tail,STOP]
            for training in [True,False]:
                if training:
                    run("train",word,[])
                else:
                    run("read",[],word)
    rng=Random(528811)
    def text(n):
        out=[]
        while len(out)<n:
            i=rng.randrange(0x110000)
            if not 0xd800<=i<0xe000:
                out.append(chr(i))
        return "".join(out)
    special=encode(["","\x00","\u007f\u0080\u07ff\u0800\ud7ff\ue000\uffff\U00010000\U0010ffff"])
    for i in range(54):
        first=encode([text(rng.randrange(160)),text(5)])+special
        second=encode([text(90),text(16)])+special
        run("random",first,second,pad=i)
        run("rollout",first,[rng.randrange(UNIT) for _ in range(512)],1,i)
    for first in [[],special,[STOP]*65536,[97]*65535+[STOP]]:
        run("maximum",first,[STOP]*LIMIT)
        run("maximum",first,[0,UNIT-1,UNIT//2]*(LIMIT//3),1)
        model=train(first)
        for slot in model.rows:
            if slot[1]>=0:
                up=model.endpoints(slot)
                require(up[-1]*UNIT<1<<63 and all(b>a for a,b in zip((0,)+up,up)),"cdf")
    for j in ([],special,[97,98,99,STOP]):
        # Force tickets around each first-byte CDF boundary, resetting via STOP.
        cdf=train(j).endpoints((0,31))
        tickets=[]
        for acc in cdf[:-1]:
            cut=(acc*UNIT+cdf[-1]-1)//cdf[-1]
            for x in (cut-1,cut):
                tickets.append(x)
                # Every continuation takes at most three more bytes. Maximum
                # ticket ends an open boundary with STOP for these three tables.
                tickets.extend([UNIT-1]*4)
        run("ties",j,tickets,1)
    for first,second,g in [([],[],0),([],[],1),([1],[],0),([1],[],1),
                           ([224,160],[],0),([],[6],0),([],[241,133,172],0),
                           ([STOP]*65537,[],0),([],[STOP]*3001,0),
                           ([],[0,UNIT],1),([],[2**64-1],1),([],[],2)]:
        run("bounds",first,second,g)
    controls=0
    if kernel:
        sample=frame(special,special,0)
        n=size(len(special))
        for data,d,w in ([(sample[:i],n,n) for i in range(24)]+
                         [(sample[:-1],n,n),(sample+b"x",n,n),(sample,n-1,n),(sample,n,n-1),
                          (sample,0,n),(sample,n,0),(pack("<3Q",65536,0,0),SIZE,SIZE)]):
            require(kernel.invoke(data,d,w)==(1,None),"capacity")
            controls+=1
    return dict(events=dict(counts),capacity=controls,transcript=transcript.hexdigest(),
                image=IMAGE if kernel else None)


if __name__=="__main__":
    sys.stdout.buffer.write(body(checked(Kernel(sys.argv[1]) if len(sys.argv)>1 else None))+b"\n")
