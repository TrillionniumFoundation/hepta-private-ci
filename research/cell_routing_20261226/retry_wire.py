"""Inject request/reply loss at the relay boundary with real local streams and arithmetic workers."""
from contextlib import contextmanager
from pathlib import Path
import socket
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from entropy_codec import MAGIC,P,PLAIN,WIRE,encode,decode,take
from entropy_wire import Meter
from prefix import require
from quant_wire import build
from vector_wire import PEERS

EARLY = [(0,0,"r"),(2,1,"q"),(2,1,"r"),(2,1,"r"),(11,5,"q"),(23,8,"r"),
         (1,11,"r"),(23,12,"q"),(16,18,"r"),(4,21,"q"),(8,28,"r"),(25,35,"q")]
FINAL = [(4,36,"r"),(13,36,"q"),(25,36,"r")]
TRIALS = [(0,0),(11,0),(7,1),(3,2),(12,0),(8,1),(4,2),(0,3)]
RESERVE = 96089


class Denied(Exception):
    pass


class Ledger:
    def __init__(self,a,b):
        self.remaining = EARLY[:a]+FINAL[:b]
        self.used = self.sent = self.received = self.committed = 0
        self.retry = self.recoveries = self.extra = 0
        self.events = []

    def consume(self,rank,step,kind):
        if self.remaining and self.remaining[0]==(rank,step,kind):
            self.remaining.pop(0)
            charge = 33330 if step==36 else 8374
            allowed = self.used+charge<=RESERVE
            self.events.append([rank,step,kind,charge,allowed])
            if not allowed:
                raise Denied
            self.used += charge
            return True
        return False


def replay_initial(rank):
    return WIRE.pack(MAGIC,rank,0,1,0)+b"R"


class Last:
    def __init__(self,rank):
        self.rank = rank
        self.step = -1
        self.hits = 0

    def apply(self,step,key,fn):
        require(0<=step<=36 and step in (self.step,self.step+1),"sequence")
        if step==self.step:
            require(key==self.key,"conflict")
            self.hits += 1
            return self.reply
        response = fn()
        require(response,"missing reply")
        self.step,self.key,self.reply = step,bytes(key),bytes(response)
        return self.reply


