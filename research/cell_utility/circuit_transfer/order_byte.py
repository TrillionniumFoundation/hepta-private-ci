"""Compare uint32 and byte priorities, under identical batches of public requests."""
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import process_time_ns
from collections import defaultdict
import json
import sys
import struct
import numpy as np

import order_native as h
from order_repeat import check

FIELDS = np.dtype([("row","u1"),("mask","<u4")])
SHIFTS = np.arange(32,dtype=np.uint32)


def reorder(matrix):
    # Stable sort ascending after reversing the label axis. Lower id wins each equal score.
    check(len(matrix)==h.SIZE)
    order = np.argsort(h.words(matrix)[:,::-1],axis=1,kind="stable")
    scores = np.empty((33,32),dtype=np.uint8)
    np.put_along_axis(scores,31-order,np.arange(32,dtype=np.uint8)[None,:],axis=1)
    return scores.tobytes()


def numpy_call(msg,cap):
    bad = lambda k:(k,bytes([165])*cap)
    if not 1<=cap<=512 or len(msg)!=4225+cap*5 or msg[0]!=2:
        return bad(1)
    q = np.frombuffer(msg,dtype=FIELDS,count=cap,offset=4225)
    if q["row"].max()>32 or q["mask"].min()==0:
        return bad(2)
    active = (q["mask"][:,None]>>SHIFTS)&1
    x = np.frombuffer(msg,dtype="<u4",count=1056,offset=1).reshape(33,32)
    points = np.where(active,x[q["row"]].astype(np.int64),-1)
    return 0,points.argmax(axis=1).astype(np.uint8).tobytes()


def priority_call(msg,cap):
    bad = lambda k:(k,bytes([165])*cap)
    if not 1<=cap<=512 or len(msg)!=1057+cap*5 or msg[0]!=3:
        return bad(1)
    result = bytearray()
    for p,mask in struct.iter_unpack("<BI",msg[1057:]):
        if not mask or p>32:
            return bad(2)
        start = 1+32*p
        best = -1
        while mask:
            lo = mask&-mask
            j = lo.bit_length()-1
            value = msg[start+j]
            if value>best:
                best,index = value,j
            mask ^= lo
        result.append(index)
    return 0,bytes(result)


def compare(calls,samples):
    timings = {k:[] for k in calls}
    order = list(calls)
    for i in range(2*len(order)):
        for tag in order:
            fn = calls[tag]
            items = samples[tag]
            start = process_time_ns()
            for msg,n,expected in items:
                check(fn(msg,n)==(0,expected))
            timings[tag].append(process_time_ns()-start)
        order = order[1:]+order[:1]
    return dict(median={k:median(v) for k,v in timings.items()},ns=timings)


def short_frame(msg,cache):
    table = msg[1:4225]
    if table not in cache:
        cache[table] = reorder(table)
    return b"\3"+cache[table]+msg[4225:]


def run(root,compiler,folder,tele):
    with TemporaryDirectory() as tmp:
        one,base = h.compile_head(root,compiler,Path(tmp),120,
                      generator=lambda _:(h.HERE/"order_transition.hia").read_bytes())
        two,build = h.compile_head(root,compiler,Path(tmp),121,
                      generator=lambda _:(h.HERE/"order_byte.hia").read_bytes())
        keep = defaultdict(list)
        values = h.execute(one,folder,tele,keep)
        receipt = json.loads((h.HERE/"order_native.json").read_bytes())
        check(dict(values,build=base,boundary=h.checks(one))==receipt)
        ordinary = keep["predict"]
        sample = ordinary[0][0]
        check(numpy_call(sample,0)[0]==1)
        for malformed,n in [(b"",1),(b"\3"+bytes(1056),0),(b"\2"+bytes(1061),1),
                            (b"\3"+bytes(1061),1),(b"\3"+bytes(1056)+bytes([33,1,0,0,0]),1),
                            (b"\3"+bytes(1056)+bytes(5*513),513)]:
            check(two.call(malformed,n)==priority_call(malformed,n))
        prep = []
        for _ in range(7):
            start = process_time_ns()
            cache = {}
            small = [(short_frame(msg,cache),n,out) for msg,n,out in ordinary]
            prep.append(process_time_ns()-start)
        calls = dict(count_hia=one.call,byte_hia=two.call,python=h.reference,
                     numpy=numpy_call,active=priority_call)
        samples = {k:small if k in ("byte_hia","active") else ordinary for k in calls}
        clock = compare(calls,samples)
        actual = []
        for items in (ordinary,small):
            actual.append(sum(len(msg)+n for msg,n,_ in items))
        report = dict(build=build,frames=len(ordinary),unique=len(cache),bytes=actual,
                      choices=sum(n for _,n,_ in small))
        clock["compile_frames_ns"] = prep
        return report,clock


if __name__=="__main__":
    res,clock = run(*map(Path,sys.argv[1:]))
    print(h.t.wire(res),end="")
    print(h.t.wire(clock),end="",file=sys.stderr)
