"""Pure-standard-library peer. Each child receives only its own synthetic teaching rows on stdin."""
from collections import Counter,defaultdict
from itertools import combinations_with_replacement
import json
from socket import socket
from struct import Struct
import sys
from time import process_time_ns
import zlib

N=85
P=28
S=1<<P
Q=1<<24
DEVICES=24
VOID=255
SIZE=N*(N+1)//2+N
GRAM=Struct(f"<{SIZE}h")
REMAINDER=Struct(f"<{N}q{N}I")
HEADER=Struct("<HBBHBBBBBI")
VEC=Struct(f"<{N}I")
FIXTURE=Struct("<BBB")
FORWARD,REVERSE,COLD,CACHED,PARTIAL,FIX_PARTIAL,STALE,FIX_STALE=range(1,9)
FULL=(1<<DEVICES)-1
STOP=(0,0,0,VOID,VOID,0,0)
COMPRESSED,ANSWER=1,2


def check(flag):
    if not flag:
        raise ArithmeticError("invalid peer record")


def children(index):
    return [i for i in (2*index+1,2*index+2) if i<=DEVICES]


def parent(index):
    check(1<=index<=DEVICES)
    return (index-1)//2


def contains(index,where):
    while where>index:
        where=parent(where)
    return index==where


def bit(index):
    return (1<<(index-1)) if index else 0


def branch(index,destination):
    return [j for j in children(index) if not destination or contains(j,destination)]


def category(meta):
    op,_,_,slot,donor,_,_=meta
    return str(op)+("/base" if slot==VOID else "/withdraw" if donor==VOID else "/swap")


def readn(channel,n):
    data=bytearray()
    while len(data)<n:
        block=channel.recv(n-len(data))
        if not block:
            raise EOFError("incomplete peer frame")
        data.extend(block)
    return bytes(data)


class Link:
    def __init__(self,channel,down):
        self.channel=channel
        self.direction="down" if down else "up"
        self.totals=defaultdict(Counter)

    def send(self,meta,raw=b"",mask=0):
        op,version,source,slot,donor,dest,fault=meta
        compact=zlib.compress(raw,1) if raw else raw
        packed=len(compact)<len(raw)
        payload=compact if packed else raw
        flags=COMPRESSED*packed+ANSWER*(self.direction=="up")
        head=HEADER.pack(len(payload),op,flags,version,source,slot,donor,dest,fault,mask)
        self.channel.sendall(head+payload)
        line=self.totals[category(meta)]
        line.update(frames=1,raw=len(raw),payload=len(payload),total=len(head)+len(payload),
                    compressed=int(packed))
        line["max_frame"]=max(line["max_frame"],len(head)+len(payload))

    def receive(self):
        size,op,flags,version,src,slot,donor,dest,fault,mask=HEADER.unpack(readn(self.channel,HEADER.size))
        check(size<=GRAM.size and not flags&~3 and bool(flags&ANSWER)==(self.direction=="down"))
        check(mask<=FULL)
        body=readn(self.channel,size)
        if flags&COMPRESSED:
            body=zlib.decompress(body)
        check(len(body)<=GRAM.size)
        return (op,version,src,slot,donor,dest,fault),body,mask


