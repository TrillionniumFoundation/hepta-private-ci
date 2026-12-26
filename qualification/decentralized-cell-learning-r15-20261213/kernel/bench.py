"""Compare native batches, Python crossings and real local anonymous pipes."""
import ctypes as ct
from contextlib import ExitStack
import os
import random
from statistics import median
import time

from program import exchange


def measure(call):
    wall = time.perf_counter_ns()
    cpu = time.process_time_ns()
    value = call()
    return value,[time.process_time_ns()-cpu,time.perf_counter_ns()-wall]


def pipes(fds,raw,fn):
    # Each peer writes one byte. The arbiter responds through a fourth pipe.
    (a,b),(c,d),(e,f),(g,h) = fds
    result = bytearray()
    for p in range(0,len(raw),3):
        if os.write(b,raw[p:p+1])!=1:
            raise OSError('short pipe write')
        if os.write(d,raw[p+1:p+2])!=1:
            raise OSError('short pipe write')
        if os.write(f,raw[p+2:p+3])!=1:
            raise OSError('short pipe write')
        frame = os.read(a,1)+os.read(c,1)+os.read(e,1)
        reply = exchange(fn,frame) if fn else frame[:1]
        if os.write(h,reply)!=1:
            raise OSError('short pipe write')
        result.extend(os.read(g,1))
    return bytes(result)


def benchmark(lib,functions,raw,reference,vector):
    if not __debug__:
        raise RuntimeError('Assertions required')
    n = len(reference)
    assert len(raw)==3*n
    x = [int.from_bytes(raw[i:i+3],'little') for i in range(0,len(raw),3)]
    packed = (ct.c_uint32*n)(*x)
    source = ct.c_char_p(raw)
    output = (ct.c_uint8*n)()

    def native(loop,fn,buf,steps=32):
        loop(fn,buf,output,n,steps)
        return bytes(output)

    fn = functions['multiply']
    with ExitStack() as context:
        handles = [os.pipe() for _ in range(4)]
        for a,b in handles:
            context.callback(os.close,a)
            context.callback(os.close,b)
        jobs = {
            'numpy_gap':(lambda:vector(raw),1),
            'scalar_packed':(lambda:bytes(fn(w) for w in x),1),
            'scalar_triples':(lambda:b''.join(exchange(fn,raw[i:i+3]) for i in range(0,len(raw),3)),1),
            'pipes_echo':(lambda:pipes(handles,raw,None),1),
            'pipes_hia':(lambda:pipes(handles,raw,fn),1),
        }
        for key,f in functions.items():
            jobs[key+'_packed'] = (lambda f=f:native(lib.words,f,packed),32)
            jobs[key+'_triples'] = (lambda f=f:native(lib.triples,f,source),32)
        rng = random.Random(24243)
        samples = {tag:[] for tag in jobs}
        for trial in range(22):
            for name in rng.sample(sorted(jobs),len(jobs)):
                call,steps = jobs[name]
                out,delta = measure(call)
                assert out==(raw[::3] if name=='pipes_echo' else reference)
                if trial:
                    samples[name].append([round(ns/(n*steps),3) for ns in delta])
    return {k:dict(passes=jobs[k][1],samples=v,median=list(map(median,zip(*v,strict=True))))
            for k,v in samples.items()}
