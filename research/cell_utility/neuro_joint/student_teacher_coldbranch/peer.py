"""Local cold reads and grouped prices over preconnected, synthetic worker processes."""
from collections import Counter
from itertools import combinations,product
import json
from pathlib import Path
from socket import socket
from struct import Struct
import sys
from time import process_time_ns
import zlib

if __package__:
    from ..student_teacher_treecert import wire as w
else:
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"student_teacher_treecert"))
    import wire as w

check=w.check
IDS=tuple(range(1,w.DEVICES+1))
SITES=(3,4,5)
LIMIT=(6,6,2)
ZERO=(0,0,0)
MOVE,POLL=9,10
WORD=Struct("<H")
ALL=tuple(product(*(range(v) for v in LIMIT)))
ROUNDS=tuple((i,i,i%2) for i in range(6))


def encode(choice):
    a,b,c=choice
    check((a,b,c) in ALL)
    return bytes([a+6*b+36*c])


def decode(body):
    single,=body
    check(single<72)
    return (single%6,(single//6)%6,single//36)


def order(choice):
    check(tuple(choice) in ALL)
    plan=list(IDS)
    for start,k in zip((15,19),choice[:2],strict=True):
        group=tuple(range(start,start+4))
        left=tuple(combinations(group,2))[k]
        plan[start-1:start+3]=[*left,*(i for i in group if i not in left)]
    if choice[-1]:
        plan[10],plan[11]=plan[11],plan[10]
    check(tuple(sorted(plan))==IDS)
    return tuple(plan)


def cover(i):
    return [j for j in SITES if w.contains(i,j)]


def total(terms):
    # Upper bound on two child edges for three teachers.
    check(len(terms)==6)
    price=sum(terms)
    check(price<=6*(2*w.HEADER.size+w.GRAM.size)<=65535)
    return price


class Link(w.Link):
    def __init__(self,ch,down,other,logs,seen):
        super().__init__(ch,down)
        self.other,self.logs,self.seen=other,logs,seen

    def send(self,cmd,raw=b"",mask=0):
        line=self.totals[w.category(cmd)]
        before=line["total"]
        super().send(cmd,raw,mask)
        self.logs.append((cmd[0],cmd[1],self.other,int(self.direction=="down"),line["total"]-before))

    def receive(self):
        cmd,raw,mask=super().receive()
        if cmd[0]==w.CACHED and self.direction=="down" and self.seen is not None:
            check(len(raw)==w.GRAM.size)
            self.seen.append(2*w.HEADER.size+min(len(raw),len(zlib.compress(raw,1))))
        return cmd,raw,mask


def setup(i,choice,channels,log,seen):
    route=(0,*order(choice))
    index=route.index(i)
    def link(pos):
        j=route[pos]
        return Link(channels[j],pos>index,j,log,seen)
    up=link(w.parent(index)) if index else None
    return index,up,{child:link(child) for child in w.children(index)}


def move(i,kids,cmd,body):
    check(cmd[0]==MOVE)
    target=decode(body)
    for link in kids.values():
        link.send(cmd,body)
    covered=w.bit(i)
    for link in kids.values():
        answer,raw,mask=link.receive()
        check(answer==cmd and not raw and not covered&mask)
        covered|=mask
    return covered,target


def poll(i,kids,cmd,seen):
    check(cmd[0]==POLL)
    sites=cover(i)
    check(sites)
    if i in SITES:
        price=total(seen)
        seen.clear()
        return WORD.pack(price),w.bit(i)
    active=[j for j in kids if cover(j)]
    for j in active:
        kids[j].send(cmd)
    result=b""
    cover_mask=0
    for j in active:
        answer,raw,mask=kids[j].receive()
        check(answer==cmd and mask==sum(w.bit(s) for s in cover(j)))
        check(len(raw)==2*len(cover(j)) and not mask&cover_mask)
        result+=raw
        cover_mask|=mask
    check(len(result)==len(sites)*2 and cover_mask==sum(w.bit(k) for k in sites))
    return result,cover_mask


def worker(i,fds):
    start=process_time_ns()
    peers={k:socket(fileno=fd) for k,fd in zip((n for n in (0,*IDS) if n!=i),fds,strict=True)}
    owner=w.Owner(i,sys.stdin.buffer.read())
    events=[]
    samples=[] if i in SITES else None
    index,up,children=setup(i,ZERO,peers,events,samples)
    for link in children.values():
        check(w.readn(link.channel,1)==b"R")
    up.channel.sendall(b"R")
    ticks=Counter(init=process_time_ns()-start)
    epoch=0
    expected=0
    while True:
        cmd,data,mask=up.receive()
        check(not mask)
        op,v,src,slot,donor,dest,fault=cmd
        check(slot==donor==w.VOID and not dest and not fault)
        start=process_time_ns()
        if op==MOVE:
            check(v==epoch+1 and expected%3==0)
            coverage,target=move(i,children,cmd,data)
            up.send(cmd,b"",coverage)
            index,up,children=setup(i,target,peers,events,samples)
            owner.index=index
            epoch+=1
            tag="move"
        elif op==POLL:
            check(not data and not expected%3 and v==expected//3)
            result,coverage=poll(i,children,cmd,samples)
            up.send(cmd,result,coverage)
            tag="quote"
        elif not op:
            check(cmd==w.STOP and not data and not expected%3)
            w.roundtrip(index,owner,children,cmd,b"")
            break
        else:
            check(op==w.CACHED and not data and v==expected+1 and src==expected%3)
            if not src and samples is not None:
                samples.clear()
            outcome,values,coverage=w.roundtrip(index,owner,children,cmd,b"")
            check(outcome=="partial" and coverage==sum(w.bit(k) for k in IDS if w.contains(index,k)))
            up.send(cmd,w.encode(cmd,values),coverage)
            expected+=1
            tag="cold"
        ticks[tag]+=process_time_ns()-start
    for ch in peers.values():
        ch.close()
    print(json.dumps(dict(log=events,ticks=ticks),separators=(",",":")))


if __name__=="__main__":
    worker(int(sys.argv[1]),list(map(int,sys.argv[2:])))
