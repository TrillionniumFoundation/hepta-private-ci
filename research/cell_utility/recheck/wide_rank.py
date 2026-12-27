"""Lossless subset ranks for WTC1. Can append to the peer source for stdin use."""
from math import comb

if __package__:
    import base64
    from hashlib import sha256
    import zlib
    from time import perf_counter_ns
    from .wide_peer import (BITS,FIELD,HEADER,ROW,decode,need,parse,envelope,
                            validate,evaluate,dispatch)


def number(x):
    result = k = 0
    while x:
        low = x&-x
        k += 1
        result += comb(low.bit_length()-1,k)
        x ^= low
    return result


def invert(n,k,u):
    need(0<=k<=n<=BITS and 0<=u<comb(n,k),"outside layer")
    x = 0
    # At the top of each loop u indexes a k-subset of range(n).
    width = comb(n,k)
    while k and n!=k:
        lower = width*(n-k)//n
        n -= 1
        if u<lower:
            width = lower
        else:
            width -= lower
            u -= lower
            x |= 1<<n
            k -= 1
    return x|((1<<k)-1)


def space(k):
    need(1<=k<=BITS,"empty or too wide")
    return ((comb(BITS,k)-1).bit_length()+7)//8


def compact(x):
    need(0<x<1<<BITS,"bitset")
    k = x.bit_count()
    b = space(k)
    if b+2<FIELD:
        return k.to_bytes(2,"little")+number(x).to_bytes(b,"little")
    return b"\0\0"+x.to_bytes(FIELD,"little")


def expand(buf,at):
    need(0<=at<=len(buf)-2,"layer")
    k = int.from_bytes(buf[at:at+2],"little")
    b = space(k) if k else FIELD
    end = at+2+b
    need(end<=len(buf),"truncated")
    u = int.from_bytes(buf[at+2:end],"little")
    if k:
        need(b+2<FIELD,"long form")
        return invert(BITS,k,u),end
    need(0<u<1<<BITS and space(u.bit_count())+2>=FIELD,"noncanonical raw")
    return u,end


def encode(rows,members,basis):
    validate(rows,members,7)
    need(len(basis)==32,"basis")
    wire = HEADER.pack(b"WRC1",members,7,len(rows),basis)
    wire += b"".join(bytes([i,t])+compact(x) for i,t,x in rows)
    return wire+sha256(wire).digest()


def unpack(buf,members,basis):
    need(72<=len(buf)<=72+128*(ROW.size+2),"length")
    magic,who,active,n,digest = HEADER.unpack_from(buf)
    need((magic,who,active,digest)==(b"WRC1",members,7,basis),"header")
    need(n<=128 and sha256(buf[:-32]).digest()==buf[-32:],"size or bytes")
    rows = []
    at = HEADER.size
    for _ in range(n):
        need(at+4<=len(buf)-32,"short id")
        i,t = buf[at:at+2]
        x,at = expand(buf,at+2)
        rows.append((i,t,x))
    need(at==len(buf)-32,"trailing or missing")
    validate(rows,members,7)
    return rows


def inflate(buf,members,basis):
    limit = 72+128*ROW.size
    z = zlib.decompressobj()
    out = z.decompress(buf,limit+1)
    need(len(out)<=limit and z.eof and not z.unused_data and not z.unconsumed_tail,"zlib extent")
    return parse(out,members,7,basis)


def transmit(payload):
    """Only ranked peer frames cross the participant boundary."""
    i,t = payload["rank"],payload["phase"]
    need(type(i) is int and 0<=i<4 and t in (0,1,2),"rank")
    basis = bytes.fromhex(payload["basis"])
    if t==0:
        old = decode(dispatch(payload)["send"])
        ranks = 1<<i
        rows = parse(old,ranks,7,basis)
    else:
        a = 1<<i if t==1 else (1<<i)|(1<<(i^1))
        b = 1<<(i^1) if t==1 else a^15
        need(a&b==0,"overlap")
        rows = sorted(unpack(decode(payload["left"]),a,basis)+
                      unpack(decode(payload["right"]),b,basis))
        ranks = a|b
        old = envelope(rows,ranks,7,basis)
    packed = encode(rows,ranks,basis)
    need(envelope(unpack(packed,ranks,basis),ranks,7,basis)==old,"restore")
    out = dict(rank=i,phase=t,bytes=len(packed),packet=sha256(packed).hexdigest(),
               prior=sha256(old).hexdigest())
    if t<2:
        out["send"] = base64.b64encode(packed).decode()
    else:
        q = zlib.decompress(decode(payload["queries"]))
        need(len(q)==512*FIELD,"query shape")
        queries = [int.from_bytes(q[j:j+FIELD],"little") for j in range(0,len(q),FIELD)]
        need(all(x<1<<BITS for x in queries),"query")
        out["results"],out["ns"] = evaluate(old,basis,queries)
    return out
