import ctypes as ct
import subprocess
from struct import Struct
from ..direct_flight.run import elapsed,tick
from ..direct_flight.simulator import check

INPUT = Struct("<1154Q")
PAIR = Struct("<QQ")
WIDTH = 384
MISS = (1<<32)-1
OUT = WIDTH*PAIR.size
REPEATS = 16
CASES = (("c",0),("c",1),("hia",0),("hia",1))


def machine(folder):
    data = {}
    for key in ("c","hia"):
        assembly = subprocess.check_output(
            ["objdump","-d","--no-show-raw-insn",str(folder/(key+".so"))],text=True)
        data[key] = {op:[line.split(":")[0].strip() for line in assembly.splitlines()
                         if "\t"+op+" " in line] for op in ("div","imul")}
    return data


def record(clock,key,start):
    a,b = elapsed(start)
    row = clock.setdefault(key,[0,0,0])
    row[0] += a
    row[1] += b
    row[2] += 1


def pack(mode,day,bank,target):
    triples = [mode,day]
    for k in range(WIDTH):
        n,s = bank.get(k,(0,0))
        triples.extend((n,s,target.get(k,MISS)))
    return INPUT.pack(*triples)


def decode(output):
    return {k:(n,s) for k,(n,s) in enumerate(PAIR.iter_unpack(output)) if n}


def verify(calls):
    raw = pack(0,12,{}, {})
    shapes = [(raw[:-1],OUT),(raw+b"a",OUT),(raw,OUT-1),(raw,OUT+1)]
    invalid = []
    for j,v in ((0,2),(1,0),(1,13),(2,12),(2,2**64-1),(3,1),(4,MISS+1),
                (1151,12),(1152,1),(1153,MISS+1)):
        a = list(INPUT.unpack(raw))
        a[j] = v
        invalid.append(INPUT.pack(*a))
    good = []
    for mode in (0,1):
        for day in range(1,13):
            n = day-1
            m = MISS-1
            bank = {0:(n,n*m),1:(n,n*10),2:(n,n*m),382:(n,0)}
            obs = {0:m,1:0,382:m,383:0}
            payload = pack(mode,day,bank,obs)
            expected = {0:(day,day*m),1:(day,n*10),2:(n,n*m),382:(day,m),383:(1,0)}
            good.append((payload,b"".join(PAIR.pack(*expected.get(k,(0,0))) for k in range(WIDTH))))
        good.append((pack(mode,1,{},{}),bytes(OUT)))
    for key in ("c","hia"):
        f = calls[key]
        original = b"Z"*(OUT+1)
        buf = ct.create_string_buffer(original,len(original))
        for packet,width in shapes:
            check(f(packet,len(packet),buf,width)==100 and buf.raw==original,"shape untouched")
        for packet in invalid:
            check(f(packet,len(packet),buf,OUT)==101 and buf.raw==original,"fields untouched")
        for packet,want in good:
            check(f(packet,len(packet),buf,OUT)==0 and buf.raw==want+b"Z","boundary")
    return dict(valid=len(good),shape=len(shapes),invalid=len(invalid))


def daily(calls,method,mode,day,bank,obs,expected,clock):
    start = tick()
    data = pack(mode,day,bank,obs)
    buf = ct.create_string_buffer(OUT)
    f,repeat = calls[method],calls["drive"]
    record(clock,"prepare",start)
    start = tick()
    status = f(data,len(data),buf,OUT)
    record(clock,"single",start)
    check(status==0,"accepted daily record")
    start = tick()
    first = buf.raw
    after = decode(first)
    record(clock,"decode",start)
    target = b"".join(PAIR.pack(*expected.get(k,(0,0))) for k in range(WIDTH))
    check(after==expected and first==target,"same state bytes")
    start = tick()
    status = repeat(f,data,len(data),buf,OUT,REPEATS)
    record(clock,"driver",start)
    check(status==0 and buf.raw==first,"repeated")
    return after
