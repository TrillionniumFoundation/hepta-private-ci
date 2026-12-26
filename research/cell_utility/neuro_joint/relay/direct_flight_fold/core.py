"""Paired 32-bit inputs and integer numerator validation."""
import ctypes as ct
from math import factorial
from struct import Struct
from neuro_joint.relay.direct_flight.simulator import check
from neuro_joint.relay.direct_flight.run import tick,elapsed

INPUT,OUTPUT = Struct("<256I"),Struct("<8q")
OFFSET = 1<<31
VALUES = tuple(j for m in range(128) for j in (m,255-m))
KEYS = ("direct","c","lookup","hia")
REPEATS = 256
DENOM = 8*factorial(8)


def pack(scores):
    check(len(scores)==256 and all(-OFFSET<=v<OFFSET for v in scores),"signed scores")
    return INPUT.pack(*(scores[m]+OFFSET for m in VALUES))


def edges(scores):
    # Literal 1024 edges, independent of complement identity and native tables.
    values = [0]*8
    for m in range(255):
        k = m.bit_count()
        factor = 8*factorial(k)*factorial(7-k)
        for i in range(8):
            b = 1<<i
            if not m&b:
                values[i] += factor*(scores[m|b]-scores[m])
    check(sum(values)==DENOM*(scores[255]-scores[0]),"efficiency")
    return tuple(values)


def paired(scores):
    r = [0]*8
    for m in range(1,128):
        k = m.bit_count()
        contribution = 8*factorial(k-1)*factorial(7-k)*(scores[m]-scores[255-m])
        for i in range(7):
            if m>>i&1:
                r[i] += contribution
    anchor = factorial(8)*(scores[255]-scores[0])-sum(r)
    return tuple(anchor+8*x for x in r)


def verify(calls):
    raw = pack([0]*256)
    canary = b"Q"*65
    for key in KEYS:
        buf = ct.create_string_buffer(canary,65)
        for v,n in ((raw[:-1],64),(raw+b"Q",64),(raw,63),(raw,65)):
            check(calls[key](v,len(v),buf,n)==100 and buf.raw==canary,"invalid shape")
    vectors = []
    for m in range(256):
        values = [0]*256
        values[m] = 1
        vectors.append(values)
    lo,hi = -OFFSET,OFFSET-1
    vectors.extend([[v]*256 for v in (lo,hi,0)])
    for i in range(8):
        for q in (0,1):
            vectors.append([hi if (m>>i&1)==q else lo for m in range(256)])
    for case in vectors:
        raw = pack(case)
        expected = edges(case)
        check(paired(case)==expected,"independent identity")
        for key in KEYS:
            buf = ct.create_string_buffer(canary,65)
            check(calls[key](raw,len(raw),buf,64)==0 and buf.raw==OUTPUT.pack(*expected)+b"Q","basis")
    return dict(valid=len(vectors),invalid=4,implementations=list(KEYS))


def bench(calls,scores,reverse,clocks):
    expected = edges(scores)
    check(expected==paired(scores),"formula")
    for key in (reversed(KEYS) if reverse else KEYS):
        now = tick()
        raw = pack(scores)
        buf = ct.create_string_buffer(OUTPUT.size)
        api = calls[key]
        prep = elapsed(now)
        now = tick()
        status = api(raw,INPUT.size,buf,OUTPUT.size)
        single = elapsed(now)
        now = tick()
        result = OUTPUT.unpack(buf.raw)
        decode = elapsed(now)
        check(status==0 and result==expected,"fresh")
        now = tick()
        status = calls["drive"](api,raw,INPUT.size,buf,OUTPUT.size,REPEATS)
        loop = elapsed(now)
        check(status==0 and OUTPUT.unpack(buf.raw)==expected,"steady")
        clocks.setdefault(key,[]).append([prep,single,decode,loop])
    return list(expected)


def summarize(values):
    out = {}
    for key,measurements in values.items():
        stages = []
        for phase in zip(*measurements,strict=True):
            groups = []
            for x in zip(*phase,strict=True):
                seq = sorted(x)
                groups.append([sum(seq),seq[len(seq)//2],seq[(95*len(seq)-1)//100]])
            stages.append(groups)
        out[key] = stages
    return out
