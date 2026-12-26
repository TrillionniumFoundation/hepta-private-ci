"""Compare ordered HIA output, Rust limb sums, and exact first stopping times."""
import ctypes
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from . import rust as r

e,s,HERE,check = r.e,r.s,r.HERE,r.check
FILES = ("measure.py","test_measure.py","test_coverage.py","replay.json")
N = s.LIMIT
LOOKS = s.a.LOOKS


def identity():
    return {name:r.digest((HERE/name).read_bytes()) for name in FILES}


def rows(data):
    if isinstance(data,bytes):
        data = np.frombuffer(data,dtype=np.uint8)
    return data.reshape(-1,N)


def first(decisions):
    return np.where(decisions.any(axis=1),1+decisions.argmax(axis=1),0)


def differences(proposed,truth):
    y = rows(truth).astype(bool)
    x = rows(proposed).astype(bool)
    check(x.shape==y.shape)
    f,g = first(x),first(y)
    return dict(positive=int(x.sum()),false_positive=int((x&~y).sum()),
                false_negative=int((~x&y).sum()),crossed=int((f!=0).sum()),
                first_disagree=int((f!=g).sum()),crossed_too_soon=int(((f>0)&((f<g)|(g==0))).sum()),
                crossed_too_late=int(((g>0)&((g<f)|(f==0))).sum()),
                checkpoints={str(k):int((x[:,k-1]!=y[:,k-1]).sum()) for k in LOOKS})


def reference_metrics(codes,truth):
    check(len(codes)==len(truth) and len(codes)%N==0)
    start = r.now()
    result = bytearray()
    peak = sum_end = 0
    for off in range(0,len(codes),N):
        num = den = 1
        for code in codes[off:off+N]:
            f = s.a.FACTORS[code]
            num *= f.numerator
            den *= f.denominator
            result.append(num>=s.a.BUDGET*den)
        size = (num.bit_length()+7)//8+(den.bit_length()+7)//8
        peak = max(peak,size)
        sum_end += size
    clock = r.timing(start)
    check(result==truth)
    return dict(peak_pair_bytes=peak,end_pair_bytes=sum_end,decisions=differences(truth,truth)),clock


def wire(calls,n):
    return dict(calls=calls,events=n,input_bytes=calls*e.HEAD.size+n,output_bytes=calls*e.TAIL.size+n)


