"""Fresh inputs, pruning boundaries, reset isolation and rejected late records."""
from hashlib import sha256
from pathlib import Path
from random import Random
from struct import pack,iter_unpack
import sys

from massive_panel import require,body
from utf8_native_switch import Switch,PIN,PREFIX,RECORD,RESULT,FLOOR,compare,header


def run(image):
    kernel=Switch(image)
    rng=Random(147)
    edges=[[j==i or j==(i+1)%10 for j in range(10)] for i in range(10)]
    table={k:rng.randrange(10) for k in range(257*256)}
    tests=[]
    def check(mode,rows,lookup=table):
        data=header(len(rows),mode,edges,lookup)+b"".join(rows)
        output,_=compare(kernel,data,len(rows),mode,edges,lookup)
        tests.append(sha256(output).hexdigest())
        return list(iter_unpack(RESULT,output))
    def row(start,x=0,prob=.5):
        return pack(RECORD,start,x,*([prob]*21))
    def test_boundary(mode):
        # Head 0 and head 9 tie. Only head 1 has the outgoing edge of head 0.
        # One ulp below the cut must not be rounded to the same term by the product.
        p=[.5,.5*2**-32,.5*2**-8,.5*2**-8*(1-2**-53),*([.5*2**-40]*5),.5]
        r=[row(1),row(0),row(0),pack(RECORD,0,0,.5,*p,*([.5]*10)),row(0)]
        out=check(mode,r,{65536:6,0:6})
        require(out[3][4:]==(1023,6,519,10) and out[4][4:]==(519,6,519,5),"strict cut")
        no=check(mode,r,{})
        require(out[0]==no[0] and out[1][5]==(10 if mode==0 else 6)
                and out[2][5]==6 and no[-1][5]==10,"causal")
    for mode in range(2):
        test_boundary(mode)
        seq=[pack(RECORD,int(i%120==0),rng.randrange(256),
                  *[2.**(-10*rng.random()) for _ in range(21)]) for i in range(6000)]
        stream=check(mode,seq)
        require(stream[-120:]==check(mode,seq[-120:]),"history reset")
        seq=[row(1,255),row(0,1)]+[row(0,2)]*20
        out=check(mode,seq,{256*256+255:3,255*256+1:3})
        last=16 if mode==0 else 13
        require(out[last][5]==3 and out[last+1][5]==10,"vote expiry")
        seq=[row(1,3),row(0,4),row(0,5),row(0,6),row(0)]
        out=check(mode,seq,{65539:7,3*256+4:2,4*256+5:2,5*256+6:7})
        require(out[4][5]==2,"tie")
        check(mode,[row(1,0,FLOOR)]+[row(0,255,1.)]*1023)
    failures=[]
    data=header(3,0,edges,table)+row(1)+row(0)+row(0)
    def reject(want,raw,n=3,*args):
        rc,out,_=kernel.invoke(raw,n,*args)
        require(rc==want and not out,"wrong failure")
        failures.append(want)
    for wrong in (b"",data[:PREFIX-1],data[:-1],data+b"\x00"):
        reject(1,wrong)
    reject(1,data,3,1,0)
    reject(1,data,3,0,1)
    def change(pos,x,t="Q"):
        reject(2,data[:pos]+pack("<"+t,x)+data[pos+8:])
    for pos,x in ((0,0),(0,65537),(8,2),(16,1024),(88,1<<63),
                  (PREFIX,0),(PREFIX+184*2,2),(PREFIX+184*2+8,256)):
        change(pos,x)
    change(-184+8+len(data),2**64-1)
    for j in range(21):
        for bad in (-0.,-1.,FLOOR/2,1.01,float("nan"),float("inf")):
            change(PREFIX+2*184+16+8*j,bad,"d")
    malformed=bytearray(data)
    malformed[96]=11
    reject(2,bytes(malformed))
    reject(2,header(1025,0,edges,table)+row(1)+row(0)*1024,1025)
    low=pack(RECORD,0,0,FLOOR,*([1.]*20))
    reject(3,header(25,0,edges,table)+row(1)+low*24,25)
    return dict(image=PIN,valid=tests,rejected={str(q):failures.count(q) for q in (1,2,3)})


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(Path(sys.argv[1])))+b"\n")
