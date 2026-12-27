"""Synchronous star around one of eight parties. No prior dictionary."""
from collections import Counter
from datetime import date
from struct import Struct
from time import perf_counter_ns
import zlib
from ..direct_repeated.study import check
from ..direct_cancel_graph.edges import CELLS,PERIODS,merge,transfer
from ..direct_cancel_cells.model import key


FORMATS = ("counts","literal","dictionary","zliteral","zdictionary")
U32 = Struct(">I")
U16 = Struct(">H")
ITEM = Struct(">HIB")
DAY = Struct(">IB")
FRAME = Struct(">IBI")


def namefield(x):
    raw = x.encode("utf-8")
    check(1<=len(raw)<=255,"identifier length")
    return bytes([len(raw)])+raw


def getname(raw,i):
    check(i<len(raw) and 1<=raw[i] and i+1+raw[i]<=len(raw),"length")
    return raw[i+1:i+1+raw[i]].decode("utf-8"),i+1+raw[i]


def emit(items,dictionary):
    data = bytearray(U32.pack(len(items)))
    if dictionary:
        names = {x:i for i,x in enumerate(sorted({x for x,d in items}))}
        data.extend(U16.pack(len(names)))
        for x in names:
            data.extend(namefield(x))
    for (x,d),z in sorted(items.items()):
        day = date.fromisoformat(d)
        check(day.isoformat()==d and z in (0,1,2),"value")
        if dictionary:
            data.extend(ITEM.pack(names[x],day.toordinal(),z))
        else:
            data.extend(namefield(x))
            data.extend(DAY.pack(day.toordinal(),z))
    return bytes(data)


def load(raw,dictionary):
    n, = U32.unpack_from(raw)
    i = U32.size
    names = []
    if dictionary:
        m, = U16.unpack_from(raw,i)
        i += U16.size
        for _ in range(m):
            x,i = getname(raw,i)
            names.append(x)
        check(names==sorted(set(names)),"dictionary")
    out = {}
    for _ in range(n):
        if dictionary:
            token,ordinal,z = ITEM.unpack_from(raw,i)
            i += ITEM.size
            check(token<len(names),"number")
            x = names[token]
        else:
            x,i = getname(raw,i)
            ordinal,z = DAY.unpack_from(raw,i)
            i += DAY.size
        k = x,date.fromordinal(ordinal).isoformat()
        check(z<=2 and k not in out,"key")
        out[k] = z
    check(i==len(raw),"trailing")
    check(not dictionary or set(names)=={x for x,d in out},"names")
    return out


def encode(items,fmt,epoch):
    check(fmt in FORMATS[1:],"format")
    body = emit(items,fmt.endswith("dictionary"))
    if fmt.startswith("z"):
        body = zlib.compress(body,9)
    return FRAME.pack(epoch,FORMATS.index(fmt),len(body))+body


def decode(message,fmt,epoch):
    tag,kind,size = FRAME.unpack_from(message)
    check(tag==epoch and fmt in FORMATS[1:] and kind==FORMATS.index(fmt),"context")
    raw = message[FRAME.size:]
    check(size==len(raw),"size")
    if fmt.startswith("z"):
        unpacker = zlib.decompressobj()
        raw = unpacker.decompress(raw)+unpacker.flush()
        check(unpacker.eof and not unpacker.unused_data and not unpacker.unconsumed_tail,"compressed")
    return load(raw,fmt.endswith("dictionary"))


def union(items,new):
    for x,z in new.items():
        check(items.setdefault(x,z)==z,"unstable category")


def summarize(items):
    table = {k:[0,0,0] for k in PERIODS}
    for (x,day),z in items.items():
        table[key(day,"period")][z] += 1
    return {k:tuple(v) for k,v in table.items()}


def star(collection,root,fmt):
    check(len(collection)==8 and root in CELLS,"shape")
    stats = Counter(upload=0,reply=0,requests=0,acks=0,exposed=0)
    times = Counter()
    active = [0]*8
    keys = {}
    tables = []
    if fmt=="counts":
        tables.append(summarize(collection[root]))
    else:
        keys.update(collection[root])
    for c in CELLS:
        if c==root:
            continue
        seq = 128*FORMATS.index(fmt)+16*root+c
        transfer_start = perf_counter_ns()
        if fmt=="counts":
            stats["upload"] += 38
            tab,n = transfer(summarize(collection[c]),seq)
            tables.append(tab)
            check(n==46,"counts handoff")
            times["counts_ns"] += perf_counter_ns()-transfer_start
        else:
            req = U32.pack(seq)
            tag, = U32.unpack(req)
            frame = encode(collection[c],fmt,tag)
            received = perf_counter_ns()
            got = decode(frame,fmt,seq)
            unpacked = perf_counter_ns()
            union(keys,got)
            merged = perf_counter_ns()
            ack = U32.pack(seq)
            check(U32.unpack(ack)==(tag,) and got==collection[c],"consumed")
            n = len(req)+len(ack)+len(frame)
            times["encode_ns"] += received-transfer_start
            times["decode_ns"] += unpacked-received
            times["merge_ns"] += merged-unpacked
            stats["upload"] += len(frame)
            stats["exposed"] += len(got)
        stats["requests"] += 4
        stats["acks"] += 4
        active[c] += n
    start = perf_counter_ns()
    answer = merge(tables) if fmt=="counts" else summarize(keys)
    for c in CELLS:
        if c==root:
            continue
        parsed,n = transfer(answer,1024+128*FORMATS.index(fmt)+16*root+c)
        check(parsed==answer and n==46,"broadcast")
        active[c] += n
        stats["reply"] += n-8
        stats["requests"] += 4
        stats["acks"] += 4
    times["combine_broadcast_ns"] += perf_counter_ns()-start
    stats["bytes"] = sum(stats[k] for k in ("upload","reply","requests","acks"))
    check(sum(active)==stats["bytes"],"wire")
    active[root] = stats["bytes"]
    return answer,dict(stats,incident=active),times