def score_batch(kernel,layer,codes,truth,expected_digest):
    check(len(codes)==len(truth) and len(codes)%N==0 and kernel.calls==0)
    clock = {}
    start = r.now()
    flags = bytearray()
    ends = bytearray()
    for off in range(0,len(codes),N):
        frame = e.frame(layer.bits,codes[off:off+N])
        code,reply = kernel.direct(frame,N+8)
        check(code==0)
        flags.extend(reply[:N])
        ends.extend(reply[N:])
    clock["guarded_calls"] = r.timing(start)
    clock["guarded_calls"]["inside_ctypes_ns"] = kernel.ticks
    calls = len(codes)//N
    check(calls==kernel.calls)
    start = r.now()
    used = np.tile(np.arange(1,N+1,dtype=np.uint64),r.BATCH)
    f = np.frombuffer(flags,dtype=np.uint8)
    final = np.frombuffer(ends,dtype="<u8")
    protected = f.copy()
    near = np.empty(len(codes),dtype=np.bool_)
    floor = np.empty(len(codes),dtype=np.bool_)
    stream = sha256()
    for off in range(0,len(codes),N*r.BATCH):
        idx = slice(off,off+N*r.BATCH)
        counts = r.prefix(codes[idx])
        n = used[:len(counts)]
        sums = counts.astype(np.uint64)@np.array(layer.bias,dtype=np.uint64)
        goal = n*np.uint64(layer.unit)+np.uint64(layer.threshold)
        marks = np.where(sums>goal,s.YES,np.where(sums+n<=goal,s.NO,s.RECHECK))
        check(np.array_equal(f[idx],marks))
        check(np.array_equal(sums[N-1::N],final[off//N:off//N+len(n)//N]))
        stream.update(sums.astype("<u8").tobytes())
        for j in np.flatnonzero(marks==s.RECHECK):
            protected[off+j] = layer.exact(counts[j].tolist())
        near[idx] = (counts@np.asarray(layer.nearest,dtype=np.int64))>=layer.rounded
        floor[idx] = sums>=goal
    clock["reference_and_fallback"] = r.timing(start)
    check(protected.tobytes()==truth and stream.hexdigest()==expected_digest)
    ambiguous = f==s.RECHECK
    used_rows = rows(ambiguous).sum(axis=1)
    output = dict(**wire(calls,len(codes)),fallback=int(ambiguous.sum()),streams_affected=int((used_rows>0).sum()),
                  largest_per_stream=int(used_rows.max()),flags=r.digest(flags),totals=stream.hexdigest(),
                  guarded=differences(protected,truth),floor=differences(floor,truth),nearest=differences(near,truth))
    return output,clock


def one_at_time(kernel,layer,codes,truth,expected,peak_pair):
    call = kernel.function
    out = ctypes.create_string_buffer(e.ANSWER.size)
    scratch = ctypes.create_string_buffer(8)
    magic = e.tag(layer.bits)
    decisions = bytearray()
    flags = bytearray()
    first_indices = []
    packed = sha256()
    prefix_digest = sha256()
    fallback = 0
    start = r.now()
    for off in range(0,len(codes),N):
        counts = [0]*7
        previous = initial = 0
        for used,code in enumerate(codes[off:off+N]):
            frame = e.STEP.pack(magic,1,used,previous,code)
            check(call(frame,e.STEP.size,out,e.ANSWER.size,scratch,8)==0)
            status,previous = e.ANSWER.unpack(out.raw)
            counts[code] += 1
            flags.append(status)
            prefix_digest.update(e.TAIL.pack(previous))
            if status==s.RECHECK:
                fallback += 1
                status = layer.exact(counts)
            decisions.append(status)
            if status and not initial:
                initial = used+1
        packed.update(e.STATE.pack(*counts,previous,initial))
        first_indices.append(initial)
    clock = r.timing(start)
    check(decisions==truth and r.digest(flags)==expected["flags"] and expected["fallback"]==fallback)
    check(prefix_digest.hexdigest()==expected["totals"] and first(rows(truth)).tolist()==first_indices)
    check(e.STATE.size<peak_pair)
    return dict(**wire(len(codes),len(codes)),packed_state_bytes=e.STATE.size,end_states=packed.hexdigest(),
                flags=r.digest(flags),totals=prefix_digest.hexdigest(),fallback=fallback,
                guarded=differences(bytes(decisions),truth)),clock


def run(chain,hepta,compiler,data):
    files = identity()
    codes,truth = r.read(data)
    replay = json.loads((HERE/"replay.json").read_bytes())
    check(replay["files"]==r.identity() and replay["replay"]["vectors"]==len(codes))
    reference,exact_time = reference_metrics(codes,truth)
    times = dict(integer=exact_time,hia={})
    records = {}
    for bits in s.SCALES:
        layer = s.create(bits)
        key = str(bits)
        start = r.now()
        with e.compile_hia(chain,hepta,compiler,bits) as kernel:
            build = r.timing(start)
            exercise = e.exercise(kernel,bits)
            result,batch = score_batch(kernel,layer,codes,truth,replay["replay"]["totals"][key])
            records[key] = dict(compile=kernel.info,exercise=exercise,batch=result)
            times["hia"][key] = dict(compile=build,batch=batch)
            if bits==s.MAIN:
                single,elapsed = one_at_time(kernel,layer,codes,truth,result,reference["peak_pair_bytes"])
                records[key]["online"] = single
                times["hia"][key]["online"] = elapsed
    check(identity()==files and replay["files"]==r.identity())
    return dict(files=files,integer=reference,hia=records),times


if __name__=="__main__":
    chain,hepta,compiler,data,clock = map(Path,sys.argv[1:])
    summary,meter = run(chain,hepta,compiler,data)
    with clock.open("x") as handle:
        print(json.dumps(meter,sort_keys=True,indent=2),file=handle)
    print(json.dumps(summary,sort_keys=True,indent=2))