def weighted(raw):
    """The 28-bit candidate decoder is independent of the host shift register."""
    check(len(raw)==1+VEC.size+(N*P+7)//8 and raw[0]==P)
    words=VEC.unpack_from(raw,1)
    offsets=int.from_bytes(raw[1+VEC.size:],"little")
    check(offsets>>(N*P)==0)
    scaled=[]
    for i,x in enumerate(words):
        y=(offsets>>(i*P))&(S-1)
        check(x<=16*Q and y>0)
        scaled.append((x-8*Q)*S+y-S//2)
    return scaled


def encode_residual(values):
    check(len(values)==N)
    parts=[divmod(v,S) for v in values]
    return REMAINDER.pack(*(x for x,y in parts),*(y for x,y in parts))


def unpack_residual(raw):
    items=REMAINDER.unpack(raw)
    check(max(items[N:])<S)
    return [x*S+y for x,y in zip(items[:N],items[N:],strict=True)]


def add(first,second):
    return [x+y for x,y in zip(first,second,strict=True)]


def minus(first,second):
    return [x-y for x,y in zip(first,second,strict=True)]


def parse(raw):
    offset=0
    records={}
    while offset<len(raw):
        slot,src,n=FIXTURE.unpack_from(raw,offset)
        check(0<=slot<72 and src<3 and (slot,src) not in records and n in (1,4,11))
        offset+=FIXTURE.size
        examples=[]
        for _ in range(n):
            x=raw[offset:offset+N]
            y=raw[offset+N]
            check(len(x)==N and y<=1)
            examples.append(([(j,v) for j,v in enumerate(x) if v],y))
            offset+=N+1
        records[slot,src]=examples
    keys=sorted({k for k,src in records})
    check(keys and all((k,src) in records for src in range(3) for k in keys))
    return keys,records


def pack_stats(examples):
    total=[0]*SIZE
    for x,y in examples:
        for (i,u),(j,v) in combinations_with_replacement(x,2):
            total[i*N-i*(i+1)//2+j]+=u*v
        for i,v in x:
            total[SIZE-N+i]+=y*v
    return total


def residual(examples,z):
    total=[0]*N
    for x,y in examples:
        error=sum(u*z[i] for i,u in x)-S*Q*y
        for i,u in x:
            total[i]+=u*error
    return total


class Owner:
    def __init__(self,index,raw):
        self.index=index
        self.slots,self.rows=parse(raw)
        self.moments={key:pack_stats(examples) for key,examples in self.rows.items()}
        self.bases={}
        for i in range(3):
            full=[0]*SIZE
            for k in self.slots:
                full=add(full,self.moments[k,i])
            self.bases[i]=full

    def evaluate(self,meta,raw):
        op,_,src,slot,donor,dest,fault=meta
        check(1<=op<=8 and src<3 and (slot==VOID or slot<72) and (donor==VOID or donor<3))
        if dest:
            check(op==CACHED and not raw and slot<72)
            if self.index!=dest:
                return [0]*SIZE,0
            check(slot in self.slots)
            after=[0]*SIZE if donor==VOID else self.moments[slot,donor]
            return minus(after,self.moments[slot,src]),bit(self.index)
        if op in (COLD,CACHED):
            check(not raw and (op==COLD or slot==VOID))
            total=self.bases[src]
            if slot in self.slots:
                total=minus(total,self.moments[slot,src])
                if donor!=VOID:
                    total=add(total,self.moments[slot,donor])
            return total,bit(self.index)
        if op==PARTIAL and fault==self.index:
            return [0]*N,0
        examples=(row for k in self.slots if k!=slot or donor!=VOID
                  for row in self.rows[k,donor if k==slot else src])
        return residual(examples,weighted(raw)),bit(self.index)


def decode(meta,body):
    return GRAM.unpack(body) if meta[0] in (COLD,CACHED) else unpack_residual(body)


def encode(meta,total):
    return GRAM.pack(*total) if meta[0] in (COLD,CACHED) else encode_residual(total)


def roundtrip(index,owner,links,meta,request):
    """Complete the reads from every child, even if a sibling marked the generation stale."""
    op,_,_,_,_,dest,_=meta
    selected=branch(index,dest)
    for child in selected:
        links[child].send(meta,request)
    if op==0:
        return None
    if owner is not None:
        values,mask=owner.evaluate(meta,request)
    else:
        values,mask=[0]*(SIZE if op in (COLD,CACHED) else N),0
    stale=False
    for child in selected:
        reply,body,covered=links[child].receive()
        if reply!=meta or mask&covered:
            stale=True
            continue
        mask|=covered
        values=add(values,decode(meta,body))
    if stale:
        return "stale",values,mask
    expected=bit(dest) if dest else FULL
    return ("ok" if mask==expected else "partial"),values,mask


def run(index,fd,others):
    start=process_time_ns()
    up=Link(socket(fileno=fd),False)
    links={child:Link(socket(fileno=sock),True)
           for child,sock in zip(children(index),others,strict=True)}
    raw=sys.stdin.buffer.read()
    owner=Owner(index,raw)
    for link in links.values():
        check(readn(link.channel,1)==b"R")
    ready=process_time_ns()-start
    up.channel.sendall(b"R")
    cpu=Counter()
    while True:
        meta,request,mask=up.receive()
        check(mask==0)
        stamp=process_time_ns()
        result=roundtrip(index,owner,links,meta,request)
        if result is None:
            break
        status,values,coverage=result
        check(status!="stale")
        op,version,src,slot,donor,dest,fault=meta
        if op==STALE and index==fault:
            check(parent(index)==0)
            meta=(op,version-1,src,slot,donor,dest,fault)
        up.send(meta,encode(meta,values),coverage)
        cpu[category(meta)]+=process_time_ns()-stamp
    print(json.dumps(dict(ready=ready,fixture=len(raw),cpu=cpu,up=up.totals,
                     down={k:v.totals for k,v in links.items()}),sort_keys=True))


if __name__=="__main__":
    run(int(sys.argv[1]),int(sys.argv[2]),list(map(int,sys.argv[3:])))
