"""Bounded signed integer codec. A per-connection counter makes acknowledged no-ops explicit."""
from collections import Counter
import json
from pathlib import Path
from socket import socket
from struct import Struct
import sys
from time import process_time_ns
import zlib

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"student_teacher_treecert"))
import wire as w

check=w.check
TYPES=(Struct("<85i"),w.GRAM)
BASE,EMPTY,DELTA,ADAPT=range(4)
MODES=("base","empty","difference","adaptive")
FULL,ACK,DIFF,SPARSE,SDIFF=range(5)


def put(x,buf):
    check(0<=x<2**32)
    while x>=128:
        buf.append((x&127)|128)
        x>>=7
    buf.append(x)


def get(data,i):
    x=0
    for j in range(5):
        check(i<len(data))
        b=data[i]
        i+=1
        x|=(b&127)<<(7*j)
        if b<128:
            check((j==0 or b>0) and x<2**32)
            return x,i
    raise ArithmeticError("oversized integer")


def sparse(values):
    buf=bytearray()
    previous=-1
    for i,v in enumerate(values):
        if v:
            put(i-previous-1,buf)
            put(2*v if v>=0 else -2*v-1,buf)
            previous=i
    return bytes(buf)


def expand(source,data):
    check(len(data)<=w.GRAM.size)
    result=[0]*(w.N if not source else w.SIZE)
    index=-1
    i=0
    while i<len(data):
        gap,i=get(data,i)
        item,i=get(data,i)
        index+=1+gap
        check(index<len(result) and item>0)
        result[index]=item//2 if not item&1 else -(item//2)-1
        check(source==0 or -32768<=result[index]<32768)
    return TYPES[source].pack(*result)


def cost(pair):
    tag,data=pair
    return min(len(data),len(zlib.compress(data,1))),tag


def command(seq,source,who):
    check(0<seq<=433 and source in (0,1) and 0<who<=w.DEVICES)
    return (w.CACHED,seq,source,w.VOID if seq==1 else 0,0,who,0)


def encode(source,mode,prior,raw):
    fmt=TYPES[source]
    check(len(raw)==fmt.size and (prior is None or len(prior)==fmt.size))
    if mode==BASE:
        return FULL,raw
    if prior is not None and (not any(raw) if source else raw==prior):
        return ACK,b""
    if mode==EMPTY:
        return FULL,raw
    candidates=[(FULL,raw)]
    if not source and prior is not None:
        old=fmt.unpack(prior)
        new=fmt.unpack(raw)
        check(max(map(abs,old+new))<=8*w.Q)
        delta=fmt.pack(*(a-b for a,b in zip(new,old,strict=True)))
        candidates.append((DIFF,delta))
    if mode==DELTA:
        return candidates[-1]
    check(mode==ADAPT)
    for tag,data in candidates.copy():
        pack=sparse(fmt.unpack(data))
        if len(pack)<=w.GRAM.size:
            candidates.append((SDIFF if tag==DIFF else SPARSE,pack))
    return min(candidates,key=cost)


def restore(source,mode,prior,tag,data):
    fmt=TYPES[source]
    check(tag in (FULL,ACK,DIFF,SPARSE,SDIFF))
    if tag==ACK:
        check(mode>=EMPTY and prior is not None and not data)
        return bytes(fmt.size) if source else prior
    if tag in (SPARSE,SDIFF):
        check(mode==ADAPT)
        data=expand(source,data)
    check(len(data)==fmt.size)
    if tag in (DIFF,SDIFF):
        check(mode>=DELTA and source==0 and prior is not None)
        values=[a+b for a,b in zip(fmt.unpack(data),fmt.unpack(prior),strict=True)]
        check(max(map(abs,values))<=8*w.Q)
        return fmt.pack(*values)
    return data


class Receiver:
    def __init__(self,who,source,mode):
        self.who=who
        self.source=source
        self.mode=mode
        self.prior=None
        self.sequence=1

    def take(self,meta,message,mask):
        want=command(self.sequence,self.source,self.who)
        check(meta[:-1]==want[:-1] and mask==w.bit(self.who))
        value=restore(self.source,self.mode,self.prior,meta[-1],message)
        self.prior=value
        self.sequence+=1
        return value


def send(index,up,source,mode,fixture):
    unit=TYPES[source].size
    check(fixture and len(fixture)%unit==0)
    up.channel.sendall(b"R")
    prior=None
    tags=Counter()
    start=process_time_ns()
    elapsed=0
    for j,pos in enumerate(range(0,len(fixture),unit),1):
        meta,body,mask=up.receive()
        check(not body and not mask and meta==command(j,source,index))
        raw=fixture[pos:pos+unit]
        tick=process_time_ns()
        tag,packed=encode(source,mode,prior,raw)
        elapsed+=process_time_ns()-tick
        tags[tag]+=1
        up.send((*meta[:-1],tag),packed,w.bit(index))
        prior=raw
    check(up.receive()==(w.STOP,b"",0))
    return dict(size=len(fixture),tags=tags,bills=up.totals,encode=elapsed,total=process_time_ns()-start)


if __name__=="__main__":
    who,fd,source,mode=map(int,sys.argv[1:])
    with socket(fileno=fd) as channel:
        channel.settimeout(90)
        print(json.dumps(send(who,w.Link(channel,False),source,mode,sys.stdin.buffer.read()),sort_keys=True))
