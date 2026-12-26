"""Bounded binary sufficient statistics. Public research fixture, not a network service."""
from dataclasses import dataclass
from hashlib import sha256
from itertools import combinations, product
from struct import Struct
import sys
from time import process_time_ns as cpu
import json
import zlib

K = {"airline":15,"retail":16}
N = 192
BASE,LAG,ACTION,CROSS = range(4)
B,L,A = range(64),range(64,128),range(128,192)
COLUMNS = [B,L,A,()]
VERSION = b"MEB1"
FRAME = Struct("<4sBBBH32sI")
INPUT = Struct("<4sBBH")
ROW = Struct("<QB")
U16 = Struct("<H")
ZERO = bytes(32)
MAX = 65535


def need(ok,reason):
    if not ok:
        raise ValueError(reason)


def block_pairs(kind):
    part = COLUMNS[kind]
    if kind==CROSS:
        yield from product(L,A)
    else:
        yield from combinations(part,2)
        if kind!=BASE:
            yield from product(B,part)


def parse(raw):
    need(len(raw)>=INPUT.size,"header")
    magic,k,slot,count = INPUT.unpack_from(raw)
    need(magic==b"MER1" and k in K.values() and slot<4 and count,"source")
    pos = INPUT.size
    episodes = []
    total = 0
    for _ in range(count):
        need(pos+2<=len(raw),"length")
        n = U16.unpack_from(raw,pos)[0]
        pos += 2
        total += n
        need(0<n and total<=MAX and pos+n*ROW.size<=len(raw),"rows")
        episode = list(ROW.iter_unpack(raw[pos:pos+n*ROW.size]))
        need(all(y<k for _,y in episode),"label")
        episodes.append(episode)
        pos += n*ROW.size
    need(pos==len(raw),"suffix")
    return k,slot,episodes


def features(episodes):
    for trial in episodes:
        prev = recent = 0
        for x,y in trial:
            yield x | (prev<<64) | (recent<<128),y
            prev = x
            recent = ((recent<<16)|(1<<y)) & ((1<<64)-1)


@dataclass
class Counts:
    k:int
    slot:int
    n:int
    gram:list
    label:list

    @classmethod
    def empty(cls,k,slot,n):
        return cls(k,slot,n,[[0]*(N+1) for _ in range(N+1)],[[0]*k for _ in range(N+1)])

    def set(self,i,j,value):
        self.gram[i][j] = self.gram[j][i] = value

    def brute_bytes(self):
        return b"".join(a.to_bytes(8,"little") for row in self.gram+list(zip(*self.label)) for a in row)


def measure(k,slot,episodes,reverse=False):
    rows = list(features(episodes))
    if reverse:
        rows.reverse()
    n = len(rows)
    need(0<n<=MAX and k in K.values() and 0<=slot<4,"layout")
    marks = [0]*(N+1)
    labels = [0]*k
    for pos,(word,y) in enumerate(rows):
        need(0<=word<1<<N and 0<=y<k,"input")
        labels[y] |= 1<<pos
        while word:
            one = word&-word
            marks[one.bit_length()-1] |= 1<<pos
            word ^= one
    marks[N] = (1<<n)-1
    table = Counts.empty(k,slot,n)
    for i,m in enumerate(marks):
        table.label[i] = [(m&a).bit_count() for a in labels]
        for j in range(i+1):
            table.set(i,j,(m&marks[j]).bit_count())
    return table


class Bits:
    def __init__(self,data=None):
        self.reading = data is not None
        self.data = data if self.reading else bytearray()
        self.cursor = self.word = self.have = self.total = 0

    def field(self,value,lo,hi):
        need(0<=lo<=hi<=MAX,"range")
        w = (hi-lo).bit_length()
        self.total += w
        if self.reading:
            while self.have<w:
                need(self.cursor<len(self.data),"short")
                self.word |= self.data[self.cursor]<<self.have
                self.have += 8
                self.cursor += 1
            value = lo+(self.word & ((1<<w)-1))
            self.word >>= w
            self.have -= w
        else:
            need(lo<=value<=hi,"encoder bound")
            self.word |= (value-lo)<<self.have
            self.have += w
            while self.have>=8:
                self.data.append(self.word & 255)
                self.word >>= 8
                self.have -= 8
        need(lo<=value<=hi,"noncanonical")
        return value

    def finish(self):
        if self.reading:
            need(self.cursor==len(self.data) and self.word==0,"padding")
        elif self.have:
            self.data.append(self.word)
        return bytes(self.data)


def span(u,v,counts):
    low = high = 0
    for a,b,n in zip(u,v,counts,strict=True):
        low += max(0,a+b-n)
        high += min(a,b)
    return low,high