class Endpoint:
    """One relay per session. Only send readouts on read, in deterministic rank order."""
    def __init__(self,rank,child,ledger):
        self.rank = rank
        self.child = child
        self.ledger = ledger
        self.last = Last(rank)
        self.a,self.b = socket.socketpair()
        self.ar,self.br = self.a.makefile("rb"),self.b.makefile("rb")
        self.pending = self.buffer = b""
        self.step = self.commits = 0
        self.charges = dict(sent=0,received=0)
        self.stdin = self.stdout = self

    def close(self):
        self.ar.close()
        self.br.close()
        self.a.close()
        self.b.close()

    def write(self,data):
        magic,i,s,n = PLAIN.unpack_from(data)
        require(i==self.rank and not self.pending and not self.buffer and
                s==self.step and s>0 and magic==MAGIC+(64 if s==36 else 16),"numerical request")
        self.pending = encode(data)
        require(decode(self.pending,n)==data,"request roundtrip")
        return len(data)

    def flush(self):
        pass

    def arithmetic(self,packet,width):
        if self.step:
            msg = decode(packet,width)
            h,i,s,n = PLAIN.unpack_from(msg)
            require(i==self.rank and s==self.step and n==width,"request")
            require(self.child.stdin.write(msg)==len(msg),"worker write")
            self.child.stdin.flush()
        else:
            require(not packet,"initial without query")
        raw = take(self.child.stdout,PLAIN)
        m,i,s,n = PLAIN.unpack_from(raw)
        require((i,s,n)==(self.rank,self.step,width),"reply binding")
        if not s:
            require(m==MAGIC,"initial header")
            self.support = sum(bool(x) for x in memoryview(raw)[16:16+2*P].cast("H"))
        else:
            require(m==h,"reply type")
        encoded = encode(raw)
        require(decode(encoded,width)==raw,"response roundtrip")
        return encoded

    def exchange(self):
        log = self.ledger
        i,k = self.rank,self.step
        width = (self.support*8 if k==36 else self.support*2+8) if k else 4*P
        require((k==0)==(not self.pending),"packet presence")
        retry = False
        has_replied = False
        while True:
            q = self.pending if k else (replay_initial(i) if retry else b"")
            if q:
                self.a.sendall(q)
                log.sent += len(q)
                if retry:
                    log.retry += len(q)
                    log.extra += len(q)
                req = take(self.br,WIRE)
                require(req==q,"request transfer")
                if log.consume(i,k,"q"):
                    retry = True
                    continue
                if not k:
                    require(req==replay_initial(i),"initial repeat")
            else:
                req = b""
            # Normalize the initial push and its explicit replay request to one cache key.
            key = req if k else replay_initial(i)
            answer = self.last.apply(k,key,lambda:self.arithmetic(req,width))
            self.b.sendall(answer)
            log.received += len(answer)
            if retry:
                log.retry += len(answer)
            if has_replied:
                log.extra += len(answer)
            has_replied = True
            received = take(self.ar,WIRE)
            require(received==answer and len(q)+len(received)<=(33330 if k==36 else 8374),"reply transfer")
            if log.consume(i,k,"r"):
                retry = True
                continue
            self.buffer = decode(received,width)
            self.charges["sent"] += len(self.pending)
            self.charges["received"] += len(received)
            log.committed += 1
            self.commits += 1
            log.recoveries += int(retry)
            self.pending = b""
            self.step += 1
            break

    def read(self,n):
        if not self.buffer:
            require(n==PLAIN.size,"read first")
            self.exchange()
        require(0<n<=len(self.buffer),"read body")
        a,self.buffer = self.buffer[:n],self.buffer[n:]
        return a


@contextmanager
def staged(tr):
    with TemporaryDirectory() as temp:
        root = Path(temp)
        binary = build(root/"peer")
        sizes = []
        for i in range(PEERS):
            ix = tr.source==i
            rows = np.column_stack((tr.x[ix],tr.y[ix]))
            require(0<len(rows)<65536 and rows.shape[1]==66 and rows.dtype==np.uint8,"data")
            rows.tofile(root/str(i))
            sizes.append(len(rows))
        yield root,binary,sizes


def launch(root,sizes,losses,fn):
    children,links = [],[]
    log = Ledger(*losses)
    success = False
    try:
        for i in range(PEERS):
            p = subprocess.Popen([root/"peer",str(i),root/str(i)],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
            children.append(p)
            links.append(Endpoint(i,p,log))
        try:
            result = fn(Meter(links,sizes))
        except Denied:
            result = None
        for p in children:
            p.stdin.close()
            require(p.wait(timeout=15)==0 and p.stdout.read(1)==b"","arithmetic shutdown")
            p.stdout.close()
        success = True
        actual = log.sent+log.received
        require(log.extra<=log.retry<=log.used and actual<=7046652,"actual bytes")
        if result:
            require(not log.remaining and all(link.commits==37 and link.last.step==36 for link in links),
                    "complete")
            require(actual-log.extra==6540889,"unchanged nominal bytes")
        return dict(losses=list(losses),events=log.events,spent=log.used,retry_packets=log.retry,extra=log.extra,total=actual,
                    uploaded=log.sent,received=log.received,committed=log.committed,
                    calls=[link.last.step+1 for link in links],hits=[link.last.hits for link in links],
                    recovered_exchanges=log.recoveries,completed_children=len(children),candidate=result)
    finally:
        for link in links:
            link.close()
        if not success:
            for p in children:
                if p.poll() is None:
                    p.kill()
                p.wait()
                p.stdin.close()
                p.stdout.close()
