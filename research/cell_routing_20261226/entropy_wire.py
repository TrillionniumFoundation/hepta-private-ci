"""Coded relay pipes. Each peer has a relay and the existing unmodified arithmetic worker."""
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock

import numpy as np

from entropy_codec import MAGIC,P,PLAIN,WIRE,decode,encode,take
from prefix import HERE,require
from quant_wire import Service,build
from vector_wire import PEERS


class Link:
    def __init__(self,p):
        self.stdin = self.stdout = self
        self.p = p
        self.buffer = b""
        self.n = 4*P
        self.counts = Counter()
        self.charges = Counter()

    def write(self,data):
        magic,i,j,self.n = PLAIN.unpack_from(data)
        require(magic in (MAGIC+16,MAGIC+272,MAGIC+64),"mode")
        wire = encode(data)
        require(decode(wire,self.n)==data and self.p.stdin.write(wire)==len(wire),"encode")
        self.counts["send_"+str(wire[16])] += 1
        self.charges["sent"] += len(wire)
        return len(data)

    def flush(self):
        self.p.stdin.flush()

    def read(self,n):
        if not self.buffer:
            packet = take(self.p.stdout,WIRE)
            require(packet and n==PLAIN.size,"incoming message")
            self.buffer = decode(packet,self.n)
            self.counts["recv_"+str(packet[16])] += 1
            self.charges["received"] += len(packet)
        require(0<n<=len(self.buffer),"read")
        part,self.buffer = self.buffer[:n],self.buffer[n:]
        return part


class Meter(Service):
    def __init__(self,links,sizes):
        super().__init__(links,sizes)
        self.base = self.total()
        self.usage = []

    def total(self):
        return sum(sum(p.charges.values()) for p in self.procs)

    def maximum(self,bits):
        return self.charge(bits)+2*len(self.procs)*(WIRE.size-PLAIN.size)

    def product(self,v,bits,center=False):
        start = self.total()
        values = super().product(v,bits,center)
        sent = self.total()-start
        require(0<sent<=self.maximum(bits),"frame bound")
        self.usage.append(sent)
        return values


@contextmanager
def serve(tr,info,times):
    with TemporaryDirectory() as t:
        root = Path(t)
        exe = root/"peer"
        start = clock()
        info["binary"] = build(exe)
        times["build"] = clock()-start
        start = clock()
        require(set(tr.source)==set(range(PEERS)),"population")
        ps,sizes,connections,ends = [],[],[],[]
        broker = None
        try:
            for i in range(PEERS):
                ix = tr.source==i
                rows = np.column_stack((tr.x[ix],tr.y[ix]))
                require(0<len(rows)<=65535 and rows.dtype==np.uint8 and rows.shape[1]==66,"rows")
                rows.tofile(root/str(i))
                sizes.append(len(rows))
            times["stage"] = clock()-start
            start = clock()
            for i in range(PEERS):
                a,b = socket.socketpair()
                connections.append(a)
                ends.append(b)
            fds = [b.fileno() for b in ends]
            broker = subprocess.Popen([sys.executable,"-B","-S",str(HERE/"entropy_codec.py"),
                                       str(root),*map(str,fds)],pass_fds=fds)
            for b in ends:
                b.close()
            from types import SimpleNamespace
            ps = [SimpleNamespace(stdin=a.makefile("wb"),stdout=a.makefile("rb"))
                  for a in connections]
            op = Meter([Link(p) for p in ps],sizes)
            times["setup"] = clock()-start
            info.update(initial=op.base,maximum={str(b):op.maximum(b) for b in (16,64)})
            yield op
            info.update(actual=op.total(),uncoded=op.bytes,rounds=op.step,
                        modes=dict(sum((p.counts for p in op.procs),Counter())),
                        directions=dict(sum((p.charges for p in op.procs),Counter())))
            for a in connections:
                a.shutdown(socket.SHUT_WR)
            for p in ps:
                require(p.stdout.read(1)==b"","exit")
            require(broker.wait(timeout=30)==0,"relay")
        finally:
            for p in ps:
                p.stdin.close()
                p.stdout.close()
            for a in connections+ends:
                a.close()
            if broker is not None:
                try:
                    broker.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    broker.kill()
                    broker.wait()
