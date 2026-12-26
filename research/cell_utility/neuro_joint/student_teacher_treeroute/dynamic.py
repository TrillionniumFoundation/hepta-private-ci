"""Remap existing physical peers without moving their data. Only the current tree sends payloads."""
from collections import Counter
import json
from pathlib import Path
from socket import socket
import sys
from time import process_time_ns

if __package__:
    from ..student_teacher_treecert import wire as w
else:
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"student_teacher_treecert"))
    import wire as w

check=w.check
MOVE=9
ORIGINAL=tuple(range(1,w.DEVICES+1))


def valid(order):
    check(tuple(sorted(order))==ORIGINAL)


class Counted(w.Link):
    def __init__(self,channel,down,report,peer):
        super().__init__(channel,down)
        self.report=report
        self.peer=peer

    def send(self,meta,raw=b"",mask=0):
        key=w.category(meta)
        line=self.totals[key]
        start=line["total"]
        super().send(meta,raw,mask)
        self.report.append((meta[0],meta[1],self.peer,int(self.direction=="down"),
                            line["total"]-start))


def adjacent(index,order,channels,report):
    valid(order)
    physical=(0,*order)
    def to(pos):
        return Counted(channels[physical[pos]],pos>index,report,physical[pos])
    up=None if not index else to(w.parent(index))
    return up,{child:to(child) for child in w.children(index)}


def handover(physical,links,cmd,data):
    """An acknowledgement is mandatory from every old neighbor before this node may switch."""
    valid(data)
    check(cmd[0]==MOVE)
    for link in links.values():
        link.send(cmd,data)
    coverage=w.bit(physical)
    for link in links.values():
        reply,payload,mask=link.receive()
        check(cmd==reply and payload==b"" and not (coverage&mask))
        coverage|=mask
    return coverage


def run(physical,fds):
    start=process_time_ns()
    channels={i:socket(fileno=fd) for i,fd in zip(
        (j for j in range(w.DEVICES+1) if j!=physical),fds,strict=True)}
    owner=w.Owner(physical,sys.stdin.buffer.read())
    epoch=0
    log=[[]]
    up,links=adjacent(physical,ORIGINAL,channels,log[-1])
    for link in links.values():
        check(w.readn(link.channel,1)==b"R")
    up.channel.sendall(b"R")
    init=process_time_ns()-start
    cpu=Counter()
    while True:
        cmd,data,mask=up.receive()
        check(mask==0)
        op=cmd[0]
        stamp=process_time_ns()
        if op==MOVE:
            check(cmd[1]==epoch+1)
            coverage=handover(physical,links,cmd,data)
            up.send(cmd,b"",coverage)
            epoch+=1
            log.append([])
            owner.index=1+data.index(physical)
            up,links=adjacent(owner.index,tuple(data),channels,log[-1])
            cpu[f"{epoch}/move"]+=process_time_ns()-stamp
            continue
        check(op in (w.CACHED,0))
        outcome=w.roundtrip(owner.index,owner,links,cmd,data)
        if outcome is None:
            break
        status,values,covered=outcome
        check(status!="stale")
        up.send(cmd,w.encode(cmd,values),covered)
        cpu[f"{epoch}/"+w.category(cmd).split("/")[1]]+=process_time_ns()-stamp
    for channel in channels.values():
        channel.close()
    print(json.dumps(dict(init=init,cpu=cpu,logs=log),separators=(",",":")))


if __name__=="__main__":
    run(int(sys.argv[1]),list(map(int,sys.argv[2:])))
