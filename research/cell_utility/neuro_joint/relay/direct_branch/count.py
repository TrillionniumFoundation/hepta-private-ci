from fractions import Fraction as F
from hashlib import sha256
from itertools import product
from struct import Struct
from time import perf_counter_ns

import numpy as np

from ..direct_moments.replay import delta,tick
from ..direct_shards.wire import body,frame
from ..model import check
from .build import EXPORTS


BRANCHES = ("last","first","hash","constant")
REGIMES = ("event","task")
SIGNS = np.random.Generator(np.random.PCG64(24123127)).choice([-1.,1.],256)
FIELDS = Struct("<4H")
PARAMS = Struct("<ff")
LEVELS = 65535
UP,DOWN,ACK = range(157,160)


def reference(bits,labels):
    check(1<=len(bits)==len(labels)<=512 and max(bits)<=1 and max(labels)<=1,"bit vectors")
    records = [0,0,0,0]
    for a,b in zip(bits,labels,strict=True):
        records[2*a+b] += 1
    return FIELDS.pack(*records)


def core(program,args,outcome):
    from hepta.hia_agent_buffers import reference_observation
    values = dict(function="count_events",arguments=[dict(bytes_hex=d.hex()) for d in args])
    record = reference_observation(program,values,EXPORTS,steps=100000,heap=16*1024*1024)
    check(record["status"]=="returned" and record["values"]==[outcome[0]],"Core return")
    actual = [v["sha256"] for v in record["buffers"]]
    check(actual==[sha256(d).hexdigest() for d in (*args[:2],outcome[1])],"Core buffers")
    return record["ledger"]["steps"]


def checks(kernels,program):
    start = tick()
    ok = bad = 0
    steps = []
    initial = bytes([213])*8
    for n in (1,2,31,32,127,128,255,256,511,512):
        examples = [(bytes([a])*n,bytes([b])*n) for a,b in product(range(2),repeat=2)]
        examples.append((bytes((i>>1)&1 for i in range(n)),bytes(i&1 for i in range(n))))
        for x,y in examples:
            expected = reference(x,y)
            check(all(f.invoke(x,y,initial)==(8,expected) for f in kernels.values()),"packed lanes")
            ok += 1
        if n in (1,31,512):
            steps.append(core(program,(x,y,initial),(8,expected)))
    failures = [(b"",b"",initial),(bytes(513),bytes(513),initial),(bytes(2),bytes(1),initial)]
    for n in (1,32,512):
        a = bytes(n)
        for code in (2,3,128,255):
            b = a[:-1]+bytes([code])
            failures.extend([(a,b,initial),(b,a,initial)])
        failures.extend([(a,a,bytes(7)),(a,a,bytes(9))])
    for k,args in enumerate(failures):
        answer = (0,args[-1])
        check(all(f.invoke(*args)==answer for f in kernels.values()),"invalid input")
        if k in (2,3,12):
            steps.append(core(program,args,answer))
        bad += 1
    return dict(valid=ok,invalid=bad,core_steps=steps),delta(start,tick())


def mark(x,kind):
    if kind=="last":
        return x[:,2].astype("u1")
    if kind=="first":
        return (x[:,24]==0).astype("u1")
    if kind=="hash":
        return (x[:,64:]@SIGNS>0).astype("u1")
    check(kind=="constant","branch")
    return np.zeros(len(x),"u1")


def weighted(counts):
    total = [F(0)]*4
    for row in counts:
        n = sum(row)
        check(0<n<=512,"task size")
        for k,v in enumerate(row):
            total[k] += F(v,n)
    return [z/len(counts) for z in total]


def rates(values):
    lo,yes,hi,call = values
    p = (yes+call)/sum(values)
    a = yes/(lo+yes) if lo+yes else p
    b = call/(hi+call) if hi+call else p
    return PARAMS.unpack(PARAMS.pack(float(a),float(b)))


def fit(blocks,kind,regime,kernel):
    start = tick()
    check(regime in REGIMES and len(blocks)==8,"setting")
    totals,truth,local = [],[],[]
    diagnostics = []
    calls = native = upload = install = receipts = 0
    for node,(x,y,ids) in enumerate(blocks):
        bits = mark(x,kind)
        labels = y.astype("u1")
        slices = [ids==i for i in np.unique(ids)] if regime=="task" else [slice(None)]
        coded,parsed = [],[]
        for mask in slices:
            a,b = bits[mask].tobytes(),labels[mask].tobytes()
            t = perf_counter_ns()
            wire = kernel(a,b)
            native += perf_counter_ns()-t
            calls += 1
            row = FIELDS.unpack(wire)
            check(sum(row)==len(a),"count conservation")
            parsed.append(row)
            coded.append(wire)
        if regime=="event":
            n = len(y)
            raw = coded[0]
            current = [F(z,n) for z in parsed[0]]
        else:
            n = len(parsed)
            current = weighted(parsed)
            raw = FIELDS.pack(*(round(v*LEVELS) for v in current))
        local.append(rates(current))
        truth.append((n,current))
        diagnostics.append([sum(row[k] for row in parsed) for k in range(4)])
        if node:
            op = UP if regime=="event" else UP+3
            message = frame(op,node,n,raw,bits=16,seq=1)
            incoming = FIELDS.unpack(body(message,op,node,n,bits=16,seq=1))
            upload += len(message)
            if regime=="event":
                check(sum(incoming)==n,"size")
                received = [F(v,n) for v in incoming]
            else:
                check(abs(sum(incoming)-LEVELS)<=2,"q16")
                received = [F(v,LEVELS) for v in incoming]
        else:
            received = current
        totals.append((n,received))
    def merge(inputs):
        return [sum(n*v[k] for n,v in inputs) for k in range(4)]
    sums = merge(totals)
    p = rates(sums)
    for i in range(1,8):
        data = frame(DOWN,i,1,PARAMS.pack(*p),bits=32,seq=1)
        model = PARAMS.unpack(body(data,DOWN,i,1,bits=32,seq=1))
        check(p==model,"model install")
        install += len(data)
        result = frame(ACK,i,1,bytes([DOWN]),seq=1)
        check(body(result,ACK,i,1,seq=1)==bytes([DOWN]),"receipt")
        receipts += len(result)
    end = tick()
    actual = rates(merge(truth))
    evidence = dict(ledger=dict(upload=upload,returned=install,ack=receipts),
                    support=diagnostics,shared=list(p),local=local,empty=[sum(sums[:2])==0,sum(sums[2:])==0],
                    drift=max(abs(a-b) for a,b in zip(p,actual,strict=True)),calls=calls)
    return evidence,dict(fit=delta(start,end),kernel=native,diagnostics=delta(end,tick()))
