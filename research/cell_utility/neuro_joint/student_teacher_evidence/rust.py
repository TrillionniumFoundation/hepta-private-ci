"""Decompose the nonnegative shifted weights, then read every cumulative count vector with CellHeadV1."""
from hashlib import sha256
import json
from pathlib import Path
import resource
import subprocess
import sys
from time import perf_counter_ns,process_time_ns

import numpy as np

from prefix import Q,encoded,root
from . import engine as e,events as source

HERE,s,check = e.HERE,e.s,e.check
BITS = 16
MASK = (1<<BITS)-1
VECTOR = Q//s.LIMIT
BATCH = 32
FILES = ("steps.hepta.in","engine.py","test_engine.py","coverage.json","rust.py","test_rust.py",
         "../student_teacher_sharing/native.py","../student_teacher_sharing/selection.json","../../prefix.py")


def digest(data):
    return sha256(data).hexdigest()


def identity():
    return {name:digest((HERE/name).read_bytes()) for name in FILES}


def read(path):
    locked = json.loads((HERE/"coverage.json").read_bytes())
    check(locked["files"]==source.identity())
    size = locked["records"]*s.LIMIT
    check(size==6291456 and path.stat().st_size==2*size)
    payload = path.read_bytes()
    codes,truth = payload[:size],payload[size:]
    check(digest(codes)==locked["inputs"] and digest(truth)==locked["truth"])
    return codes,truth


def model():
    check(Q==1<<24 and s.LIMIT*VECTOR==Q)
    rows,layout = [],{}
    for bits in s.SCALES:
        layer = s.create(bits)
        words = (max(layer.bias).bit_length()+BITS-1)//BITS
        layout[bits] = range(len(rows),len(rows)+words)
        for k in range(words):
            rows.append([((v>>(BITS*k))&MASK)*s.LIMIT for v in layer.bias]+[0])
    check(2<=len(rows)<=16 and max(max(row) for row in rows)<2*Q)
    return rows,layout


def prefix(codes):
    check(0<len(codes)<=s.LIMIT*BATCH and len(codes)%s.LIMIT==0)
    idx = np.frombuffer(codes,dtype=np.uint8).reshape(-1,s.LIMIT)
    check(idx.max()<7)
    return np.eye(7,dtype=np.int64)[idx].cumsum(axis=1).reshape(-1,7)


def recover(logits,layout,counts):
    check(logits.shape==(len(counts),sum(map(len,layout.values()))))
    check(0<=logits.min()<=logits.max()<=MASK*s.LIMIT)
    decoded = {}
    unsigned = counts.astype(np.uint64)
    for bits,cols in layout.items():
        layer = s.create(bits)
        total = np.zeros(len(counts),dtype=np.uint64)
        for i,column in enumerate(cols):
            term = logits[:,column].astype(np.uint64)
            check(term.max()<=np.uint64(s.U64>>(BITS*i)))
            delta = term<<(BITS*i)
            check((delta<=np.uint64(s.U64)-total).all())
            total += delta
        by_counts = unsigned@np.array(layer.bias,dtype=np.uint64)
        check(np.array_equal(total,by_counts))
        decoded[bits] = total
    return decoded


def call(binary,data):
    payload = encoded(data)
    child = subprocess.run([str(binary)],input=payload,capture_output=True,check=True,timeout=120)
    check(not child.stderr)
    return json.loads(child.stdout),len(payload),len(child.stdout)


def now():
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return perf_counter_ns(),process_time_ns(),round((r.ru_utime+r.ru_stime)*10**9)


def timing(start):
    return dict(zip(("wall_ns","cpu_ns","child_cpu_ns"),(a-b for a,b in zip(now(),start,strict=True)),strict=True))


def evaluate(binary,codes):
    digest_rust = digest(binary.read_bytes())
    check(digest_rust==e.sharing()["rust_binary"])
    start = now()
    rows,layout = model()
    n = s.LIMIT*BATCH
    tx = rx = 0
    heads = set()
    streams = {bits:sha256() for bits in s.SCALES}
    for offset in range(0,len(codes),n):
        counts = prefix(codes[offset:offset+n])
        payload = dict(encoder=root("anon-wire-v1"),rows=rows,features=(counts*VECTOR).tolist())
        reply,sent,received = call(binary,payload)
        tx += sent
        rx += received
        heads.add(reply["head"])
        logits = np.asarray(reply["logits"],dtype=np.int64)
        for bits,total in recover(logits,layout,counts).items():
            streams[bits].update(total.astype("<u8").tobytes())
    clock = timing(start)
    check(len(heads)==1 and digest(binary.read_bytes())==digest_rust)
    return dict(binary=digest_rust,head=heads.pop(),requests=(len(codes)+n-1)//n,
                features_per_request=n,vectors=len(codes),outputs=len(rows),
                limbs={str(k):list(v) for k,v in layout.items()},model=root(rows),
                totals={str(k):v.hexdigest() for k,v in streams.items()},max_limb_logit=MASK*s.LIMIT,
                input_bytes=tx,output_bytes=rx),clock


if __name__=="__main__":
    files = identity()
    binary,path,times = map(Path,sys.argv[1:])
    data,truth = read(path)
    report,clock = evaluate(binary,data)
    check(identity()==files)
    with times.open("x") as f:
        print(json.dumps(clock,indent=2,sort_keys=True),file=f)
    print(json.dumps(dict(files=files,replay=report),indent=2,sort_keys=True))
