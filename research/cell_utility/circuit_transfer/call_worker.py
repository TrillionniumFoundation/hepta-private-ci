"""Stateless integer Cell worker. Only public, ordinal positions. No network I/O."""
import base64
from bisect import bisect_right
from hashlib import sha256
import json
import struct
from time import process_time_ns

N = (500,300)
IDS = ((28,29,30,31,32,33,34,35,36,37),(41,42,43,44,45,46,48,49,50,51))
ROLES = tuple(range(4))
SLOTS = tuple(range(10))
BINS = tuple(range(5))
PHASES = ("advertise","value","route","deliver")
HEADER = struct.Struct("<BBBBHH32s")
CODE = "cell-outcome-v1"


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def digest(x):
    return sha256(canonical(x)).hexdigest()


def enc(raw):
    return base64.b64encode(raw).decode()


def dec(text):
    raw = base64.b64decode(text,validate=True)
    check(enc(raw)==text,"encoding")
    return raw


def pack(values,bits):
    a = s = 0
    buf = bytearray()
    for v in values:
        check(type(v) is int and 0<=v<1<<bits,"word")
        a |= v<<s
        s += bits
        while s>=8:
            buf.append(a&255)
            s -= 8
            a >>= 8
    if s:
        buf.append(a)
    return bytes(buf)


def unpack(raw,bits,n):
    check(len(raw)==(bits*n+7)//8,"length")
    s = int.from_bytes(raw,"little")
    check(s>>(bits*n)==0,"padding")
    return [(s>>(bits*j))&((1<<bits)-1) for j in range(n)]


def own(role):
    return [i for i in SLOTS if i%4==role]


def emit(step,role,epoch,records):
    out = {}
    for dest in ROLES:
        block = [b for j,b in records if j==dest]
        payload = b"".join(block)
        header = HEADER.pack(1,step,role,dest,len(block),len(payload),bytes.fromhex(epoch))
        out[str(dest)] = enc(header+payload)
    return out


def incoming(job):
    check(sorted(job["inbox"])==list("0123"),"all senders")
    for src in ROLES:
        packet = dec(job["inbox"][str(src)])
        fields = HEADER.unpack_from(packet)
        v,step,s,r,count,n,epoch = fields
        check((v,step,s,r,epoch.hex())==(1,job["step"]-1,src,job["role"],job["epoch"]) and
              len(packet)==HEADER.size+n,"wrong packet")
        yield src,count,packet[HEADER.size:]


def bucket(v):
    return 0 if v&256 else 1+bisect_right((16,32,64,128),v)


def advertise(job,local):
    for (d,i),vals in local.items():
        row = bytes([d,i])+pack([bucket(v) for v in vals],3)
        for dest in ROLES:
            yield dest,row


def blocks(job):
    found = {}
    for src,count,raw in incoming(job):
        offset = 0
        for _ in range(count):
            d,i = struct.unpack_from("BB",raw,offset)
            check(d in (0,1) and i in own(src) and (d,i) not in found,"advertisement")
            end = offset+2+(3*N[d]+7)//8
            b = unpack(raw[offset+2:end],3,N[d])
            check(max(b)<=5,"reserved bucket")
            found[d,i] = b
            offset = end
        check(offset==len(raw),"trailing advertisement")
    check(len(found)==20,"missing origin")
    return found


def value(job,local):
    for (d,i),b in sorted(blocks(job).items()):
        for j in own(job["role"]):
            if i==j:
                continue
            score = [0]*5
            for code,x in zip(b,local[d,j]):
                if code:
                    score[code-1] += (200 if x&256 else 0)-(x&255)
            yield i%4,struct.pack("<BBB5i",d,i,j,*score)


def stats(job,local):
    result = {}
    for src,count,raw in incoming(job):
        check(len(raw)==23*count,"value packet")
        for d,i,j,*s in struct.iter_unpack("<BBB5i",raw):
            check((d,i) in local and j in own(src) and i!=j and (d,i,j) not in result,"value edge")
            b = [bucket(v) for v in local[d,i]]
            for k,r in enumerate(s):
                n = b.count(k+1)
                check(-250*n<=r<=199*n,"out of range")
            result[d,i,j] = s
    check(len(result)==len(local)*9,"missing edge")
    return result


def choose(d,i,absent,x,count):
    peers = [j for j in SLOTS if i!=j and j%4!=absent]
    table = []
    for k in BINS:
        def score(j):
            s = x[d,i,j]
            return int(s[k]*count+32*sum(s))
        top = min(peers,key=lambda j:(-score(j),IDS[d][j]))
        table.append(top if score(top)>0 else -1)
    return table


def route(job,local,details):
    x = stats(job,local)
    for (d,i),vals in sorted(local.items()):
        count = sum(not(v&256) for v in vals)
        data = local[1-d,i]
        for absent in range(-1,4):
            if absent==job["role"]:
                continue
            table = choose(d,i,absent,x,count)
            selected = [-1 if v&256 else table[bucket(v)-1] for v in data]
            details.append([d,absent,i,table,digest(selected)])
            for j in sorted(set(selected)-{-1}):
                body = pack([int(t==j) for t in selected],1)
                yield j%4,struct.pack("<BbBB",d,absent,i,j)+body


def deliver(job,local):
    hits = set()
    for src,count,raw in incoming(job):
        offset = 0
        for _ in range(count):
            d,a,i,j = struct.unpack_from("<BbBB",raw,offset)
            key = d,a,i,j
            check(key not in hits and d in (0,1) and -1<=a<4 and i in own(src) and
                  j in own(job["role"]) and i!=j and a not in (src,job["role"]),"delivery")
            hits.add(key)
            data = local[1-d,j]
            end = offset+4+(len(data)+7)//8
            mask = unpack(raw[offset+4:end],1,len(data))
            offset = end
            vals = [x for x,m in zip(data,mask) if m]
            check(bool(vals),"empty request")
            yield src,struct.pack("<BbBBHHI",*key,len(vals),sum(v>>8 for v in vals),
                                  sum(v&255 for v in vals))
        check(offset==len(raw),"trailing request")


def compute(job):
    step,r = job["step"],job["role"]
    check(job["code"]==CODE and step in ROLES and r in ROLES,"role or protocol")
    local = {}
    for d,i,data in job["rows"]:
        check(i in own(r) and d in (0,1) and (d,i) not in local,"ownership")
        vals = unpack(dec(data),9,N[d])
        check(all(1<=v&255<=250 for v in vals),"call bounds")
        local[d,i] = vals
    check(len(local)==2*len(own(r)),"coverage")
    check(step!=0 or job["inbox"]=={},"initial mailbox")
    details = []
    records = route(job,local,details) if step==2 else (advertise,value,None,deliver)[step](job,local)
    wires = emit(step,r,job["epoch"],list(records))
    return dict(step=step,role=r,epoch=job["epoch"],mail=wires,policies=details,input=digest(job))


def execute(data):
    start = process_time_ns()
    out = compute(json.loads(dec(data)))
    out["cpu_ns"] = process_time_ns()-start
    return canonical(out).decode()
