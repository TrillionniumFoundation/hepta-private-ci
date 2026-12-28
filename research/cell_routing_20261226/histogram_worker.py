"""Run an independently encoded public slice, record live peer markers without waiting."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from random import Random
from struct import pack
import ctypes as ct
import json
import sys
from time import time_ns,perf_counter_ns,process_time_ns

IMAGE="b0bd7ae0e49038ffdae67a9cc60c45f01fcb2af939222ed60f0bd323c6da41af"
SOURCES=("17aba5c6ee452a06ab77d9a6cd5239b242a0c5c19c3ab28dd725b5bd464717c1",
         "88e23fec9a8fd187428a7d0e283a713a440eac4597252d519d8f1aefdf0bbf47")
SEEDS=range(8,32)
WORDS=672
SIZE=WORDS*8


def need(b):
    if not b:
        raise ValueError("public worker input")


def sha(b):
    return sha256(b).hexdigest()


def canonical(x):
    return json.dumps(x,separators=(",",":"),sort_keys=True,allow_nan=False).encode()


def model(i):
    rng=Random(52828000+i)
    return pack("<672d",*(rng.uniform(-.25,.25) for j in range(672)))


def rows(events):
    table={}
    for a,b,y in events:
        need(0<=min(a,b,y)<=max(a,b,y)<28)
        table.setdefault(a*256+b,Counter())[y]+=1
    data=b"".join(pack("<30Q",x,z.total(),*[z[k] for k in range(28)])
                  for x,z in sorted(table.items()))
    return len(table),data


def worker(index,part,image,path,predecessor):
    need(index in (0,1) and sha(part)==SOURCES[index] and sha(image.read_bytes())==IMAGE)
    z=json.loads(part)
    need(z["node"]==index and len(z["events"])==z["counts"][index])
    if index:
        need(predecessor["node"]==0 and predecessor["scope"]==z["scope"] and
             predecessor["seed"]==SEEDS[0] and predecessor["epoch"]==1)
    else:
        need(predecessor is None)
    f=ct.CDLL(str(image.resolve(strict=True))).f0
    f.argtypes=[ct.c_void_p,ct.c_uint64]*3
    f.restype=ct.c_uint64
    path.mkdir()
    t0=time_ns()
    start=perf_counter_ns()
    cpu=process_time_ns()
    k,payload=rows(z["events"])
    head=pack("<5Q",28,8,k,0,0)
    worksize=SIZE+64+224*(k+2)
    marker=None
    feedback=None
    result=[]
    with (path/"weights.bin").open("xb") as output:
        for i in SEEDS:
            w=model(i)
            steps=[]
            for epoch in range(1,9):
                frame=head+w+payload
                buf=ct.create_string_buffer(frame)
                dst=ct.create_string_buffer(SIZE)
                scratch=ct.create_string_buffer(worksize)
                begin=perf_counter_ns()
                need(f(buf,len(frame),dst,SIZE,scratch,worksize)==0)
                ns=perf_counter_ns()-begin
                w=dst.raw
                record=dict(state=sha(w),ns=ns)
                if marker is None:
                    marker=dict(scope=z["scope"],node=index,seed=i,epoch=epoch,state=sha(w),
                                parent=sha(canonical(predecessor)) if predecessor else None)
                    (path/"first.tmp").write_bytes(canonical(marker))
                    (path/"first.tmp").rename(path/"first.json")
                    print(canonical(marker).decode(),flush=True)
                if not index and feedback is None and (path/"peer.json").is_file():
                    raw=(path/"peer.json").read_bytes()
                    peer=json.loads(raw)
                    need(peer["scope"]==z["scope"] and peer["node"]==1 and peer["seed"]==8 and
                         peer["epoch"]==1 and peer["parent"]==sha(canonical(marker)))
                    feedback=dict(seed=i,epoch=epoch,peer=peer)
                    print("received",i,epoch,flush=True)
                steps.append(record)
            output.write(w)
            result.append(dict(seed=i,steps=steps))
    spent=process_time_ns()-cpu
    elapsed=perf_counter_ns()-start
    doc=dict(node=index,pairs=k,source=sha(part),image=IMAGE,records=result,first=marker,
             feedback=feedback,wall_ns=elapsed,cpu_ns=spent,started=t0,ended=time_ns(),
             weights=sha((path/"weights.bin").read_bytes()))
    (path/"results.json").write_bytes(canonical(doc)+b"\n")
    print(index,elapsed,spent,doc["weights"],flush=True)


if __name__=="__main__":
    a,b,c,d,e=sys.argv[1:]
    worker(int(a),Path(b).read_bytes(),Path(c),Path(d),json.loads(Path(e).read_bytes()))
