"""Four-host wire implementation. Python standard library only. No network or model export."""
from base64 import b64encode
from hashlib import sha256
from pathlib import Path
from struct import Struct,iter_unpack,pack,unpack
import sys

HEADER = Struct("<4sBBI32s")
D = 65
SCALE = 1<<24
STAT = D*(D+1)//2+D
LENGTHS = (4*STAT,19*D*4,4*4+4*15*16)


def valid(ok):
    if not ok:
        raise ValueError("invalid service shard or numerical frame")


def frame(stage,rank,binding,body):
    valid(stage in range(3) and len(body)==LENGTHS[stage] and len(binding)==32)
    valid((stage==1 and rank==255) or (stage!=1 and rank in range(4)))
    return HEADER.pack(b"CH01",stage,rank,len(body),binding)+body


def unwrap(packet,stage,rank,binding):
    valid(len(packet)==HEADER.size+LENGTHS[stage])
    b = packet[HEADER.size:]
    valid(frame(stage,rank,binding,b)==packet)
    return b


def indices(bits):
    while bits:
        low = bits & -bits
        yield low.bit_length()-1
        bits -= low
    yield 64


def rows(raw,rank):
    valid(rank in range(4) and 0<len(raw)<65536*10 and len(raw)%10==0)
    for bits,flag,source in iter_unpack("<QBB",raw):
        valid(source<26 and source%4==rank and flag<4)
        yield bits,flag&1,flag>>1


def stats(raw,rank):
    counts = [0]*(2*STAT)
    start = [i*D-i*(i+1)//2 for i in range(D)]
    for bits,label,held in rows(raw,rank):
        pos = list(indices(bits))
        base = held*STAT
        for r,i in enumerate(pos):
            offset = base+start[i]
            for j in pos[r:]:
                counts[offset+j] += 1
            counts[base+STAT-D+i] += label
    return frame(0,rank,sha256(raw).digest(),pack("<%dH"%(2*STAT),*counts))


def report(counts,loss):
    valid(len(counts)==4 and len(loss)==4 and all(len(u)==15 for u in loss))
    return pack("<4I",*counts)+b"".join(int(v).to_bytes(16,"little") for a in loss for v in a)


def validation(raw,rank,broadcast):
    # The candidate binding is the identity of the four ordered statistics messages.
    valid(len(broadcast)==HEADER.size+LENGTHS[1])
    parent = HEADER.unpack_from(broadcast)[-1]
    body = unwrap(broadcast,1,255,parent)
    weights = list(iter_unpack("<65i",body))
    sizes = [0]*4
    loss = [[0]*15 for _ in range(4)]
    for bits,label,held in rows(raw,rank):
        if held:
            ix = list(indices(bits))
            scores = [sum(w[j] for j in ix) for w in weights]
            bucket = max(range(4),key=scores.__getitem__)
            sizes[bucket] += 1
            for k,s in enumerate(scores[4:]):
                loss[bucket][k] += (s-label*SCALE)**2
    # Tie validation to the received broadcast, the local input and the rank.
    binding = sha256(sha256(raw).digest()+broadcast).digest()
    return frame(2,rank,binding,report(sizes,loss))


def run(path,rank,expected,broadcast=None):
    raw = Path(path).read_bytes()
    valid(sha256(raw).hexdigest()==expected)
    packet = stats(raw,rank) if broadcast is None else validation(raw,rank,broadcast)
    print(b64encode(packet).decode("ascii"))


if __name__=="__main__":
    run(sys.argv[1],int(sys.argv[2]),sys.argv[3],
        None if len(sys.argv)==4 else Path(sys.argv[4]).read_bytes())
