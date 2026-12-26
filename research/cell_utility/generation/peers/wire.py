"""Transport ONLY the pinned public simulation tables, without pickle or raw logs."""
from hashlib import sha256
import struct
import zlib
import numpy as np
from .cluster import K,require
from ..data import BOS,END

VERSION = 1
MAX_ROWS = 400_000
MAX_MASS = 10_000_000
MAX_BYTES = 12*MAX_ROWS+4096
HEADER = struct.Struct("<4sIBBIII")
REQUEST = struct.Struct("<IBB")
PREFIX = struct.Struct("<I")


def valid(keys,counts):
    require(keys.ndim==counts.ndim==1 and keys.dtype==counts.dtype==np.int64 and
            0<len(keys)==len(counts)<=MAX_ROWS,"table size")
    require(np.all((counts>0)&(counts<=MAX_MASS)) and counts.sum()<=MAX_MASS,"count limit")
    require(keys[0]>=0 and keys[-1]<1<<54 and np.all(keys[1:]>keys[:-1]),"not ordered")
    require(np.all((keys&511)<=END),"target symbol")
    pad = np.zeros(len(keys),bool)
    for i in range(1,6):
        b = (keys>>(i*9))&511
        require(np.all((b<END)|(b==BOS)) and np.all(~pad|(b==BOS)),"history symbol")
        pad = b==BOS


def put(out,k):
    require(0<=k<1<<54,"integer")
    while k>=128:
        out.append((k&127)|128)
        k >>= 7
    out.append(k)


def get(raw,at):
    value = 0
    for shift in range(0,56,7):
        if at>=len(raw):
            raise ValueError("truncated integer")
        b = raw[at]
        value |= (b&127)<<shift
        at += 1
        if b<128:
            require(shift==0 or b!=0,"overlong")
            require(value<1<<54,"integer range")
            return value,at
    raise ValueError("unterminated integer")


def pairs(keys,counts):
    prev = -1
    buf = bytearray()
    for k,n in zip(keys.tolist(),counts.tolist(),strict=True):
        put(buf,k-prev)
        put(buf,n)
        prev = k
    return bytes(buf)


def pack(slot,table,codec):
    keys,counts = table
    valid(keys,counts)
    require(0<=slot<K and codec in (0,1,2),"profile")
    if codec==0:
        raw = np.rec.fromarrays((keys,counts),formats="<u8,<u4").tobytes()
    else:
        raw = pairs(keys,counts)
        if codec==2:
            raw = zlib.compress(raw,6)
    frame = HEADER.pack(b"BC01",VERSION,slot,codec,len(keys),int(counts.sum()),len(raw))+raw
    require(len(frame)<=MAX_BYTES,"overflow")
    return frame


def decode(raw,slot,codec,expected):
    require(type(raw) is bytes and HEADER.size<=len(raw)<=MAX_BYTES,"frame length")
    tag,v,i,c,n,m,length = HEADER.unpack_from(raw)
    require(tag==b"BC01" and v==VERSION and i==slot and i<K and c==codec and c<=2,"profile")
    require(1<=n<=MAX_ROWS and n<=m<=MAX_MASS and length==len(raw)-HEADER.size,"bounds")
    require(sha256(raw).digest()==expected,"unexpected public table")
    buf = raw[HEADER.size:]
    if c==0:
        require(len(buf)==n*12,"fixed size")
        rows = np.frombuffer(buf,dtype=[("k","<u8"),("v","<u4")])
        keys,counts = rows["k"].astype(np.int64),rows["v"].astype(np.int64)
    else:
        if c==2:
            z = zlib.decompressobj()
            try:
                buf = z.decompress(buf,12*n+1)
            except zlib.error as exc:
                raise ValueError("compressed stream") from exc
            require(z.eof and not (z.unused_data or z.unconsumed_tail),"extra or incomplete bytes")
        require(2*n<=len(buf)<=12*n,"varint size")
        keys,counts = np.empty(n,np.int64),np.empty(n,np.int64)
        at,prev = 0,-1
        for j in range(n):
            delta,at = get(buf,at)
            count,at = get(buf,at)
            prev += delta
            require(delta>0 and prev<1<<54 and 0<count<=m,"invalid pair")
            keys[j],counts[j] = prev,count
        require(at==len(buf),"trailing data")
    valid(keys,counts)
    require(counts.sum()==m,"mass")
    return keys,counts


def send(pipe,msg):
    require(len(msg)<=MAX_BYTES,"oversize")
    payload = memoryview(PREFIX.pack(len(msg))+msg)
    size = len(payload)
    while payload:
        count = pipe.write(payload)
        require(count is not None and count>0,"short send")
        payload = payload[count:]
    return size


def exact(pipe,n):
    data = bytearray()
    while len(data)<n:
        chunk = pipe.read(n-len(data))
        require(chunk,"short read")
        data.extend(chunk)
    return bytes(data)


def receive(pipe):
    length, = PREFIX.unpack(exact(pipe,PREFIX.size))
    require(0<length<=MAX_BYTES,"frame length")
    return exact(pipe,length)
