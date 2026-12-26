"""Bounded local coordinator for the fixed quadratic problem, little endian only."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from struct import Struct
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock

import numpy as np

from prefix import HERE,require
from quadratic import N,P,RIDGE

HEADER = Struct("<IIII")
MAGIC = 0x31564348
PEERS = 26


def frame(i,step,bytes_):
    return HEADER.pack(MAGIC,i,step,bytes_)


def receive(stream,i,step,width):
    require(stream.read(HEADER.size)==frame(i,step,width),"reply header")
    buf = stream.read(width)
    require(len(buf)==width,"truncated reply")
    return buf


def compile_peer(exe):
    subprocess.run(["g++","-std=c++17","-O3","-Wall","-Wextra","-Werror",
                    str(HERE/"vector_peer.cc"),"-o",str(exe)],check=True)
    return sha256(exe.read_bytes()).hexdigest()


class Oracle:
    def __init__(self,pipes,sizes):
        self.pipes = pipes
        self.dims = []
        self.step = 0
        self.counts = np.zeros((2,P))
        self.start_bytes = 0
        for i,(_,r) in enumerate(pipes):
            data = receive(r,i,0,4*P)
            counts = np.frombuffer(data,"<u2").reshape(2,P)
            require(counts[0,N]==sizes[i] and (counts[0]<=sizes[i]).all()
                    and (counts[1]<=counts[0]).all() and (counts[1]<=counts[1,N]).all(),
                    "invalid counts")
            self.dims.append(np.flatnonzero(counts[0]))
            self.counts += counts
            self.start_bytes += HEADER.size+len(data)
        self.bytes = self.start_bytes

    def __call__(self,v):
        require(v.shape==(P,) and v.dtype==np.float64 and np.isfinite(v).all(),"vector")
        self.step += 1
        for i,(w,_) in enumerate(self.pipes):
            buf = v[self.dims[i]].astype("<f8",copy=False).tobytes()
            packet = frame(i,self.step,len(buf))+buf
            require(w.write(packet)==len(packet),"short write")
            w.flush()
            self.bytes += len(packet)
        result = RIDGE*v
        for i,(_,r) in enumerate(self.pipes):
            d = self.dims[i]
            buf = receive(r,i,self.step,8*len(d))
            result[d] += np.frombuffer(buf,"<f8")
            self.bytes += HEADER.size+len(buf)
        require(np.isfinite(result).all(),"operator response")
        return result


@contextmanager
def workers(tr,info,times):
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        exe = root/"operator"
        start = clock()
        info["binary"] = compile_peer(exe)
        times["build"] = clock()-start
        start = clock()
        require(set(tr.source)==set(range(PEERS)),"peers")
        sizes = []
        for i in range(PEERS):
            mask = tr.source==i
            rows = np.column_stack((tr.x[mask],tr.y[mask]))
            require(rows.dtype==np.uint8 and rows.shape[1]==66 and 0<len(rows)<65536,"rows")
            rows.tofile(root/str(i))
            sizes.append(len(rows))
        times["stage_rows"] = clock()-start
        ps = []
        start = clock()
        try:
            for i in range(PEERS):
                ps.append(subprocess.Popen([exe,str(i),root/str(i)],stdin=subprocess.PIPE,
                                           stdout=subprocess.PIPE))
            op = Oracle([(p.stdin,p.stdout) for p in ps],sizes)
            times["start"] = clock()-start
            info.update(rows=sizes,support=list(map(len,op.dims)),initial=op.start_bytes,
                        round_bytes=2*sum(HEADER.size+8*len(a) for a in op.dims))
            yield op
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
