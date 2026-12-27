"""One-byte responses for six whole-family masks. All base training still runs."""
from base64 import b64decode
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from struct import iter_unpack
from time import perf_counter_ns,process_time_ns
import json
import subprocess
import sys
import zlib

import numpy as np
from . import bridge
from .commit import elapsed,pins
from .routes import HERE,CASES,PERMITS,encode,valid
from .native import inventory,executable,native
from .orders import draws,seed_for,FRESH

GATES=("original","pooled","any","each","robust","all_positive")
FILES=("FAMILY.md","family.py","family_score.py","family_report.py","test_family.py")


def extra_pins():
    return {name:sha256((HERE/name).read_bytes()).hexdigest() for name in FILES}


def mask(payload):
    n=payload[0]
    valid(1<=n<=12 and len(payload)==5*n+1)
    lane=[0,0,0]
    positive=[0,0,0]
    for serial,y,h in iter_unpack("<HBH",payload[1:]):
        t=serial//16384
        valid(t<3 and y<=1 and h<1440)
        lane[t]+=1
        positive[t]+=y
    y=sum(positive)
    test=[5*positive[j]>lane[j] for j in range(3) if lane[j]>0]
    return (1+2*(5*y>n)+4*any(test)+8*all(test)+
            16*(5*(y-1)>n)+32*(y==n))


class Masked(bridge.Leaf):
    def accept(self,payload):
        self.family_mask=mask(payload)
        super().accept(payload)

    def proposal(self,key):
        # Zeroing output cannot affect the learner's cache or its binding history.
        return bytes([super().proposal(key)[0]*self.family_mask])


@contextmanager
def receiver():
    with subprocess.Popen([sys.executable,"-B","-m",__package__+".family"],
                          stdin=subprocess.PIPE,stdout=subprocess.PIPE) as child:
        try:
            yield child
            child.stdin.write(b"\xff")
            child.stdin.flush()
            valid(child.wait(timeout=30)==0)
        finally:
            if child.poll() is None:
                child.terminate()


def action(repo,out):
    start,cpu=perf_counter_ns(),process_time_ns()
    seed=seed_for("fresh")
    parent=(HERE/"fresh_actions.json").read_bytes()
    frozen=json.loads(parent)
    valid(frozen["programs"]==pins() and frozen["seed"]==sha256(seed).hexdigest())
    valid(frozen["arms"]==list(PERMITS[:-1]))
    cases={name:[] for name in CASES}
    binary=out/"family_batch"
    executable(binary)
    with receiver() as client:
        for topic,archive in sorted(inventory(repo).items()):
            n,rows=frozen["cases"][topic]
            valid(len(archive)==n and len(rows)==FRESH)
            for d,((key,retry),earlier) in enumerate(zip(draws(n,topic,"fresh",seed),rows,strict=True)):
                valid(earlier[:2]==[sha256(bytes(key)).hexdigest(),retry])
                blocks=[archive[i] for i in key]
                fingerprint,batch=native(binary,blocks)
                valid(fingerprint==earlier[2])
                stream=bridge.prepare(blocks)
                for case,meta in CASES.items():
                    if topic!=meta[0]:
                        continue
                    _,billing_hash,encoded=earlier[3][case]
                    raw=zlib.decompress(b64decode(encoded,validate=True))
                    valid(sha256(raw).hexdigest()==billing_hash)
                    prices=np.frombuffer(raw,dtype="<u4").reshape(-1,len(bridge.BUS)+1)
                    lock=sha256()
                    receive=0
                    for arm,bill in zip(PERMITS[:-1],prices,strict=True):
                        code,labels,traffic,wire=bridge.operate(client,stream,case,arm)
                        valid(bill.tolist()==[code,*traffic])
                        q,k=divmod(code,12)
                        signals=np.frombuffer(labels,dtype=np.uint8)
                        valid(int(signals.max())<64 and np.array_equal(
                            signals&1,(batch["mask"][q]>>k)&1))
                        lock.update(bytes.fromhex(wire))
                        lock.update(labels)
                        receive+=sum(traffic[j] for j in (1,2,7,8,9,10,11,12))
                    cases[case].append([lock.hexdigest(),receive])
                if d%8==7:
                    print(topic,d+1,flush=True)
    result=dict(parent=sha256(parent).hexdigest(),scripts=extra_pins(),cases=cases,gates=GATES,
                arms=PERMITS[:-1],closure_byte=1)
    with (out/"family_actions.json").open("xb") as f:
        f.write(encode(result))
    with (out/"family_runtime.json").open("xb") as f:
        f.write(encode(elapsed(start,cpu)))


if __name__=="__main__":
    if len(sys.argv)==1:
        # This assignment exists only in the isolated receiver process.
        bridge.Leaf=Masked
        bridge.receive()
    else:
        action(Path(sys.argv[1]),Path(sys.argv[2]))
