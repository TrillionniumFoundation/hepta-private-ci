"""Two pinned HIA kernels behind an inherited local pipe. No network listener."""
from contextlib import contextmanager
import ctypes as ct
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

from compact import D, identity, solve
from count_gate import arguments, kernel, pack
from evaluate_compact import locked
from native_head import call, wire
from native_residual import PINS
from pipe_model import ANSWER, HELLO, REQUEST, Learner, Op, serve
from prefix import ACTIONS, HERE, require


@contextmanager
def build(chain,upstream,boot,checkout,record):
    probe = checkout/"hia_residual_probe.py"
    require(sha256(probe.read_bytes()).hexdigest()==PINS[probe.name],"compiler helper")
    sys.path.insert(0,str(checkout))
    import hia_residual_probe as compiler
    _,exe,_ = compiler.pinned_source(chain,upstream,boot/"native-compiler")
    with TemporaryDirectory() as t:
        libraries = []
        for name in ("bounded_head","sparse_counts"):
            base = Path(t)/name
            base.mkdir()
            raw = (HERE/(name+".hepta")).read_bytes()
            lib,info = compiler.build_kernel(raw,exe,base)
            require(not info["fallback_used"] and not info["python_emitter_used"], "native")
            record[name] = dict(info,source_sha256=sha256(raw).hexdigest())
            libraries.extend((str(lib),info["artifact_sha256"]))
        yield libraries


class Native:
    def __init__(self,head,h_pin,count,c_pin):
        for p,h in ((head,h_pin),(count,c_pin)):
            require(sha256(Path(p).read_bytes()).hexdigest()==h, "native build")
        self.forward = kernel(head,"f0")
        self.counter = kernel(count,"f0")

    def infer(self,w,x):
        # The two unused value/risk channels are zero. No calibrated risk or delegation.
        params = np.vstack((w.T,np.zeros((2,D),dtype=np.int64)))
        scores,flags = call(self.forward,wire(params,x[None,:-1],0),1,len(params))
        require(not flags[0] and not scores[0,-2:].any(),"unused channels")
        return int(scores[0,:-2].argmax())

    def count(self,x,y,m):
        size = 2*D*(D+m)
        params,verify = arguments(pack(x,y,m),size)
        require(self.counter(*params)==0,"native update")
        data = ct.string_at(params[2],size)
        verify(data)
        return np.frombuffer(data,dtype="<u2").reshape(D+m,D).astype(np.int64)


def worker(d,libs):
    source,sink = sys.stdin.buffer,sys.stdout.buffer
    run = locked()[d]
    tag,m,version = HELLO.unpack(source.read(HELLO.size))
    require(tag==b"LCL1" and m==len(ACTIONS[d]) and
            version.hex()==run["manifest"]==identity(d,run["columns"]),"manifest")
    start = source.read((D+m)*D*2)
    require(len(start)==(D+m)*D*2,"prior length")
    prior = np.frombuffer(start,dtype="<u2").reshape(D+m,D).astype("<i8")
    require(sha256(solve(prior).tobytes()).hexdigest()==run["digest"]["prior"], "prior")
    learner = Learner(prior,Native(*libs))
    serve(learner,source,sink)


class Transport:
    def __init__(self,p,d,cols,prior):
        self.proc = p
        self.sent = self.received = 0
        m = len(ACTIONS[d])
        require(prior.shape==(D+m,D) and prior.min()>=0 and prior.max()<=65535, "prior")
        packet = HELLO.pack(b"LCL1",m,bytes.fromhex(identity(d,cols)))+prior.astype("<u2").tobytes()
        self.write(packet)

    def write(self,packet):
        require(self.proc.stdin.write(packet)==len(packet),"pipe write")
        self.proc.stdin.flush()
        self.sent += len(packet)

    def send(self,op,key=0,index=0,body=b""):
        self.write(REQUEST.pack(op,key,index,len(body))+body)
        raw = self.proc.stdout.read(ANSWER.size)
        require(len(raw)==ANSWER.size,"learner exit")
        self.received += len(raw)
        kind,generation,choice,digest = ANSWER.unpack(raw)
        require(kind==op,"ack")
        return generation,choice,digest


@contextmanager
def connect(d,cols,prior,libraries):
    cmd = [sys.executable,"-B",str(HERE/"pipe_native.py"),d,*libraries]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as child:
        try:
            channel = Transport(child,d,cols,prior)
            yield channel
            channel.send(Op.EXIT)
            child.stdin.close()
            require(child.wait(timeout=15)==0,"learner")
        finally:
            if child.poll() is None:
                child.terminate()


if __name__=="__main__":
    try:
        worker(sys.argv[1],sys.argv[2:])
    except (ValueError,IndexError,EOFError,ArithmeticError):
        sys.exit(2)
