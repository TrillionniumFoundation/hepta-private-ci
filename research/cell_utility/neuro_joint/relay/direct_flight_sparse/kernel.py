"""Active local batch and paired unmodified dense kernel."""
import ctypes as ct
from struct import Struct

from ..direct_flight.run import tick
from ..direct_flight.simulator import check
from ..direct_flight_update.kernel import CASES,MISS,PAIR,REPEATS,WIDTH,daily as dense,record

CASES8 = tuple((shape,key,mode) for key,mode in CASES for shape in ("dense","active"))
SHAPES = tuple(Struct("<%dQ"%(2+3*m)) for m in range(WIDTH+1))
DENSITIES = (0,1,16,64,128,192,256,320,383,384)


def pack(mode,day,bank,obs):
    values = [mode,day]
    for k in sorted(obs):
        n,s = bank.get(k,(0,0))
        values.extend((16*(k+1)+n,s,obs[k]))
    return SHAPES[len(obs)].pack(*values)


def merge(bank,raw):
    after = bank.copy()
    for key,total in PAIR.iter_unpack(raw):
        after[(key>>4)-1] = key&15,total
    return after


def python_update(bank,obs):
    after = bank.copy()
    for k,y in obs.items():
        n,s = bank.get(k,(0,0))
        after[k] = n+1,s+y
    return after


def active(calls,method,mode,day,bank,obs,expected,clock):
    start = tick()
    packet = pack(mode,day,bank,obs)
    size = PAIR.size*len(obs)
    buf = ct.create_string_buffer(size)
    f,repeat = calls[method],calls["drive"]
    record(clock,"prepare",start)
    start = tick()
    status = f(packet,len(packet),buf,size)
    record(clock,"single",start)
    check(status==0,"accepted")
    start = tick()
    raw = buf.raw
    state = merge(bank,raw)
    record(clock,"decode",start)
    expected_raw = b"".join(PAIR.pack(16*(k+1)+expected[k][0],expected[k][1]) for k in sorted(obs))
    check(raw==expected_raw and state==expected,"expected patch")
    start = tick()
    status = repeat(f,packet,len(packet),buf,size,REPEATS)
    record(clock,"driver",start)
    check(status==0 and buf.raw==raw,"hot calls")
    return state


def verify(calls):
    a = {0:(9,100),2:(0,0),383:(11,11*(MISS-1))}
    raw = pack(1,12,a,{0:3,2:0,383:MISS-1})
    lengths = [(raw[:-1],48),(raw+b" ",48),(raw,47),(raw,49),(raw,32),(raw,64),
               (bytes(16+24*385),16*385)]
    invalid = []
    for j,x in ((0,2),(1,0),(1,13),(2,0),(2,28),(3,9*(MISS-1)+1),(4,MISS),
                (5,16),(5,8),(6,1),(7,MISS+1),(8,2**64-1),(8,16),(8,48),(8,16*385),
                (9,11*(MISS-1)+1),(10,MISS)):
        fields = list(SHAPES[3].unpack(raw))
        fields[j] = x
        invalid.append(SHAPES[3].pack(*fields))
    for method in ("c","hia"):
        fn = calls[method]
        original = b"X"*(16*385+1)
        buf = ct.create_string_buffer(original,len(original))
        for data,size in lengths:
            check(fn(data,len(data),buf,size)==100 and buf.raw==original,"extent sentinel")
        for data in invalid:
            check(fn(data,len(data),buf,48)==101 and buf.raw==original,"field sentinel")
        for n in DENSITIES:
            for day in (1,12):
                bank = {i:(day-1,(day-1)*(MISS-1)) for i in range(384)} if day>1 else {}
                target = {383-j:MISS-1 if j%2 else 0 for j in range(n)}
                expected = python_update(bank,target)
                for mode in (0,1):
                    raw = pack(mode,day,bank,target)
                    expected_raw = b"".join(PAIR.pack(16*(k+1)+day,expected[k][1]) for k in sorted(target))
                    check(fn(raw,len(raw),buf,16*n)==0 and buf.raw==expected_raw+original[16*n:],"suffix")
                    ct.memmove(buf,original,len(original))
    return dict(valid=4*len(DENSITIES),lengths=len(lengths),invalid=len(invalid))


def label(shape,key,mode):
    return shape+"_"+key+("_gradient" if mode else "_sum")


def sweep(calls,reverse):
    result = {}
    for n in reversed(DENSITIES) if reverse else DENSITIES:
        clock = result[str(n)] = {}
        bank = {i:(11,1100+i) for i in range(384)}
        for j in range(32):
            obs = {(i*107+9*j)%384:100+i for i in range(n)}
            start = tick()
            expected = python_update(bank,obs)
            record(clock,"python",start)
            rotation = CASES8[j%8:]+CASES8[:j%8]
            for shape,key,mode in reversed(rotation) if reverse else rotation:
                fn = active if shape=="active" else dense
                fn(calls[shape],key,mode,12,bank,obs,expected,clock.setdefault(label(shape,key,mode),{}))
    return result
