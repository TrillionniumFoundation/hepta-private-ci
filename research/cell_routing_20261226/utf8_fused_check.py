"""Cross-check short streams, suffix boundaries, resets and failure atomicity."""
from collections import Counter
from math import fsum,log2
from pathlib import Path
from struct import pack,unpack_from
import sys
import numpy as np

from massive_panel import body,require
from utf8_content import train,encode
from utf8_fused import Fused,PIN,frame
from utf8_native_switch import PREFIX,reference
from utf8_route_live import Track,shared
from utf8_guard import Local,SETS
from utf8_split_history import bits
from utf8_suffix import Cell,events,table


def model(groups):
    return [Cell(train(encode(words)),table(words)) for words in groups]


def probabilities(cells,words):
    for text in words:
        tracks=[Track(c) for c in cells]
        memory=Local()
        ls=[]
        ns=[]
        last=np.zeros(11)
        for slot,x,keys in events(text):
            local,near,latin=shared(memory,slot[0],x)
            ls.append(-log2(local))
            ns.append(-log2(near))
            for t in tracks:
                t.emit(slot,x,keys,local,near,latin)
            memory.learn(SETS[slot[0]],x)
            score=np.array([bits([fsum(ls),fsum(ns)]),*(t.code() for t in tracks)])
            yield (int(len(ls)==1),x,*np.exp2(last-score),*(2.**-t.suffix[-1] for t in tracks))
            last=score


def validate(kernel,groups,words,edges,votes,mode):
    raw=frame(groups,words,edges,votes,mode)
    expected=reference(probabilities(model(groups),words),mode,edges,votes)
    rc,result,_=kernel.invoke(raw,len(expected)//64)
    require(rc==0 and len(result)==len(expected),"run "+str(rc))
    a,b=(np.frombuffer(t,dtype="<u8").reshape(-1,8) for t in (expected,result))
    err=np.abs(np.log2(a[:,:4].view("<f8"))-np.log2(b[:,:4].view("<f8")))
    require(np.array_equal(a[:,4:],b[:,4:]) and np.max(err)<1e-8,
            "fused differential "+str((np.max(err),np.unravel_index(err.argmax(),err.shape))))
    return result,float(np.max(err))


def run(image):
    k=Fused(image)
    # Both ends of all lead categories and the four special second-byte ranges.
    word="".join(chr(x) for x in [0,1,126,127,128,2047,2048,4095,53248,55295,
                                   57344,65535,65536,262143,262144,1048576,1114111])
    groups=[[str(j)*10,"aé中文",word[j:j+4],"aabba","βγδ"*j] for j in range(10)]
    texts=[word,"aabbabacabadaba"*5,"aé中文🙂👥","βγδε"*6,"6"*95,"aabaabbaa"]
    edges=np.eye(10,dtype=bool)
    votes={ord("a")*256+ord("a"):3,256*256+ord("a"):5,ord("6")*257:1}
    worst=[]
    for mode in (0,1):
        output,v=validate(k,groups,texts,edges,votes,mode)
        short,error=validate(k,groups,[texts[0]],edges,votes,mode)
        require(output.startswith(short),"future request affected prior")
        worst.extend([v,error])
    later,v=validate(k,groups,texts[1:],edges,votes,1)
    require(output.endswith(later),"reset leak")
    worst.append(v)
    first,_=validate(k,groups,["aabbab"],edges,votes,1)
    require(later.startswith(first),"future token affected prior")
    raw=frame(groups,["abc"],edges,votes)
    def replace(offset,value):
        return raw[:offset]+pack("<Q",value)+raw[offset+8:]
    invalid=[(raw[:-1],3),(raw+b"x",3),(raw,3,1),(raw,3,0,1),
             (replace(0,0),3),(replace(0,65537),3),(replace(8,2),3),(replace(16,1024),3),
             (replace(PREFIX,0),3),(replace(PREFIX,12289),3),(replace(PREFIX+8,192),3),
             (replace(PREFIX+8,257),3),(replace(PREFIX+8,237),3),
             (replace(len(raw)-24,97),3),(replace(len(raw)-24,512),3),
             (replace(len(raw)-16,193),3),(replace(len(raw)-8,224),3),
             (replace(len(raw)-16,256+194),3)]
    # Reject a reset during continuation, even if the subsequent lead is legal.
    invalid.append((raw[:-16]+pack("<2Q",223,256+97),3))
    invalid.append((raw[:-24]+pack("<3Q",256+237,160,128),3))
    invalid.append((raw[:-24]+pack("<3Q",256+224,159,128),3))
    invalid.append((replace(0,1025)[:-24]+pack("<1025Q",256+97,*([97]*1024)),1025))
    errors=Counter()
    for index,args in enumerate(invalid):
        rc,data,_=k.invoke(*args)
        require(rc in (1,2) and not data,"malformed "+str(index))
        errors[rc]+=1
    return dict(image=PIN,valid=6,invalid=len(invalid),codes={str(a):v for a,v in errors.items()},
                maximum_bits=max(worst),causal=True,resets=True)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(Path(sys.argv[1])))+b"\n")