def transform(c,kind,bits,conditional=True):
    total = c.label[N]
    if kind==BASE:
        remaining = c.n
        for a in range(c.k-1):
            total[a] = bits.field(total[a],0,remaining)
            remaining -= total[a]
        if not bits.reading:
            need(total[-1]==remaining,"total")
        total[-1] = remaining
        c.set(N,N,c.n)
    for i in COLUMNS[kind]:
        for a,n in enumerate(total):
            c.label[i][a] = bits.field(c.label[i][a],0,n)
        size = sum(c.label[i])
        c.set(i,i,size)
        c.set(N,i,size)
    forced = 0
    for i,j in block_pairs(kind):
        if conditional:
            lo,hi = span(c.label[i],c.label[j],total)
        else:
            lo,hi = span([c.gram[i][i]],[c.gram[j][j]],[c.n])
        forced += lo==hi
        c.set(i,j,bits.field(c.gram[i][j],lo,hi))
    return bits.finish(),forced


def parent(packets,kind):
    if kind==BASE:
        return ZERO
    parents = (BASE,LAG,ACTION) if kind==CROSS else (BASE,)
    need(all(j in packets for j in parents),"prerequisite")
    return sha256(b"".join(packets[j] for j in parents)).digest()


def encode(table):
    packets,metrics = {},[]
    for k in range(4):
        bits = Bits()
        raw,forced = transform(table,k,bits)
        plain = Bits()
        other,_ = transform(table,k,plain,False)
        header = FRAME.pack(VERSION,table.k,table.slot,k,table.n,parent(packets,k),len(raw))
        msg = header+raw
        packets[k] = msg
        metrics.append(dict(size=len(msg),bits=bits.total,fixed=forced,
                            compressed=len(header)+len(zlib.compress(raw,9)),
                            marginal=len(header)+len(other),marginal_bits=plain.total,
                            digest=sha256(msg).hexdigest()))
    return packets,metrics


class Receiver:
    def __init__(self,k,slot,expected):
        need(k in K.values() and 0<=slot<4 and len(expected)==4,"receiver")
        self.k,self.slot,self.expected = k,slot,expected
        self.pending,self.accepted = {},{}
        self.table = None

    def take(self,msg):
        need(FRAME.size<=len(msg)<=65536,"length")
        magic,k,s,kind,n,ref,size = FRAME.unpack_from(msg)
        need((magic,k,s)==(VERSION,self.k,self.slot) and 0<=kind<4 and 0<n<=MAX,"identity")
        need(len(msg)==FRAME.size+size and sha256(msg).hexdigest()==self.expected[kind],"commitment")
        if kind in self.accepted or kind in self.pending:
            need(msg==self.accepted.get(kind,self.pending.get(kind)),"duplicate")
            return False
        waiting = dict(self.pending)
        waiting[kind] = msg
        ready = dict(self.accepted)
        # Publish the working copy only after every currently decodable part checks.
        if self.table is None:
            work = Counts.empty(k,s,n)
        else:
            t = self.table
            work = Counts(k,s,t.n,[r.copy() for r in t.gram],[r.copy() for r in t.label])
        for j in range(4):
            if j not in waiting or (j and BASE not in ready) or (j==CROSS and len(ready)!=3):
                continue
            data = waiting.pop(j)
            _,_,_,_,rows,key,_ = FRAME.unpack_from(data)
            need(key==parent(ready,j) and (j==BASE or rows==work.n),"parent")
            if j==BASE:
                work.n = rows
            transform(work,j,Bits(data[FRAME.size:]))
            ready[j] = data
        self.accepted,self.pending = ready,waiting
        if BASE in ready:
            self.table = work
        return True

    def read(self,state):
        need(state in range(4),"state")
        required = {BASE} | ({LAG} if state&1 else set()) | ({ACTION} if state&2 else set())
        if state==3:
            required.add(CROSS)
        need(not self.pending and set(self.accepted)==required,"incomplete")
        return self.table


def work(raw,reverse=False):
    k,s,episodes = parse(raw)
    start = cpu()
    table = measure(k,s,episodes,reverse)
    t = cpu()
    direct = table.brute_bytes()
    packets,report = encode(table)
    u = cpu()
    receiver = Receiver(k,s,[m["digest"] for m in report])
    for j in ((3,2,1,0) if reverse else range(4)):
        need(receiver.take(packets[j]) and not receiver.take(packets[j]),"once")
    need(direct==receiver.read(3).brute_bytes(),"full")
    v = cpu()
    summary = dict(k=k,slot=s,rows=table.n,trials=len(episodes),input=len(raw),src=sha256(raw).hexdigest(),
                   payloads=report,dense=len(direct),deflated=len(zlib.compress(direct,9)),
                   reference=sha256(direct).hexdigest())
    return b"".join(packets.values()),summary,[t-start,u-t,v-u]


def unpack(data):
    messages = []
    pos = 0
    for j in range(4):
        need(len(data)>=pos+FRAME.size,"header")
        head = FRAME.unpack_from(data,pos)
        end = pos+FRAME.size+head[-1]
        need(head[3]==j and end<=len(data),"collection")
        messages.append(data[pos:end])
        pos = end
    need(pos==len(data),"trailing")
    return messages


if __name__=="__main__":
    from pathlib import Path
    secret = Path(sys.argv[1]).read_bytes()
    out,doc,cost = work(secret,bool(int(sys.argv[3])))
    with Path(sys.argv[2]).open("xb") as stream:
        stream.write(out)
    print(json.dumps(dict(summary=doc,timing=cost),separators=(",",":")))
