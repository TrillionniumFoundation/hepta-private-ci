"""Episode statistics for a public simulator. Pure Python, no agent, file or network access."""
import base64
from collections import Counter
from hashlib import sha256
from itertools import combinations_with_replacement
import json
import re
import struct
import zlib

OLD = ("reply","disable_roaming","enable_roaming","get_bills_for_customer",
       "get_customer_by_id","get_customer_by_name","get_customer_by_phone","get_data_usage",
       "get_details_by_id","refuel_data","resume_line","send_payment_request","suspend_line",
       "transfer_to_human_agents")


def check(ok,why):
    if not ok:
        raise ValueError(why)


def natural(i,limit):
    return type(i) is int and 0<=i<limit


def symbols(names):
    check(all(type(x) is str and re.fullmatch("[A-Za-z0-9_]{1,80}",x)
              for x in names),"symbol")
    return sorted(set(names)-set(OLD))


def lifted(episodes):
    check(len(episodes)==8,"batch")
    events = [a for e in episodes for a in e]
    names = symbols([x for _,_,history,act in events for x in history+[act]])
    check(0<len(events)<=4095 and len(names)<=64,"block")
    ix = {x:i for i,x in enumerate(names)}
    rows = []
    for left,right,history,act in events:
        check(natural(left,2**64) and natural(right,2**64),"binary input")
        ever = sum(1<<ix[h] for h in set(history) if h in ix)
        last = ix.get(history[-1],64) if history else 64
        col = OLD.index(act) if act in OLD else 14+ix[act]
        rows.append((left,right,ever,last,col))
    return names,rows


def nz(x,offset):
    while x:
        low = x&-x
        yield offset+low.bit_length()-1
        x ^= low


def compact(data):
    return json.dumps(data,separators=(",",":"),sort_keys=True).encode("ascii")


def seal(header,body):
    return compact(header)+b"\n"+body


def packet(index,episodes):
    # Index identifies stream, source slot, 32-episode interval, and enrollment.
    check(len(index)==4 and all(natural(x,n) for x,n in zip(index,(6,4,4,65536))),"index")
    names,rows = lifted(episodes)
    gram,h = Counter(),Counter()
    active,labels = set(),set()
    for x,t,mask,prev,y in rows:
        keys = list(nz(x,0))+[64]
        if prev!=64:
            keys.append(65+prev)
        keys.extend(nz(mask,129))
        keys.extend(nz(t,193))
        active.update(keys)
        labels.add(y)
        gram.update(combinations_with_replacement(keys,2))
        h.update((j,y) for j in keys)
    coords = sorted(active)
    targets = sorted(labels)
    g = [gram[q] for q in combinations_with_replacement(coords,2)]
    b = [h[j,y] for j in coords for y in targets]
    header = [1,list(index),len(rows),names]
    body = struct.pack("<%dH"%(len(g)+len(b)),*(g+b))
    summary = seal(header+[coords,targets],body)
    # Same local dictionary, unordered CT rows, no episode or sample identifiers.
    direct = seal(header,b"".join(sorted(struct.pack("<QQQBB",*v) for v in rows)))
    return summary,direct


def inflate(data):
    check(type(data) is bytes and len(data)<=140000,"transport")
    decoder = zlib.decompressobj()
    try:
        raw = decoder.decompress(data,140001)
    except zlib.error as exc:
        raise ValueError("deflate") from exc
    check(decoder.eof and not decoder.unused_data and len(raw)<=140000,"envelope")
    return raw


def parse(raw):
    meta,sep,body = raw.partition(b"\n")
    check(sep and len(meta)<10000,"metadata")
    values = json.loads(meta)
    check(type(values) is list and compact(values)==meta,"canonical array")
    version,index,n,names,coords,targets = values
    check(type(version) is int and version==1 and type(index) is list and len(index)==4
          and all(natural(x,b) for x,b in zip(index,(6,4,4,65536))),"record type")
    check(natural(n,4096) and n and type(names) is list and len(names)<=64
          and names==symbols(names),"dictionary")
    for v,maxval in ((coords,257),(targets,14+len(names))):
        check(type(v) is list and 1<=len(v)<=maxval and all(natural(i,maxval) for i in v)
              and v==sorted(set(v)),"coordinates")
    used = {(j-65)%64 for j in coords if 65<=j<193}
    check(64 in coords and used|{j-14 for j in targets if j>=14}==set(range(len(names))),
          "symbol coverage")
    check(all(j+64 in coords for j in coords if 65<=j<129),"past action")
    width,k = len(coords),len(targets)
    cells = width*(width+1)//2+width*k
    check(len(body)==2*cells,"size")
    data = struct.unpack("<%dH"%cells,body)
    check(max(data)<=n,"range")
    return index,n,names,coords,targets,data


def compute(bundles):
    out = []
    for index,episodes in bundles:
        summary,direct = packet(index,episodes)
        coded = zlib.compress(summary,9)
        out.append([index,sha256(summary).hexdigest(),len(summary),len(coded),
                    len(direct),len(zlib.compress(direct,9)),base64.b64encode(coded).decode("ascii")])
    return out


def relay(text):
    batches = json.loads(zlib.decompress(base64.b64decode(text,validate=True)))
    print(compact(compute(batches)).decode("ascii"))


if __name__=="__main__":
    import sys
    relay(sys.stdin.read().strip())
