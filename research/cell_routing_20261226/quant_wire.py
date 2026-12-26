"""A single quantized direction, independent responses, optional local mean subtraction."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from struct import Struct
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock

import numpy as np

from prefix import HERE,require
from quadratic import P,N,RIDGE
from vector_wire import HEADER,MAGIC,PEERS,receive

SCALE = Struct("<d")


def encode(v,bits):
    require(bits in (8,16,64) and v.shape==(P,) and v.dtype==np.float64 and np.isfinite(v).all(),
            "direction")
    if bits==64:
        return b"",v.astype("<f8",copy=False),v
    q = 2**(bits-1)-1
    peak = float(np.max(np.abs(v)))
    scale = peak/q if peak else 1.
    require(scale>0 and np.isfinite(scale),"scale")
    codes = np.rint(v/scale)
    require((np.abs(codes)<=q).all(),"quantization")
    return SCALE.pack(scale),codes.astype("<i"+str(bits//8)),codes*scale


def decode(payload,bits,dim):
    require(bits in (8,16,64) and len(payload)==size(dim,bits),"length")
    if bits==64:
        values = np.frombuffer(payload,"<f8")
    else:
        scale, = SCALE.unpack_from(payload)
        raw = np.frombuffer(payload,"<i"+str(bits//8),offset=8)
        require(np.isfinite(scale) and scale>0 and raw.min()>-(2**(bits-1)),"response scale")
        values = scale*raw.astype(float)
    require(np.isfinite(values).all(),"response")
    return values


def size(k,bits):
    return k*(bits//8)+(8 if bits<64 else 0)


class Service:
    def __init__(self,processes,sizes):
        self.procs = processes
        self.step = 0
        self.bytes = 0
        self.counts = np.zeros((2,P))
        self.parts = []
        for i,p in enumerate(processes):
            stats = np.frombuffer(receive(p.stdout,i,0,4*P),"<u2").astype(float).reshape(2,P)
            s,b = stats
            require(s[N]==sizes[i] and (s<=s[N]).all() and (b<=s).all() and (b<=b[N]).all(),
                    "counts")
            self.counts += stats
            ix = np.flatnonzero(s)
            self.parts.append((ix,s[ix],np.sqrt(s[ix]),s[N]))
            self.bytes += HEADER.size+4*P
        self.initial = self.bytes

    def charge(self,bits):
        return 2*sum(HEADER.size+size(len(ix),bits) for ix,*_ in self.parts)

    def product(self,v,bits,center=False):
        require(not (center and bits==64),"exact mode")
        prefix,packed,actual = encode(v,bits)
        self.step += 1
        old = self.bytes
        magic = MAGIC+bits+int(center)*256
        headers = []
        for i,p in enumerate(self.procs):
            ix = self.parts[i][0]
            data = prefix+packed[ix].tobytes()
            head = HEADER.pack(magic,i,self.step,len(data))
            headers.append(head)
            packet = head+data
            require(p.stdin.write(packet)==len(packet),"write")
            p.stdin.flush()
            self.bytes += len(packet)
        result = RIDGE*actual
        for i,p in enumerate(self.procs):
            ix,s,sd,n = self.parts[i]
            require(p.stdout.read(HEADER.size)==headers[i],"return header")
            data = p.stdout.read(size(len(ix),bits))
            values = decode(data,bits,len(ix))
            if center:
                average = float(s@actual[ix])/n
                values = sd*values+s*average
            result[ix] += values
            self.bytes += HEADER.size+len(data)
        require(self.bytes-old==self.charge(bits) and np.isfinite(result).all(),"accounting")
        return actual,result


def build(exe):
    subprocess.run(["g++","-std=c++17","-O3","-Wall","-Wextra","-Werror",
                    str(HERE/"quant_peer.cc"),"-o",str(exe)],check=True)
    return sha256(exe.read_bytes()).hexdigest()


@contextmanager
def launch(tr,info,times):
    with TemporaryDirectory() as t:
        root = Path(t)
        exe = root/"quant"
        begin = clock()
        info["binary"] = build(exe)
        times["build"] = clock()-begin
        begin = clock()
        require(set(tr.source)==set(range(PEERS)),"membership")
        sizes = []
        ps = []
        try:
            for i in range(PEERS):
                mask = tr.source==i
                rows = np.column_stack((tr.x[mask],tr.y[mask]))
                require(len(rows)<65536 and rows.dtype==np.uint8 and rows.shape[1]==66,"source")
                rows.tofile(root/str(i))
                sizes.append(len(rows))
            times["stage"] = clock()-begin
            begin = clock()
            for i in range(PEERS):
                ps.append(subprocess.Popen([exe,str(i),root/str(i)],stdin=subprocess.PIPE,
                                           stdout=subprocess.PIPE))
            service = Service(ps,sizes)
            info.update(initial=service.initial,charges={str(b):service.charge(b) for b in (8,16,64)},
                        support=[len(p[0]) for p in service.parts],rows=sizes)
            times["launch"] = clock()-begin
            yield service
            for p in ps:
                p.stdin.close()
                require(p.wait(timeout=10)==0 and p.stdout.read(1)==b"","exit")
        finally:
            for p in ps:
                if p.poll() is None:
                    p.kill()
                p.wait()
                p.stdin.close()
                p.stdout.close()
