"""Native ABI, Unicode validity, capacity and suffix-state accounting."""
from hashlib import sha256
from random import Random
from struct import pack,iter_unpack
from pathlib import Path
import sys

from massive_panel import body,require
from utf8_content import encode,frame,STOP,UNIT
from utf8_native_suffix import Native,Reference,MAX,LIMIT,PIN


def suite(path,library=Native,reference=Reference,fmt='<Qddd'):
    n=library(path)
    groups={}
    def reject(tag,raw,size,code,**kw):
        rc,output,_,_=n.invoke(raw,size,**kw)
        require(rc==code and not output,tag)
        groups[tag]=groups.get(tag,0)+1
    data=frame([STOP],[STOP],0)
    for length in (0,1,7,8,15,22,23,25,32,len(data)-1):
        reject("shape",data[:length],1,1)
    reject("shape",data+b"x",1,1)
    reject("dst",data,1,1,short=1)
    reject("work",data,1,1,wshort=1)
    for h in ((LIMIT+1,0,0),(0,MAX+1,0),(0,0,2),(2**64-1,1,0)):
        reject("header",pack("<3Q",*h),1,2)
    for y in ((128,),(193,129),(224,159,179),(237,160,183),(240,143,140,140),
              (244,144,180,180),(245,128,128,128),(255,),(257,),(2**64-1,),
              (225,160),(240,155,180),(237,), (254,),(195,97)):
        for left in (True,False):
            a=[*y,STOP]
            train,test=(a,[STOP]) if left else ([STOP],a)
            reject("bad_unicode",frame(train,test),len(test),2)
    for y in ([1,0],[0],[117],[240,144,128,128],[224,160],[1,0,0,0,0,1,0]):
        reject("unterminated",frame(y,[]),0,2)
        reject("unterminated",frame([],[*y]),len(y),2)
    for ticket in (UNIT*UNIT,2**64-1):
        reject("sample",frame([],[0,ticket],1),2,2)
    random=Random(1028199)
    texts=["", "नमस्ते", "\u07ff\u0800\ud7ff\ue000\uffff\U00010000\U0010ffff",
           "\0", "中文", "غروب", "hi 台湾", "☀️", "this is a text.", "perché", "가","\1\0"]
    cases=[[],texts,list(reversed(texts)),["z"*(LIMIT-1)],[""]*LIMIT,
           ["".join(chr(random.randrange(128)) for _ in range(LIMIT-1))]]
    summary=[]
    h=sha256()
    for j,train in enumerate(cases):
        model=reference(train)
        raw,_,depth=model.run(n,encode(texts))
        h.update(raw)
        generation=[0,UNIT**2-1,UNIT**2-2,UNIT,1,UNIT+1]+[random.randrange(UNIT**2) for _ in range(112)]
        drawn,_,_=model.run(n,generation,True,False)
        h.update(drawn)
        summary.append(dict(events=len(model.training),probe=depth,strings=len(train),
                            stops=sum(y==STOP for y,*_ in iter_unpack(fmt,drawn))))
    huge=reference(["a","apple","hi"])
    raw,_,depth=huge.run(n,[STOP]*MAX)
    h.update(raw)
    return dict(program=n.pin,cases=summary,rejections=groups,max_events=MAX,exact=h.hexdigest())


if __name__=="__main__":
    sys.stdout.buffer.write(body(suite(Path(sys.argv[1])))+b"\n")
