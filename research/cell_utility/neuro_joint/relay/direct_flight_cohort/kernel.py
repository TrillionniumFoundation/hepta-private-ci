import ctypes as ct
from struct import Struct
from ..direct_flight.run import tick,elapsed
from ..direct_flight.simulator import check
from ..direct_flight_meter.counter import plans,Meter

INPUT = Struct("<134Q")
ROW = Struct("<4Q")
LENGTH = ROW.size*132
LOOPS = 100
SEQUENCE = [i for i in range(1,145) if i % 12]


def expected(c,phase,counts):
    m = Meter(c)
    result = []
    for t,n in zip(SEQUENCE,counts,strict=True):
        mask = m.begin(t,phase)
        charge = m.finish(t,n)
        result.append((sum(1 << i for i in mask),7*c*len(mask),charge,m.balance))
    return result


def verify(calls):
    good = []
    for c in (4,6):
        for spin in (0,4):
            for path in [(),*(row[-1] for row in plans(336//c))]:
                counts = [0]*132
                for j,n in enumerate(path):
                    counts[11*j+1] = n
                a = INPUT.pack(c,spin,*counts)
                good.append((a,expected(c,spin,counts)))
    malformed = [(good[0][0][:-1],LENGTH),(good[0][0]+b"x",LENGTH),(good[0][0],LENGTH-1)]
    invalid = [INPUT.pack(c,spin,*([0]*132)) for c,spin in ((0,0),(5,4),(6,1),(4,8))]
    for j in (0,66,131):
        for n in (9,(1 << 64)-1):
            v = [0]*132
            v[j] = n
            invalid.append(INPUT.pack(4,0,*v))
    invalid.append(INPUT.pack(6,0,8,*([0]*130),1))
    sentinel = b"Z"*LENGTH
    for key in ("c","hia"):
        fn = calls[key]
        buf = ct.create_string_buffer(sentinel,LENGTH)
        for payload,n in malformed:
            check(fn(payload,len(payload),buf,n) == 100 and buf.raw == sentinel, "shape must leave output untouched")
        for payload in invalid:
            check(fn(payload,len(payload),buf,LENGTH) == 101 and buf.raw == sentinel,"invalid output")
        for payload,answer in good:
            check(fn(payload,len(payload),buf,LENGTH) == 0 and list(ROW.iter_unpack(buf.raw)) == answer,
                  "exhaustion path")
    return dict(valid=len(good),shape=len(malformed),invalid=len(invalid))


def audit(calls,c,phase,journal,reverse,clocks):
    t = tick()
    counts = [v[0] for v in journal]
    payload = INPUT.pack(c,phase,*counts)
    buf = ct.create_string_buffer(LENGTH)
    target = [tuple(v[1:]) for v in journal]
    clocks.setdefault("prepare",[]).append(elapsed(t))
    t = tick()
    check(target == expected(c,phase,counts),"python checker")
    clocks.setdefault("python",[]).append(elapsed(t))
    for key in (("hia","c") if reverse else ("c","hia")):
        fn = calls[key]
        t = tick()
        status = fn(payload,len(payload),buf,LENGTH)
        clocks.setdefault(key+"_call",[]).append(elapsed(t))
        check(status == 0 and list(ROW.iter_unpack(buf.raw)) == target,"actual native trace")
        t = tick()
        status = calls["drive"](fn,payload,len(payload),buf,LENGTH,LOOPS)
        clocks.setdefault(key+"_driver",[]).append(elapsed(t))
        check(status == 0 and list(ROW.iter_unpack(buf.raw)) == target,"batch replay")
