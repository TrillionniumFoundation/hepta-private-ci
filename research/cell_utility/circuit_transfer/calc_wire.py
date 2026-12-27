"""Four process-local providers. Exact Jaccard routing with incremental occupancy bounds."""
from collections import Counter
from contextlib import ExitStack,contextmanager
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import json
import os
import socket
import struct
import subprocess
import sys
import zlib

import calc_program as p
import calc_stream as s

check = p.check
OPTIONS = ("all","width",64,256,1024,4096)
HEADER = struct.Struct(">HBH")
CAP = 131072


@lru_cache(maxsize=65536)
def tag(word):
    return zlib.crc32(word.encode())


def occupy(terms,bits):
    code = 0
    for w in terms:
        code |= 1<<(tag(w)%bits)
    return code


def upper(n,x,m,y):
    z = min(n-(x & ~y).bit_count(),m-(y & ~x).bit_count())
    check(0<=z<=min(n,m))
    return F(z,n+m-z) if z else F(0)


def row(record):
    return [record.index,record.width,sorted(record.words),record.plan]


def restore(r,who,b):
    i,width,terms,plan = r
    check(type(i) is int and i%4==who and i*8//s.N==b-1 and 0<=width<=255)
    check(terms==sorted(set(terms)) and all(w and "\0" not in w for w in terms))
    return s.Unit(i,who,frozenset(terms),width,plan)


def update(records,mode):
    if mode=="width":
        mask = sum(1<<w for w in {r.width for r in records})
        return mask.to_bytes(max(1,(mask.bit_length()+7)//8),"little")
    check(mode in OPTIONS[2:])
    return b"".join(HEADER.pack(r.index,r.width,len(r.words))+
                    occupy(r.words,mode).to_bytes(mode//8,"little") for r in records)


class Catalog:
    def __init__(self,mode,owner):
        self.mode,self.owner = mode,owner
        self.batch = self.widths = 0
        self.rows = {}

    def add(self,b,payload):
        check(b==self.batch+1,"stale")
        if self.mode=="width":
            check(1<=len(payload)<=32)
            self.widths |= int.from_bytes(payload,"little")
        else:
            size = HEADER.size+self.mode//8
            check(len(payload)%size==0,"size")
            pending = {}
            for j in range(0,len(payload),size):
                i,w,m = HEADER.unpack_from(payload,j)
                code = int.from_bytes(payload[j+HEADER.size:j+size],"little")
                check(i%4==self.owner and i*8//s.N==b-1 and i not in pending and i not in self.rows,"index")
                check(0<code.bit_count()<=m,"empty")
                pending[i] = (w,m,code)
            self.rows.update(pending)
        self.batch = b

    def bound(self,f,x):
        if self.mode=="all" or (self.mode=="width" and self.widths&(1<<len(f.values))):
            return (F(2),0)
        best = (F(0),0)
        for i,(w,m,y) in self.rows.items():
            if w==len(f.values):
                best = max(best,(upper(len(f.terms),x,m,y),-i))
        return best


def packet(b,client,f):
    return bytes([81,b,client,len(f.values)])+b"\0".join(w.encode() for w in sorted(f.terms))


def answer(book,payload):
    f = p.Features((None,)*payload[0],frozenset(w.decode() for w in payload[1:].split(b"\0") if w))
    offer = book.bid(f)
    if offer is None:
        return b""
    a,b,record = offer
    return p.canonical([a,b,record.index,record.plan]).encode()


def decode(raw,f,peer,b):
    if not raw:
        return None
    a,d,i,plan = json.loads(raw)
    check(0<a<=d and i%4==peer and 8*i//s.N<b and 0<len(plan)<=64)
    return ((F(a,d),-i),s.Unit(i,peer,frozenset(),len(f.values),plan))


def send(sock,frame):
    check(0<len(frame)<CAP and sock.send(frame)==len(frame),"send")


def receive(sock):
    data = sock.recv(CAP)
    check(0<len(data)<CAP,"receive")
    return data


def worker(fd,who,mode):
    book = s.Cell(who)
    b,delta = 0,b""
    with socket.socket(fileno=fd) as sock:
        while True:
            msg = receive(sock)
            if msg==b"X":
                return
            command,epoch,client = msg[:3]
            if command==76:
                check(epoch==b+1 and client==who)
                records = [restore(r,who,epoch) for r in json.loads(msg[3:])]
                for rec in records:
                    book.add(rec)
                b = epoch
                delta = update(records,mode) if mode!="all" else b""
                result = b""
            else:
                check(0<=client<4 and client!=who and b==epoch)
                if command==85:
                    check(mode!="all")
                    result = delta
                else:
                    check(command==81)
                    result = answer(book,msg[3:])
            send(sock,bytes([command,b,who])+result)


@contextmanager
def channel(owner,mode):
    a,z = socket.socketpair(socket.AF_UNIX,socket.SOCK_SEQPACKET)
    with a,z:
        a.settimeout(30)
        proc = subprocess.Popen([sys.executable,"-B",str(Path(__file__).resolve()),"worker",str(z.fileno()),
                                str(owner),json.dumps(mode)],pass_fds=[z.fileno()],stdin=subprocess.DEVNULL)
        z.close()
        try:
            yield a,proc.pid
        finally:
            try:
                if proc.poll() is None:
                    send(a,b"X")
            finally:
                check(proc.wait(timeout=20)==0,"worker exit")


def route(owner,catalogs,local,f,query,skip=None):
    best,bid = ((F(0),0),None) if local is None else ((F(local[0],local[1]),-local[2].index),local[2])
    mode = catalogs[0].mode
    x = occupy(f.terms,mode) if type(mode) is int else 0
    ranking = [(cat.bound(f,x),k) for k,cat in enumerate(catalogs) if k not in (owner,skip)]
    called = []
    for limit,k in sorted(ranking,reverse=True):
        if limit<=best:
            break
        called.append(k)
        z = query(k)
        if z is not None:
            check(z[0]<=limit,"bad bound")
            if z[0]>best:
                best,bid = z
    return bid,called


def same(record,f,expected):
    check(p.canonical(s.predict(record,f.values))==p.canonical(expected),"selection")


def common(root,seals):
    raw = p.data(root)
    t = list(map(p.features,s.queries(raw["test"])))
    vocabulary = set().union(*(v.terms for v in t))
    check(len({tag(w) for w in vocabulary})==len(vocabulary),"ambiguous short IDs")
    source = (p.HERE/"calc_stream.json").read_bytes()
    check(sha256(source).hexdigest()=="a759543f07d21178459f538f7209ee9207d0646228f916b90211ad4f074c3a3f")
    groups,updates = [],[]
    for b,receipt in enumerate(json.loads(source)["rounds"]):
        buf = (seals/("batch%d.json"%b)).read_bytes()
        check(sha256(buf).hexdigest()==receipt["seal"])
        groups.append(json.loads(buf))
        records = [[] for _ in range(4)]
        for j,_ in groups[-1]:
            check(j*8//s.N==b)
            ref = json.loads(raw["test"][j+1])
            demo = json.loads(raw["example_model_solutions"][j+1])
            program,_ = p.lesson(t[j],demo[p.TEACHERS[j%4]]["solution"],p.final(ref["answer"]),model=True)
            if program:
                records[j%4].append(s.unit(j,j%4,t[j],program))
        updates.append(records)
    return t,groups,updates,len(vocabulary)


def measure(mode,t,groups,updates):
    check(mode in OPTIONS)
    traffic = Counter()
    catalogs = [[Catalog(mode,k) for k in range(4)] for _ in range(4)]
    books = [s.Cell(i) for i in range(4)]
    edges = [[0]*4 for _ in range(4)]
    decisions,drop,cold = 0,0,0
    hist = [0]*4
    with ExitStack() as scope:
        channels = [scope.enter_context(channel(k,mode)) for k in range(4)]
        check(len({v for _,v in channels})==4)
        def request(peer,frame,key):
            sock = channels[peer][0]
            send(sock,frame)
            response = receive(sock)
            check(response[:3]==frame[:2]+bytes([peer]))
            traffic[key+"_tx"] += len(frame)
            traffic[key+"_rx"] += len(response)
            traffic[key+"_count"] += 1
            return response[3:]
        for b,group in enumerate(groups):
            if b:
                for peer,records in enumerate(updates[b-1]):
                    # Host-local ingestion, never charged as a cross-peer transfer.
                    check(not request(peer,bytes([76,b,peer])+p.canonical(list(map(row,records))).encode(),"local"))
                    for record in records:
                        books[peer].add(record)
                    if mode!="all":
                        for buyer in range(4):
                            if buyer!=peer:
                                response = request(peer,bytes([85,b,buyer]),"catalog")
                                catalogs[buyer][peer].add(b,response)
            for j,prior in group:
                buyer,f = j%4,t[j]
                local = books[buyer].bid(f)
                if b==0:
                    check(not local and all(prior[k] is None for k in (1,6,7,8)))
                    decisions += 1
                    drop += 3
                    cold += 1
                    hist[0] += 1
                    continue
                pkt = packet(b,buyer,f)
                def query(k):
                    edges[buyer][k] += 1
                    traffic["short_tx"] += 4+4*len(f.terms)
                    traffic["deflated_tx"] += len(zlib.compress(pkt))
                    return decode(request(k,pkt,"offer"),f,k,b)
                record,called = route(buyer,catalogs[buyer],local,f,query)
                same(record,f,prior[1])
                decisions += 1
                hist[len(called)] += 1
                # Cold exits use an independent in-process copy. No IPC charged for this check.
                lookup = {k:decode(answer(books[k],pkt[3:]),f,k,b) for k in range(4) if k!=buyer}
                for shift in (1,2,3):
                    other,contacts = route(buyer,catalogs[buyer],local,f,lookup.get,(buyer+shift)%4)
                    check((buyer+shift)%4 not in contacts)
                    same(other,f,prior[5+shift])
                    drop += 1
    check(decisions==s.N and drop==3*s.N)
    check(sum(map(sum,edges))==traffic["offer_count"]==sum(k*v for k,v in enumerate(hist)))
    fixed = traffic["offer_rx"]+traffic["catalog_tx"]+traffic["catalog_rx"]
    total = fixed+traffic["offer_tx"]
    return dict(actual=total,short=fixed+traffic["short_tx"],deflated=fixed+traffic["deflated_tx"],
                queries=traffic["offer_count"],traffic=traffic,edges=edges,fanout=hist,
                primary=decisions,withdrawal=drop,cold=cold,workers=4)


def report(root,seals):
    t,groups,updates,size = common(root,seals)
    rows = {str(m):measure(m,t,groups,updates) for m in OPTIONS}
    passed = all(rows["1024"][k]<rows[b][k] for k in ("queries","actual") for b in ("all","width"))
    return dict(modes=rows,vocabulary=size,passed=passed,private=False,production=False)


if __name__=="__main__":
    if sys.argv[1]=="worker":
        worker(int(sys.argv[2]),int(sys.argv[3]),json.loads(sys.argv[4]))
    else:
        print(p.canonical(report(*map(Path,sys.argv[1:]))))
