"""Native byte entry versus integer/Fraction and independent host hardware."""
from collections import Counter
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from struct import pack, unpack
import sys
from time import perf_counter_ns,process_time_ns

from signed_oracle import HIDDEN, INF, MASK, TOP, expected

IMAGE = "fe382e9b4f45889c1bd8e8125a23e56ad855284f4184badee0d68860199e980f"


def hardware(op,a,b):
    if (a&MASK)>=INF or (b&MASK)>=INF or op>3 or (op==3 and b&MASK==0):
        return 2,None
    x,y = unpack("<dd",pack("<QQ",a,b))
    z = (x+y if op==0 else x-y if op==1 else x*y if op==2 else x/y)
    result, = unpack("<Q",pack("<d",z))
    return (3,None) if (result&MASK)>=INF else (0,result)


def corpus():
    magnitudes = {0,1,2,3,HIDDEN-1,HIDDEN,HIDDEN+1,INF-1,INF-2,INF,INF+1,INF+HIDDEN-1}
    for e in (2,52,53,969,970,971,1022,1023,1024,1025,2045,2046):
        magnitudes.update(e*HIDDEN+i for i in (-1,0,1))
    edge = sorted({x|s for x in magnitudes for s in (0,TOP)})
    for a in edge:
        for b in edge:
            for op in range(4):
                yield "cross",op,a,b
    rng = Random(528272801)
    for _ in range(24000):
        a,b = rng.getrandbits(64), rng.getrandbits(64)
        for op in range(4):
            yield "uniform",op,a,b
    for i in range(12000):
        e = rng.randrange(1,2047)
        b = ((e-(i%2))<<52)+rng.getrandbits(52)
        a = (e<<52)+rng.getrandbits(52)
        if i%5==0:
            b = a-1
        if i%3==0:
            b = a
        for sign in (0,TOP):
            yield "cancel",0,a|sign,b|(TOP-sign)
            yield "cancel",1,a|sign,b|sign
    for gap in (3,4,5,6,51,52,53,54,55,56,63,64,65,100,1024):
        for e in (gap+1,2046):
            for m in (0,1,2,HIDDEN-1):
                for k in (0,1,HIDDEN//2,HIDDEN-2,HIDDEN-1):
                    for s in (0,TOP):
                        yield "tie",0,e*HIDDEN+m,(e-gap)*HIDDEN+k+s
    for op in (4,10,(1<<64)-1):
        yield "opcode",op,0,0


class Native:
    def __init__(self,path):
        if sha256(path.read_bytes()).hexdigest()!=IMAGE:
            raise ValueError("native identity")
        self.lib = ct.CDLL(str(path.resolve()))
        self.f = self.lib.f0
        self.f.argtypes = [ct.c_void_p,ct.c_uint64]*3
        self.f.restype = ct.c_uint64

    def invoke(self,raw,capacity=13):
        a = ct.create_string_buffer(raw)
        out = ct.create_string_buffer(b"\xA6"*19)
        work = ct.create_string_buffer(b"\xBC"*17)
        code = self.f(a,len(raw),out,capacity,work,17)
        tail = 0 if code else 8
        if (a.raw!=raw+b"\0" or work.raw!=b"\xBC"*17+b"\0" or
                out.raw[tail:]!=b"\xA6"*(19-tail)+b"\0" or code not in (0,1,2,3)):
            raise ValueError("ABI or scratch invariants")
        return (code,None) if code else (0,unpack("<Q",out.raw[:8])[0])


def run(lib=None):
    start, cpu = perf_counter_ns(), process_time_ns()
    reference,actual = sha256(),sha256()
    groups,states,operations = Counter(),Counter(),Counter()
    for group,op,a,b in corpus():
        raw = pack("<QQQ",op,a,b)
        truth = expected(op,a,b)
        host = hardware(op,a,b)
        if host!=truth:
            raise ArithmeticError(("host",group,op,a,b,truth,host))
        reference.update(raw+pack("<QQ",truth[0],truth[1] or 0))
        if lib is not None:
            result = lib.invoke(raw)
            if result!=truth:
                raise ArithmeticError(("native",group,op,a,b,truth,result))
            actual.update(raw+pack("<QQ",result[0],result[1] or 0))
        groups[group]+=1
        operations[op if op<=3 else -1]+=1
        states[truth[0]]+=1
    if lib is not None:
        for n in (0,1,7,23,25,100):
            if lib.invoke(bytes(n))!=(1,None):
                raise ValueError("bad frame")
        for n in range(8):
            if lib.invoke(bytes(24),n)!=(1,None):
                raise ValueError("short result")
    return dict(host_and_integer_reference=reference.hexdigest(),groups=dict(groups),
                operations=dict(operations),codes=dict(states),cases=sum(groups.values()),
                native=None if lib is None else actual.hexdigest(),image=IMAGE if lib else None,
                native_extra_frames=14 if lib else 0, wall_ns=perf_counter_ns()-start,
                cpu_ns=process_time_ns()-cpu)


if __name__=="__main__":
    engine = Native(Path(sys.argv[1])) if len(sys.argv)>1 else None
    print(json.dumps(run(engine),sort_keys=True))
