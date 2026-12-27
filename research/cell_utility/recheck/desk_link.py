"""One process, one local graph, one service socket and optional direct links."""
from hashlib import sha256
from pathlib import Path
import socket
import struct
import sys
import time
if __package__:
    from .desk_graph import Node,need,encode,decode
else:
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from desk_graph import Node,need,encode,decode


CARD = struct.Struct("<cHBBB")
STEP = struct.Struct("<cHB")
TABLE = struct.Struct("<BBB300d")
REPORT = struct.Struct("<7Q32s")
N = 8


def deliver(sock,b):
    need(sock.send(b)==len(b),"delivery")


def get(sock):
    b = sock.recv(4096)
    need(0<len(b)<4096,"length")
    return b


def frame(code,t,row,notify=0):
    c,l,r = row
    need(0<=notify<256 and c in (0,1) and 0<=l<60 and 0<=r<60,"card")
    return CARD.pack(code,t,c+2*(notify&127),l+128*(notify>>7),r)


def split(b,t):
    code,u,flags,left,right = CARD.unpack(b)
    c,l = flags&1,left&127
    notify = (flags>>1)|(left&128)
    need(u==t and l<60 and right<60 and code in (b"S",b"R",b"E",b"Z"),"header")
    need(not notify or code in (b"S",b"Z"),"time")
    return code,(c,l,right),notify


def adjacency(i,mode):
    need(0<=i<N and mode in (0,1,2),"role")
    return () if mode==0 else ((i+1)%N,) if mode==1 else tuple(j for j in range(N) if j!=i)


def graph_id(edges):
    return sha256(bytes(x for p in sorted(edges) for x in p)).digest()


def worker(service,peers):
    me,mode,rule,*table = TABLE.unpack(get(service))
    need(rule==1,"graph")
    outs = adjacency(me,mode)
    ins = [j for j in range(N) if me in adjacency(j,mode)]
    need(set(peers)==set(ins).union(outs),"links")
    node = Node([table[k:k+5] for k in range(0,300,5)],"clique")
    tx = [sha256() for _ in range(N)]
    rx = [sha256() for _ in range(N)]
    sent = received = packets = count = changed = 0
    deliver(service,b"OK")
    for t in range(577):
        code,row,wait = split(get(service),t)
        need(code==(b"Z" if t==576 else b"S"),"session")
        need(not wait&~sum(1<<j for j in ins) and (t or not wait),"inbox")
        for i in ins:
            if wait>>i&1:
                packet = get(peers[i])
                pairs = decode(packet,t-1,i,me)
                rx[i].update(packet)
                received += len(packet)
                count += 1
                for p in pairs:
                    changed += int(node.learn(p,mode==1))
        if t==576:
            break
        for _ in range(5):
            a,_ = node.decide(*row)
            flag = int(bool(node.pending and outs))
            deliver(service,STEP.pack(b"A",t,a|(flag<<7)))
            code,row,_ = split(get(service),t)
            need(code in (b"E",b"R"),"service")
            if code==b"E":
                break
        else:
            raise ValueError("task too long")
        delta = node.pop()
        if delta:
            for j in outs:
                b = encode(t,me,j,delta)
                deliver(peers[j],b)
                tx[j].update(b)
                sent += len(b)
                packets += 1
    end = REPORT.pack(sent,received,packets,count,changed,len(node.edges),
                      time.process_time_ns(),graph_id(node.edges))
    deliver(service,end+b"".join(x.digest() for x in tx+rx))


def link(n):
    s = socket.socket(fileno=int(n))
    s.settimeout(20)
    return s


if __name__=="__main__":
    others = {int(j):link(fd) for j,fd in (item.split("=") for item in sys.argv[2:])}
    try:
        with link(sys.argv[1]) as service:
            worker(service,others)
    finally:
        for sock in others.values():
            sock.close()
