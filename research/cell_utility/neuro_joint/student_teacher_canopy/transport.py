"""Move, read and audit contracted branches. Standard library only on the device."""
from collections import Counter
from functools import lru_cache
import json
from pathlib import Path
from socket import socket
import sys
from time import process_time_ns

if __package__:
    from . import topology as p
    from ..student_teacher_treecert import wire as w
else:
    base=Path(__file__).resolve().parent
    sys.path[:0]=[str(base),str(base.parent/"student_teacher_treecert")]
    import topology as p
    import wire as w

check=p.check
STAR=512
MOVE=9


@lru_cache(None)
def tree(mask):
    if mask==STAR:
        return ((None,*([0]*p.N)),(p.IDS,*(tuple() for _ in p.IDS)),
                ((),*((i,) for i in p.IDS)),(frozenset(p.IDS),*(frozenset({i}) for i in p.IDS)))
    return p.route(mask)


class Link(w.Link):
    def __init__(self,sock,down,other,log):
        super().__init__(sock,down)
        self.other,self.log=other,log

    def send(self,cmd,raw=b"",mask=0):
        row=self.totals[w.category(cmd)]
        before=row["total"]
        super().send(cmd,raw,mask)
        self.log.append((cmd[0],cmd[1],self.other,int(self.direction=="down"),row["total"]-before))


def connect(i,channels,active,events):
    parent,kids,paths,groups=tree(active)
    up=Link(channels[parent[i]],False,parent[i],events) if i else None
    return up,{j:Link(channels[j],True,j,events) for j in kids[i]}


def coverage(mask,i):
    return sum(w.bit(j) for j in tree(mask)[3][i])


def remap(i,links,active,cmd,raw):
    target,=p.WORD.unpack(raw)
    check(cmd[0]==MOVE and 0<=target<=STAR and active!=target)
    for link in links.values():
        link.send(cmd,raw)
    mask=w.bit(i)
    for j,link in links.items():
        msg,data,bits=link.receive()
        check(msg==cmd and not data and not mask&bits and coverage(active,j)==bits)
        mask|=bits
    check(mask==coverage(active,i))
    return mask,target


def respond(i,links,node,active,cmd):
    op,v,src,slot,donor,dest,fault=cmd
    check(op==w.CACHED and src<3 and 1<=v<=651 and not fault)
    if dest:
        check(slot<w.VOID and (donor==w.VOID or donor<3))
        if i==dest:
            stats,mask=node.evaluate(cmd,b"")
            check(mask==w.bit(dest))
            return w.GRAM.pack(*stats),mask
        target,=[j for j in links if dest in tree(active)[3][j]]
        links[target].send(cmd)
        reply,data,bits=links[target].receive()
        check(cmd==reply and bits==w.bit(dest) and len(data)==w.GRAM.size)
        return data,bits
    check(slot==donor==w.VOID)
    for link in links.values():
        link.send(cmd)
    values=node.bases[src] if i else [0]*w.SIZE
    mask=w.bit(i)
    for j,link in links.items():
        reply,data,bits=link.receive()
        check(reply==cmd and coverage(active,j)==bits and not bits&mask)
        values=w.add(values,w.GRAM.unpack(data))
        mask|=bits
    check(mask==coverage(active,i))
    return w.GRAM.pack(*values),mask


def worker(i,fds):
    start=process_time_ns()
    peers={j:socket(fileno=fd) for j,fd in zip((k for k in p.ALL if k!=i),fds,strict=True)}
    active=0
    data=w.Owner(i,sys.stdin.buffer.read())
    logs=[[]]
    up,links=connect(i,peers,active,logs[0])
    for link in links.values():
        check(w.readn(link.channel,1)==b"R")
    up.channel.sendall(b"R")
    cpu=Counter(init=process_time_ns()-start)
    while True:
        cmd,body,covered=up.receive()
        check(not covered)
        start=process_time_ns()
        if cmd==w.STOP:
            check(not body)
            for link in links.values():
                link.send(cmd)
            break
        if cmd[0]==MOVE:
            check(cmd[1]==len(logs))
            mask,target=remap(i,links,active,cmd,body)
            up.send(cmd,b"",mask)
            active=target
            logs.append([])
            up,links=connect(i,peers,active,logs[-1])
            key="move"
        else:
            check(not body)
            raw,mask=respond(i,links,data,active,cmd)
            up.send(cmd,raw,mask)
            key=w.category(cmd).split("/")[1]
        cpu[str(len(logs)-1)+"/"+key]+=process_time_ns()-start
    for peer in peers.values():
        peer.close()
    print(json.dumps(dict(events=logs,cpu=cpu),separators=(",",":")))


if __name__=="__main__":
    worker(int(sys.argv[1]),list(map(int,sys.argv[2:])))
