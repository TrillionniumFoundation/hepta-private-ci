"""Check the full next-byte CDF using counterfactual branches of the prior native scorer."""
from collections import Counter
from hashlib import sha256
from itertools import accumulate
from pathlib import Path
from random import Random
from struct import pack,unpack_from,iter_unpack
import sys
import numpy as np

from massive_panel import body,require
from utf8_content import Prefix,LETTERS,STOP
from utf8_sample import Sampler,frame,TAG,PIN,PREFIX,STRIDE
from utf8_fused import Fused,frame as score,PIN as PREV

ROW="<4d5Q4d"


def complete(prefix):
    value=bytearray(prefix)
    p=Prefix()
    for x in value:
        p.append(x)
    while p.slot()[0]:
        x=LETTERS[p.slot()[0]][0]
        value.append(x)
        p.append(x)
    return value.decode()


def choices(prefix,left):
    p=Prefix()
    for x in prefix:
        p.append(x)
    return [x for x in LETTERS[p.slot()[0]] if x!=STOP
            and len(complete(prefix+bytes([x])).encode())<=len(prefix)+left]


def projected(out):
    return b"".join(out[i:i+64] for i in range(0,len(out),STRIDE))


def branch_check(oracle,groups,net,mode,words,span,out,support=None):
    """Ask the scorer to commit every possible next symbol to its own fresh state."""
    probes=[]
    offsets=[]
    spans=[]
    n=0
    for i,(w,row) in enumerate(zip(words,iter_unpack(ROW,out),strict=True)):
        before=i%span
        if before==0:
            prefix=bytearray()
        if w>=TAG:
            candidates=choices(prefix,span-before)
            if support is not None:
                dec=Prefix()
                for y in prefix:
                    dec.append(y)
                pending=dec.reader.getstate()[0]
                candidates=[x for x in candidates if pending+bytes([x]) in support]
                require(candidates,"no admissible branch")
            spans.append((len(probes),candidates,w,row))
            for x in candidates:
                alt=complete(prefix+bytes([x]))
                offsets.append((n+before)*64)
                n+=len(alt.encode())
                probes.append(alt)
        else:
            require(row[8:]==(w,0.,0.,0.,0.),"literal output")
        prefix.append(row[8])
    rc,data,_=oracle.invoke(score(groups,probes,*net,mode),n)
    require(rc==0,"branch scores")
    for start,xs,word,row in spans:
        weights=[unpack_from("<d",data,k)[0] for k in offsets[start:start+len(xs)]]
        require(min(weights)>0.,"zero width")
        cdf=list(accumulate(weights))
        u=((word-TAG)+0.5)/TAG
        t=u*cdf[-1]
        j=next((k for k,total in enumerate(cdf) if total>t),len(xs)-1)
        require(row[8:]==(xs[j],cdf[-1],cdf[j-1] if j else 0.,cdf[j],t)
                and row[0]==weights[j],"counterfactual mismatch")
    return dict(events=n,branches=len(probes),draws=len(spans),mode=mode,
                digest=sha256(out).hexdigest())


def replay(oracle,groups,net,mode,span,out):
    data=bytes(row[8] for row in iter_unpack(ROW,out))
    texts=[data[i:i+span].decode() for i in range(0,len(data),span)]
    rc,raw,_=oracle.invoke(score(groups,texts,*net,mode),len(data))
    require(rc==0 and raw==projected(out),"committed history")
    return texts


def run(image,old):
    kernel,oracle=Sampler(image),Fused(old)
    groups=[[str(i)*10,"aabcaaaa"*3,"é中🙂"+str(i),"حافظ","தமிழ்"] for i in range(10)]
    net=(np.eye(10,dtype=bool),{97*257:7,256*256+97:5,ord("a")*256+98:6})
    rng=Random(2758)
    last=2*TAG-1
    short=[]
    for lead in (224,237,240,244):
        short.extend([lead,TAG,last,TAG])
    short.extend([TAG]*4+[last]*4+[65,last,last,last]+[65,65,last,last]+[65,65,65,last])
    # Stretch the first literal prefix to observe both pruning schedules.
    span=16
    long=[97]*10+[TAG+rng.randrange(TAG) for _ in range(6)]
    tests=[]
    for mode in (0,1):
        for seq,size in ((short,4),(long,span)):
            raw=frame(groups,seq,size,*net,mode)
            rc,out,_=kernel.invoke(raw,len(seq))
            require(rc==0,"positive "+str(rc))
            replay(oracle,groups,net,mode,size,out)
            tests.append(branch_check(oracle,groups,net,mode,seq,size,out))
    raw=frame(groups,[65,66,67,68]*2,4,*net)
    def replace(offset,v):
        return raw[:offset]+pack("<Q",v)+raw[offset+8:]
    invalid=[(raw[:-1],8),(raw+b"0",8),(raw,8,1),(raw,8,0,1),
             (replace(PREFIX,0),8),(replace(PREFIX,1025),8),(replace(PREFIX,3),8),
             (replace(len(raw)-8,192),8),(replace(len(raw)-8,256),8),
             (replace(len(raw)-8,TAG-1),8),(replace(len(raw)-8,2*TAG),8),
             (replace(len(raw)-40,244),8),(replace(len(raw)-8,194),8),
             (replace(len(raw)-16,TAG),8),(replace(len(raw)-64,TAG),8)]
    errors=Counter()
    for i,args in enumerate(invalid):
        rc,data,_=kernel.invoke(*args)
        require(rc in (1,2) and not data,"invalid "+str(i))
        errors[str(rc)]+=1
    return dict(image=PIN,old=PREV,tests=tests,rejected=dict(errors))


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*sys.argv[1:]))+b"\n")
