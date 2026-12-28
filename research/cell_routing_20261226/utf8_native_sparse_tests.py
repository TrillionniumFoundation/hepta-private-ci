"""Check sparse HIA records, request order, exact byte bounds and atomic output."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from random import Random
from struct import iter_unpack,pack
import sys

from massive_panel import body,require
from utf8_native_sparse import PIN,Sparse,encode
from utf8_native_switch import FLOOR,PREFIX,RESULT,reference


def run(image):
    kernel=Sparse(image)
    edges=[[i==j or j==(i+1)%10 for j in range(10)] for i in range(10)]
    rng=Random(55222)
    table={i:rng.randrange(10) for i in range(257*256)}
    hashes=[]
    def trial(mode,rows,lookup):
        expected=reference(rows,mode,edges,lookup)
        calls=[]
        for i,(_,_,_,_,mask,gate,*_) in enumerate(iter_unpack(RESULT,expected)):
            calls.append((i,0))
            calls.extend((i,j+1) for j in range(10) if mask&(1<<j))
            if gate<10:
                calls.append((i,11+gate))
        log=[]
        def request(i,j):
            require(calls[len(log)]==(i,j),"unrequested probability")
            log.append((i,j))
            return rows[i][j+2]
        data,count=encode(len(rows),mode,edges,lookup,(q[:2] for q in rows),request)
        require(calls==log and len(data)==PREFIX+24*len(rows)+8*len(log)
                and len(log)==len(rows)+count["h"]+count["s"],"access trace")
        rc,raw,_=kernel.invoke(data,len(rows))
        require(rc==0 and raw==expected,"sparse differential")
        hashes.append(sha256(raw).hexdigest())
        return data,list(iter_unpack(RESULT,raw))
    def row(reset,x=0,p=.5):
        return [reset,x,*([p]*21)]
    for mode in range(2):
        h=[.5,.5*2**-32,.5*2**-8,.5*2**-8*(1-2**-53),*([.5*2**-40]*5),.5]
        seq=[row(1),row(0),row(0),[0,0,.5,*h,*([.5]*10)],row(0)]
        _,v=trial(mode,seq,{65536:6,0:6})
        require(v[3][4:]==(1023,6,519,10) and v[4][4:]==(519,6,519,5),"outside gate")
        _,v=trial(mode,seq,{})
        require(all(z[5]==10 for z in v),"no rescue")
        rows=[[int(i%120==0),rng.randrange(256),*[2.**(-10*rng.random()) for _ in range(21)]]
              for i in range(6000)]
        _,both=trial(mode,rows,table)
        require(both[-120:]==trial(mode,rows[-120:],table)[1],"reset")
        trial(mode,[row(1,255,FLOOR)]+[row(0,3,1.)]*1023,{})
    data,v=trial(1,[row(1),row(0),row(0)],{65536:7,0:7})
    require(v[1][5]==7 and v[2][5]==7 and len(data)==PREFIX+112+120*2,"framing")
    errors=Counter()
    def reject(code,src,count=3,*args):
        rc,raw,_=kernel.invoke(src,count,*args)
        require(rc==code and raw==b"",f"rc {rc} wanted {code}")
        errors[str(code)]+=1
    def change(pos,val,t="Q"):
        reject(2,data[:pos]+pack("<"+t,val)+data[pos+8:])
    for size in range(1,121):
        reject(1,data[:-size])
    for bad in (b"",data[:PREFIX-1],data+b"\0",data+b"\0"*8):
        reject(1,bad)
    reject(1,data,3,1,0)
    reject(1,data,3,0,1)
    reject(1,pack("<Q",4)+data[8:],4)
    reject(1,pack("<Q",2)+data[8:],2)
    last=PREFIX+232
    for pos,val in ((0,0),(0,65537),(8,2),(16,1024),(88,2**63),(PREFIX,0),(last,2),
                    (last+8,256),(last+24,1022+7*1024),(last+24,1023+6*1024),
                    (last+24,1023+10*1024),(last+24,2**64-1)):
        change(pos,val)
    for pos in [last+16,*range(last+32,last+120,8)]:
        for bad in (-0.,-1.,FLOOR/2,1.01,float("nan"),float("inf")):
            change(pos,bad,"d")
    reject(2,data[:96]+bytes([11])+data[97:])
    plain,_=encode(1,0,edges,{},[(1,0)],lambda i,j:1.)
    rest=pack("<Q",0)+plain[PREFIX+8:]
    reject(2,pack("<Q",1025)+plain[8:]+rest*1024,1025)
    low=rest[:16]+pack("<d",FLOOR)+rest[24:]
    reject(3,pack("<Q",25)+plain[8:]+low*24,25)
    return dict(image=PIN,valid=hashes,rejected=dict(errors))


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(Path(sys.argv[1])))+b"\n")
