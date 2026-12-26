"""Fixed opening exchange for a known disjoint 16-slot assignment."""
from hashlib import sha256
from ..direct_flight.simulator import check
from ..direct_flight_graph.wire import HEADER,ACK,accept

MODES = ("dense","dense_status","packed","packed_status","integrated")
LIMIT = 1<<48
OWN = tuple(sum(7<<(3*j) for j in range(i,128,8)) for i in range(8))


def scatter(i,x):
    check(0<=i<8 and 0<=x<LIMIT,"shard")
    return sum(((x>>(3*j))&7)<<(3*(8*j+i)) for j in range(16))


def gather(i,bits):
    check(0<=i<8 and 0<=bits and not bits&~OWN[i],"assigned only")
    return sum(((bits>>(3*(8*j+i)))&7)<<(3*j) for j in range(16))


def packet(kind,i,tag,body):
    check(0<i<8 and len(tag)==32 and kind in (7,8,9,10),"agreed format")
    src,dst = (0,i) if kind==10 else (i,0)
    check(len(body)==(42 if kind==10 else 6),"body")
    return HEADER.pack(b"FS03",kind,src,dst,tag,len(body),len(body))+body


def confirm(raw):
    _,kind,src,dst,*_ = HEADER.unpack_from(raw)
    return ACK.pack(b"FA01",kind,dst,src,sha256(raw).digest())


def upload(i,tag,seed,active):
    check(active is None or type(active) is bool,"status")
    kind = 7 if active is None else 8+active
    return packet(kind,i,tag,gather(i,seed).to_bytes(6,"little"))


def opened(i,tag,raw,integrated):
    check(len(raw)==HEADER.size+6,"exact seed")
    kind = HEADER.unpack_from(raw)[1]
    body = raw[HEADER.size:]
    check(kind in ((8,9) if integrated else (7,)) and packet(kind,i,tag,body)==raw,"session")
    return scatter(i,int.from_bytes(body,"little")),None if kind==7 else bool(kind-8)


def downstream(i,tag,shards):
    check(len(shards)==8,"eight inputs")
    body = b"".join(gather(j,bits).to_bytes(6,"little") for j,bits in enumerate(shards) if j!=i)
    return packet(10,i,tag,body)


def restore(i,tag,raw,seed):
    gather(i,seed)
    check(len(raw)==HEADER.size+42 and packet(10,i,tag,raw[HEADER.size:])==raw,"response")
    bits = seed
    p = HEADER.size
    for j in range(8):
        if j!=i:
            bits |= scatter(j,int.from_bytes(raw[p:p+6],"little"))
            p += 6
    check(p==len(raw),"consumed")
    return bits


def send(line,raw):
    _,kind,src,dst,*_ = HEADER.unpack_from(raw)
    line.write("open",raw)
    accept(raw,line.read(ACK.size),kind,src,dst)


def start(i,mode,lines,tag,seed,active,omit=False):
    check(mode in MODES and type(active) is bool,"contract")
    packed = mode.startswith("packed") or mode=="integrated"
    separate = mode.endswith("_status")
    mixed = mode=="integrated"
    gather(i,seed)
    if i:
        line = lines[0]
        line.consume(5,tag)
        if separate:
            status = bytes([active])
            line.write("open",status)
            check(line.read(1)==status,"status")
        if packed:
            send(line,upload(i,tag,seed,active if mixed else None))
            raw = line.read(HEADER.size+42)
            result = restore(i,tag,raw,seed)
            if omit:
                line.stream.close()
                raise EOFError("missing opening acknowledgment")
            line.write("open",confirm(raw))
        else:
            line.publish(1,tag,seed.to_bytes(48,"little"))
            result = int.from_bytes(line.consume(2,tag),"little")
        return result,None
    shards = [seed]+[None]*7
    found = int(active)
    for line in lines.values():
        line.publish(5,tag)
    for j,line in lines.items():
        if separate:
            status = line.read(1)
            check(status[0] in (0,1),"declaration")
            line.write("open",status)
            found |= status[0]<<j
        if packed:
            raw = line.read(HEADER.size+6)
            shards[j],status = opened(j,tag,raw,mixed)
            if mixed:
                found |= int(status)<<j
            line.write("open",confirm(raw))
        else:
            shards[j] = int.from_bytes(line.consume(1,tag),"little")
            gather(j,shards[j])
    result = sum(shards)
    for j,line in lines.items():
        if packed:
            send(line,downstream(j,tag,shards))
        else:
            line.publish(2,tag,result.to_bytes(48,"little"))
    return result,found if separate or mixed else None
