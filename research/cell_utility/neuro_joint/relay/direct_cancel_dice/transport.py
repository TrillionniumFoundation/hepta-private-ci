"""Send a die from the root and only selected keys in return."""
from collections import Counter
from fractions import Fraction as F
from random import Random
from struct import Struct
from ..direct_repeated.study import check
from ..direct_cancel_match.wire import upload,decode,REPLY,UPLOAD,encode_key
from .law import WIDTH,slots


ROLL = Struct(">IB")


def exchange(keys,owners,rule,shared,seed,seq,fetch):
    check(set(keys)==set(owners),"part")
    groups = [[i for i in sorted(keys) if owners[i]==cell] for cell in range(8)]
    check(sum(map(len,groups))==len(keys),"partition")
    stats = Counter(bytes=0,seed=0,upload=0,reply=0,ack=0,packets=0,calls=0,buyers=len(keys),
                    expected_calls=F(0),expected_bytes=F(0))
    tables = {i:slots(row,rule) for i,row in keys.items()}
    root = Random(seed).randrange(WIDTH) if shared else None
    selected,reports = {},[]
    for c,items in enumerate(groups):
        if shared:
            value = root
            if c:
                roll = ROLL.pack(seq,root)
                tag,value = ROLL.unpack(roll)
                check(tag==seq and 0<=value<WIDTH,"order")
                stats["seed"] += len(roll)
        else:
            value = Random(seed*8+c).randrange(WIDTH)
        for i in items:
            selected[i] = tables[i][value]
        rows = tuple(dict.fromkeys(selected[i] for i in items))
        if shared and c:
            raw = upload(seq,rows,False)
            entries = decode(raw,seq,False)
            check(entries==rows,"request")
            stats["upload"] += len(raw)
            expected = F(UPLOAD.size+REPLY.size*2+ROLL.size)
            for w in range(WIDTH):
                distinct = {tables[i][w] for i in items}
                expected += F(sum(1+len(encode_key(x)) for x in distinct),WIDTH)
            stats["expected_bytes"] += expected
            reports.append(entries)
        else:
            reports.append(rows)

    storage,output = {},{}
    for c,items in enumerate(groups):
        if not shared:
            storage.clear()
        for x in reports[c]:
            if x not in storage:
                storage[x] = fetch(x)
                stats["calls"] += 1
        if c and shared:
            data = REPLY.pack(seq)+bytes(storage[x] for x in reports[c])
            check(REPLY.unpack_from(data)==(seq,),"sequence")
            stats["reply"] += len(data)
            returned = dict(zip(reports[c],data[REPLY.size:],strict=True))
            check(all(returned[selected[i]]==storage[selected[i]] for i in items),"answers")
            ack = REPLY.pack(seq)
            check(REPLY.unpack(ack)==(seq,),"ack")
            stats["ack"] += len(ack)
            stats["packets"] += 4
        else:
            returned = storage
        for i in items:
            x = selected[i]
            output[i] = (x,returned[x])
    stats["bytes"] = sum(stats[k] for k in ("seed","upload","reply","ack"))
    laws = []
    for ids in ([sorted(keys)] if shared else groups):
        if not ids:
            continue
        table = Counter(tuple(tables[i][w] for i in ids) for w in range(WIDTH))
        stats["expected_calls"] += F(sum(len(set(row))*n for row,n in table.items()),WIDTH)
        laws.append((ids,{row:F(n,WIDTH) for row,n in table.items()}))
    check(set(output)==set(keys),"complete")
    return output,laws,stats
