"""Lossless transport of already-supplied textual fields for a local consumer.

No action is performed. CRC detects accidental corruption, it does not grant
any form of trust. All calls must bind to an independent order manifest.
"""
import zlib
from hashlib import sha256


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def item(s,n):
    check(type(s)==str,"field type")
    b=s.encode("utf8")
    check(len(b)<1<<(8*n),"field length")
    return len(b).to_bytes(n,"big")+b


def encode(record):
    check(type(record)==dict and set(record)=={"service","method","parameters"},"record")
    fields=record["parameters"]
    check(type(fields)==dict and len(fields)<256 and all(type(k)==str and k for k in fields),"keys")
    check(record["service"] and record["method"],"missing identity")
    b=item(record["service"],1)+item(record["method"],1)+bytes([len(fields)])
    return b+b"".join(item(k,1)+item(fields[k],2) for k in sorted(fields))


def decode(data):
    check(type(data)==bytes,"body")
    pos=0
    def take(size):
        nonlocal pos
        check(0<=size<=len(data)-pos,"bounds")
        pos+=size
        return data[pos-size:pos]
    def get(n):
        return take(int.from_bytes(take(n),"big")).decode("utf8")
    svc=get(1)
    method=get(1)
    fields={}
    for _ in range(take(1)[0]):
        key=get(1)
        check(key not in fields,"repeated parameter")
        fields[key]=get(2)
    result={"service":svc,"method":method,"parameters":fields}
    check(pos==len(data) and encode(result)==data,"noncanonical")
    return result


def frames(seq,obj):
    check(type(seq)==int and 0<seq<65536,"sequence")
    code=encode(obj)
    address=seq.to_bytes(2,"big")
    raw=code+zlib.crc32(address+code).to_bytes(4,"big")
    n=(len(raw)+29)//30
    check(n<=255,"too long")
    out=[]
    for j in range(n):
        chunk=raw[30*j:30*j+30]
        rawbits=int.from_bytes(address+bytes([j,n,len(chunk)])+chunk.ljust(30,b"\0"),"big")
        out.append([(rawbits>>(5*k))&31 for k in range(55,-1,-1)])
    return out


def restore(seq,parts,manifest):
    check(type(seq)==int and 0<seq<65536 and 0<len(parts)<=510,"limits")
    store={}
    total=None
    for row in parts:
        check(len(row)==56 and all(type(u)==int and 0<=u<32 for u in row),"frame alphabet")
        payload=sum(u<<(5*(55-i)) for i,u in enumerate(row)).to_bytes(35,"big")
        check(seq==int.from_bytes(payload[:2],"big"),"wrong order")
        slot,n,size=payload[2:5]
        check(slot<n and (total is None or total==n) and 0<size<=30 and
              (slot==n-1 or size==30) and not any(payload[5+size:]),"header or padding")
        total=n
        data=payload[5:5+size]
        check(store.setdefault(slot,data)==data,"conflicting retries")
    check(len(store)==total,"missing frames")
    raw=b"".join(store[i] for i in range(total))
    code=raw[:-4]
    check(len(raw)>=4 and int.from_bytes(raw[-4:],"big")==zlib.crc32(seq.to_bytes(2,"big")+code),
          "transit corruption")
    check(sha256(code).digest()==manifest,"unbound call")
    return decode(code)
