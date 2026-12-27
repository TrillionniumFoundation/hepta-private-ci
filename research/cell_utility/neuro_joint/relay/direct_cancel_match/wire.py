"""Synchronous in-memory application frames. No customer field is encoded."""
from collections import Counter
from fractions import Fraction as F
from random import Random
from struct import Struct
from ..direct_repeated.study import check
from ..direct_cancel_read.task import digest
from .couple import sample,matching,occupancy

MODES = ("local","independent","pair","rank")
UPLOAD = Struct(">IH")
REPLY = Struct(">I")
ORDER = Struct(">IQ")


def encode_key(key):
    number,day = key
    raw = number.encode()
    check(0<len(raw)<=255 and len(day.encode("ascii"))==10,"key")
    return bytes([len(raw)])+raw+day.encode("ascii")


def upload(seq,rows,lists):
    data = bytearray(UPLOAD.pack(seq,len(rows)))
    for row in rows:
        if lists:
            check(0<len(row)<=255,"list")
            data.append(len(row))
            for key in row:
                data.extend(encode_key(key))
        else:
            data.extend(encode_key(row))
    return bytes(data)


def decode(data,seq,lists):
    tag,n = UPLOAD.unpack_from(data)
    check(tag==seq,"sequence")
    p = UPLOAD.size
    result = []
    for _ in range(n):
        count = data[p] if lists else 1
        p += int(lists)
        check(count>0,"keys")
        row = []
        for j in range(count):
            size = data[p]
            p += 1
            check(size>0 and p+size+10<=len(data),"length")
            number = data[p:p+size].decode()
            day = data[p+size:p+size+10].decode("ascii")
            p += size+10
            row.append((number,day))
        result.append(tuple(row) if lists else row[0])
    check(len(data)==p,"trailing")
    return tuple(result)


def choose(row,seed):
    return min(row,key=lambda x:(digest("match-ranking-v1/"+str(seed)+"/"+"/".join(x)),x))


def exchange(method,keys,owners,seed,seq,fetch):
    check(method in MODES and all(0<=v<8 for v in owners.values()),"cell")
    by_cell = {c:[i for i in sorted(keys) if owners[i]==c] for c in range(8)}
    check(len({i for items in by_cell.values() for i in items})==len(keys),"partition")
    stats = Counter()
    pairs = ()
    selected = {}
    delivered = {}
    roster = {}
    local_rows = {}
    expected_bytes = F(0)
    keys_at_root = {}
    for cell,items in by_cell.items():
        remote = method!="local" and cell!=0
        if method=="rank":
            value = seed
            if remote:
                message = ORDER.pack(seq,seed)
                tag,value = ORDER.unpack(message)
                check(tag==seq,"order")
                stats["seed"] += len(message)
            for i in items:
                selected[i] = choose(keys[i],value)
        elif method!="pair":
            for i in items:
                selected[i] = keys[i][Random(24512837+i).randrange(len(keys[i]))]
        if method=="pair":
            rows = tuple(keys[i] for i in items)
        else:
            rows = tuple(dict.fromkeys(selected[i] for i in items))
        data = rows
        if remote:
            request = upload(seq,rows,method=="pair")
            stats["upload"] += len(request)
            data = decode(request,seq,method=="pair")
            check(data==rows,"decoded")
        if method=="pair":
            keys_at_root.update(dict(zip(items,data,strict=True)))
        else:
            local_rows[cell] = data
            if remote:
                q,_ = occupancy({i:keys[i] for i in items},rank=method=="rank")
                expected_bytes += UPLOAD.size+2*REPLY.size+sum(prob*(len(encode_key(x))+1) for x,prob in q.items())
        roster[cell] = data

    if method=="pair":
        # Cell and within-frame position define the only identity at the receiver.
        ordered = {i:keys_at_root[i] for c in range(8) for i in by_cell[c]}
        pairs = matching(ordered,owners)
        rng = Random(seed)
        for a,b in pairs:
            selected[a],selected[b] = sample(ordered[a],ordered[b],rng)
        for i in ordered:
            if i not in selected:
                selected[i] = ordered[i][rng.randrange(len(ordered[i]))]
        for cell,items in by_cell.items():
            local_rows[cell] = tuple(dict.fromkeys(selected[i] for i in items))
        stats["pairs"] += len(pairs)
        stats["pair_matches"] += sum(selected[a]==selected[b] for a,b in pairs)
    stored = {}
    for cell,items in by_cell.items():
        if method=="local":
            stored.clear()
        for x in local_rows[cell]:
            if x not in stored:
                stored[x] = fetch(x)
                stats["calls"] += 1
        if method=="local" or not cell:
            delivered.update({i:stored[selected[i]] for i in items})
            continue
        out = bytearray(REPLY.pack(seq))
        if method=="pair":
            for i,row in zip(items,roster[cell]):
                out.extend([row.index(selected[i]),stored[selected[i]]])
        else:
            out.extend(stored[x] for x in roster[cell])
        stats["reply"] += len(out)
        check(REPLY.unpack_from(out)==(seq,),"reply")
        payload = out[REPLY.size:]
        if method=="pair":
            check(len(payload)==2*len(items),"count")
            for j,i in enumerate(items):
                check(keys[i][payload[2*j]]==selected[i],"index")
                delivered[i] = payload[2*j+1]
        else:
            recovered = dict(zip(roster[cell],payload,strict=True))
            delivered.update({i:recovered[selected[i]] for i in items})
        check(all(delivered[i]==stored[selected[i]] for i in items),"consumer")
        ack = REPLY.pack(seq)
        check(REPLY.unpack(ack)==(seq,),"receipt")
        stats["ack"] += len(ack)
    stats["bytes"] = sum(stats[k] for k in ("upload","reply","ack","seed"))
    stats["packets"] = 0 if method=="local" else 7*(3+int(method=="rank"))
    stats["buyers"] = len(keys)
    stats["expected_bytes"] = F(stats["bytes"]) if method=="pair" else expected_bytes+stats["seed"]
    q,lower = occupancy(keys,pairs,method=="rank")
    if method=="local":
        count = sum((sum(occupancy({i:keys[i] for i in items})[0].values()) for items in by_cell.values()),F(0))
    else:
        count = sum(q.values(),F(0))
    check(count>=lower,"bound")
    stats["lower"] = lower
    stats["expected_calls"] = count
    return {i:(selected[i],delivered[i]) for i in keys},pairs,stats
