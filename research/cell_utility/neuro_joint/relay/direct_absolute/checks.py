"""Cross-check both native coefficient routines, the HIA Core and Python."""
from hashlib import sha256

import numpy as np

from ..direct_bitpack.checks import children
from ..direct_cache.codec import HEAD,pack
from ..direct_lexical.wire import EXP,encode
from ..direct_moments.replay import delta,tick
from ..model import check
from .build import compile_c,compile_hia
from .codec import EXPORTS,SCRATCH,TABLE,arguments,invoke,prefix


def cases():
    z = EXP.pack(*([0]*8))
    yield z+bytes(128)
    yield EXP.pack(*([-149,127]*4))+bytes([0x97])*128
    yield z+bytes([0x11])*128
    yield z+bytes([0x22])*128
    rng = np.random.default_rng(733816)
    for k in range(128):
        values = rng.normal(size=256)
        values[rng.random(size=256)<k/128] = 0
        yield encode(values,4)


def core(program,name,test,result):
    from hepta.hia_agent_buffers import reference_observation
    inputs = dict(function=name,arguments=[dict(bytes_hex=data.hex()) for data in test])
    observed = reference_observation(program,inputs,EXPORTS,steps=100000,heap=16*1024*1024)
    check(observed["status"]=="returned" and observed["values"]==[result[0]],"Core status")
    wanted = [sha256(x).hexdigest() for x in (*test[:-1],result[1])]
    check([r["sha256"] for r in observed["buffers"]]==wanted,"Core memory")
    return observed["ledger"]["steps"]


def reject(call,sample):
    try:
        call(sample)
    except ValueError:
        return
    raise ValueError("malformed code accepted")


def compare(kernels,program=None):
    modes,offsets,terminal = set(),set(),set()
    good,bad,shape,steps = 0,0,0,[]
    for j,raw in enumerate(cases()):
        data = pack(raw)
        _,wire = prefix(data)
        mode = HEAD.unpack_from(data)[2]
        modes.update((mode>>(2*i))&3 for i in range(8))
        a,b = arguments(True,raw[16:]),arguments(False,wire)
        calls = [(invoke(f.write,a),invoke(f.read,b)) for f in kernels.values()]
        bits = calls[0][0][0]
        wanted = ((bits,wire.ljust(SCRATCH,b"\0")),(bits,raw[16:]))
        check(all(x==wanted for x in calls),"bitstream")
        if program is not None and j in (0,1,20):
            steps += [core(program,"pack_lex",a,wanted[0]),core(program,"unpack_lex",b,wanted[1])]
        offsets.add(bits%8)
        terminal.add(len(wire)%8)
        good += 1
        malformed = [data[:-1],data+b"\0",data[:2]+bytes([10])+data[3:]]
        if bits%8:
            malformed.append(data[:-1]+bytes([data[-1]|128]))
        bad += len(malformed)
        for f in kernels.values():
            check(f.encode(raw)==data and f.decode(data)==raw,"round trip")
            for p in malformed:
                reject(f.decode,p)
    check(modes==set(range(4)) and terminal==offsets==set(range(8)),"coverage")
    e = EXP.pack(*([0]*8))
    records = [e+bytes([0x88])*128,e+bytes(127),EXP.pack(*([128]*8))+bytes(128)]
    malformed = [HEAD.pack(0,0,65535)+bytes(128),  # all-zero coefficients require unary codes
                 HEAD.pack(0,0,65535)+bytes([15])*128,HEAD.pack(0,0,0)+bytes(32),
                 HEAD.pack(0,1,0)+bytes(33),HEAD.pack(-150,0,0)+bytes([255])*32]
    for f in kernels.values():
        for p in malformed:
            reject(f.decode,p)
        for p in records:
            reject(f.encode,p)
        for call,example in ((f.write,a),(f.read,b)):
            for idx in range(4):
                for data in (b"",example[idx][:-1],example[idx]+b"\0"):
                    args = list(example)
                    args[idx] = data
                    check(invoke(call,args)[0]==0,"invalid shape")
                    shape += 1
    return dict(valid=good,malformed=bad+len(records)+len(malformed),bad_shapes=shape,
                modes=sorted(modes),bits=sorted(offsets),bytes=sorted(terminal),steps=steps)


def build(tmp):
    info,elapsed = {},{}
    start = children()
    h,p,info["hia"],elapsed["hia"] = compile_hia(tmp/"lex-hia.so")
    between = children()
    c,info["c"],elapsed["c"] = compile_c(tmp/"lex-c.so")
    elapsed["children_cpu"] = dict(hia=between-start,c=children()-between)
    kernels = dict(hia=h,c=c)
    stamp = tick()
    info["tests"] = compare(kernels,p)
    info["table"] = sha256(TABLE).hexdigest()
    elapsed["checks"] = delta(stamp,tick())
    return kernels,info,elapsed
