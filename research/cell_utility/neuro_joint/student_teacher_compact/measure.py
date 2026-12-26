"""Compare two native online readers with the frozen integer decisions and independent array ranks."""
import ctypes
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from ..student_teacher_evidence import measure as old
from . import native as n

c,e,r,check = n.c,n.e,old.r,n.check
N,HERE = c.N,n.HERE
FILES = ("lower.json","codec.py","test_codec.py","compact.rs.in","native.py","test_native.py",
         "measure.py","test_measure.py","../student_teacher_evidence/results.json",
         "../student_teacher_evidence/measure.py","../student_teacher_evidence/steps.hepta.in")


def identity():
    return {name:n.digest((HERE/name).read_bytes()) for name in FILES}


def verify_hia(model,kernel):
    valid = invalid = 0
    for code in (*range(8),255):
        packet = e.STEP.pack(n.tag(model),1,0,0,code)
        status,reply = kernel.direct(packet,e.ANSWER.size)
        if code in model.alphabet:
            check(status==0 and e.ANSWER.unpack(reply)==(0,model.layer.bias[code]))
            valid += 1
        else:
            check(status==102)
            invalid += 1
    frame = e.STEP.pack(n.tag(c.models()[1-model.id]),1,0,0,0)
    check(kernel.direct(frame,e.ANSWER.size)[0]==100)
    for code in model.alphabet:
        packet = e.HEAD.pack(n.tag(model),N,0,0)+bytes([code])*N
        check(kernel.direct(packet,N+8)==(0,e.reference(model.layer,packet[20:],0,0)))
        valid += 1
    return dict(valid=valid,invalid=invalid+1)


def raw_hia(model,kernel,codes):
    # At the event boundary the only carried application data is this serialized state.
    call = kernel.function
    tag = n.tag(model)
    scratch = ctypes.create_string_buffer(8)
    out = ctypes.create_string_buffer(e.ANSWER.size)
    decisions,totals,firsts = bytearray(),bytearray(),[]
    start = r.now()
    for off in range(0,len(codes),N):
        state = c.save_score(model,0,0,0)
        for ordinal,code in enumerate(codes[off:off+N],1):
            total,used,first = c.read_score(model,state)
            check(used+1==ordinal)
            payload = e.STEP.pack(tag,1,used,total,code)
            check(call(payload,e.STEP.size,out,e.ANSWER.size,scratch,8)==0)
            positive,score = e.ANSWER.unpack(out.raw)
            check(positive in (0,1))
            if positive and first==0:
                first = ordinal
            state = c.save_score(model,score,ordinal,first)
            decisions.append(positive)
            totals.extend(e.TAIL.pack(score))
        firsts.append(c.read_score(model,state)[2])
    meter = r.timing(start)
    return bytes(decisions),bytes(totals),firsts,meter


def raw_rust(model,kernel,codes):
    call = kernel.advance
    mode = model.id
    decisions,states,finals = bytearray(),bytearray(),[]
    start = r.now()
    for off in range(0,len(codes),N):
        state = mode.to_bytes(6,"little")
        for ordinal,code in enumerate(codes[off:off+N],1):
            value = call(mode,int.from_bytes(state,"little"),ordinal,code)
            check(value>>48 in (0,1))
            state = (value&n.MASK).to_bytes(6,"little")
            decisions.append(value>>48)
            states.extend(state)
        finals.append(state)
    meter = r.timing(start)
    return bytes(decisions),bytes(states),finals,meter


def compare(model,kernel,codes,truth,totals,archive,firsts,finals):
    # Recompute statistics by slices. Truth is only used off the online path.
    check(len(codes)==len(truth)==len(totals)//8==len(archive)//6==len(firsts)*N==len(finals)*N)
    start = r.now()
    table = np.asarray(c.CHOOSE,dtype=np.int64)
    required = old.first(old.rows(truth))
    check(required.tolist()==firsts)
    count = r.BATCH*N
    for off in range(0,len(codes),count):
        raw = codes[off:off+count]
        full = r.prefix(raw)
        h = full[:,model.alphabet]
        steps = np.arange(1,N+1,dtype=np.int64)
        check((h.sum(axis=1).reshape(-1,N)==steps).all())
        by_counts = h@np.array([model.layer.bias[k] for k in model.alphabet],dtype=np.int64)
        check(by_counts.astype("<u8").tobytes()==totals[8*off:8*(off+count)])
        observations = old.rows(truth[off:off+count])
        earliest = np.minimum.accumulate(np.where(observations,steps,N+1),axis=1).reshape(-1)
        slots = np.where(earliest>N,0,earliest-model.first+1)
        check(((slots>=0)&(slots<model.slots)).all())
        bars = h.cumsum(axis=1)+np.arange(5,dtype=np.int64)
        rank = sum(table[k,bars[:,k]] for k in range(5))
        expected = ((rank*model.slots+slots)*2+model.id).astype("<u8")
        encoded = expected.view(np.uint8).reshape(-1,8)[:,:6].tobytes()
        check((expected<2**48).all() and encoded==archive[6*off:6*(off+count)])
        for j,last in enumerate(h[N-1::N]):
            index = off//N+j
            state = finals[index]
            check(c.unpack(model,state)==(tuple(map(int,last)),firsts[index]))
            word = int.from_bytes(state,"little")
            check(kernel.verify(model.id,word)==word)
    meter = r.timing(start)
    return dict(events=len(codes),streams=len(finals),positive=sum(truth),first_crossed=int((required>0).sum()),
                score_bytes=model.bytes,archive_bytes=c.ARCHIVE_BYTES,restored_final=len(finals),
                references=sha256(truth).hexdigest(),first_digest=n.digest(required.astype("<u2").tobytes()),
                score_digest=n.digest(totals),archive_digest=n.digest(archive),
                hia=dict(calls=len(codes),payload_input=len(codes)*e.STEP.size,payload_output=len(codes)*e.ANSWER.size),
                rust=dict(calls=len(codes),argument_bytes=len(codes)*4*8,returned_bytes=len(codes)*8)),meter


def run(chain,hepta,compiler,path):
    files = identity()
    locked = json.loads((e.HERE/"results.json").read_bytes())
    check(locked["files"]==old.identity())
    source,labels = r.read(path)
    # The preceding projection emits pairs of pre-feedback and feedback streams.
    check(c.MODES==tuple(c.p.events.b.MODES))
    results,times = {},{}
    start = r.now()
    with n.rust() as (kernel,build):
        rust_build = r.timing(start)
        for model in c.models():
            mode = c.MODES[model.id]
            codes = old.rows(source)[model.id::2].tobytes()
            truth = old.rows(labels)[model.id::2].tobytes()
            start = r.now()
            with n.hia(chain,hepta,compiler,model) as op:
                hia_build = r.timing(start)
                checks = verify_hia(model,op)
                hia,totals,firsts,ht = raw_hia(model,op,codes)
                check(hia==truth)
                info = op.info
            rust,states,finals,rt = raw_rust(model,kernel,codes)
            check(rust==truth)
            data,elapsed = compare(model,kernel,codes,truth,totals,states,firsts,finals)
            results[mode] = dict(hia_source=info,checks=checks,measured=data)
            times[mode] = dict(hia_compile=hia_build,hia_steps=ht,rust_steps=rt,compare=elapsed)
    check(files==identity())
    return dict(files=files,rust=build,modes=results),dict(rust_compile=rust_build,modes=times)


if __name__=="__main__":
    chain,hepta,compiler,data,clock = map(Path,sys.argv[1:])
    output,elapsed = run(chain,hepta,compiler,data)
    with clock.open("x") as handle:
        print(json.dumps(elapsed,indent=2,sort_keys=True),file=handle)
    print(json.dumps(output,indent=2,sort_keys=True))
