"""Rows in two exact representations with optional bounded deflate."""
import zlib

import numpy as np

from ..direct_shards.wire import COUNT,RAW,body,frame
from ..model import check
from ..sparse_ingress.codec import decode,encode


KINDS = ("bitmap","bitmap_z","ray","ray_z")
OPCODE = dict(zip(KINDS,(RAW,42,43,44),strict=True))


def normalized(values):
    v = values.astype(float)
    return (v/np.sqrt(v@v)).astype("<f4") if len(v) else v.astype("<f4")


def counts(values):
    """Recover an admissible integer representative of a normalized row."""
    x = values.astype(float)
    if not len(x):
        return np.empty(0,dtype=np.int64)
    if len(x)>64:
        return None
    ratio = x/np.min(abs(x))
    for m in range(1,1+64//len(x)):
        v = np.rint(m*ratio)
        if abs(v).sum()>64:
            break
        if normalized(v).tobytes()==values.tobytes():
            return v.astype(np.int64)
    return None


def row_code(x,y):
    words = x.view("<u4")
    if np.any(words==0x80000000):
        return None
    check(np.isin(x[:,:64],(0.,1.)).all(),"history")
    history = np.packbits(x[:,:64].astype("u1"),axis=1,bitorder="little")
    out = bytearray()
    for prefix,row,label in zip(history,x[:,64:],y,strict=True):
        columns = np.flatnonzero(row)
        values = counts(row[columns])
        if values is None:
            return None
        out.extend(prefix.tobytes())
        out.append((int(label)<<7)|len(columns))
        packed = bits = 0
        for col,value in zip(columns.tolist(),values.tolist(),strict=True):
            high = int(abs(value)>1)
            z = col | (int(value<0)<<8) | (high<<9)
            if high:
                z |= (abs(value)-1)<<10
            packed |= z<<bits
            bits += 10+6*high
        out.extend(packed.to_bytes((bits+7)//8,"little"))
    return bytes(out)


def decode_rows(raw,n):
    check(1<=n<=512 and 9*n<=len(raw)<=89*n,"row length")
    x = np.zeros((n,320),"<f4")
    y = np.zeros(n,"<f4")
    pos = 0
    for i in range(n):
        check(pos+9<=len(raw),"row header")
        x[i,:64] = np.unpackbits(np.frombuffer(raw,"u1",count=8,offset=pos),bitorder="little")
        y[i] = raw[pos+8]>>7
        count = raw[pos+8]&127
        check(count<=64,"nonzero count")
        pos += 9
        bits = packed = total = 0
        columns,values = [],[]
        for _ in range(count):
            while bits<10:
                check(pos<len(raw),"entry")
                packed |= raw[pos]<<bits
                bits += 8
                pos += 1
            index = packed&255
            sign = -1 if packed&256 else 1
            large = packed&512
            bits,packed = bits-10,packed>>10
            check(not columns or index+64>columns[-1],"order")
            amount = 1
            if large:
                if bits<6:
                    check(pos<len(raw),"magnitude")
                    packed |= raw[pos]<<bits
                    bits += 8
                    pos += 1
                amount += packed&63
                bits,packed = bits-6,packed>>6
                check(amount>1,"magnitude")
            total += amount
            check(total<=64,"total count")
            columns.append(index+64)
            values.append(sign*amount)
        check(packed==0 and 0<=bits<8,"padding")
        if columns:
            x[i,columns] = normalized(np.asarray(values))
    check(pos==len(raw),"tail")
    return x,y


def bitmap(x,y):
    return np.packbits(y.astype("u1"),bitorder="little").tobytes()+encode(x)


def decode_bitmap(raw,n):
    count = (n+7)//8
    check(count<=len(raw),"label count")
    y = np.unpackbits(np.frombuffer(raw,"u1",count=count),bitorder="little")
    check(not y[n:].any(),"labels")
    return decode(raw[count:],n,320),y[:n].astype("<f4")


def compress(raw):
    return zlib.compress(raw,level=9)


def expand(raw,limit):
    try:
        obj = zlib.decompressobj()
        out = obj.decompress(raw,limit+1)
    except zlib.error as exc:
        raise ValueError("stream") from exc
    check(obj.eof and not obj.unused_data and not obj.unconsumed_tail and len(out)<=limit,"size")
    return out


def packet(kind,node,n,raw):
    return frame(OPCODE[kind],node,n,COUNT.pack(n)+raw)


def recover(blob,kind,node,n):
    check(1<=n<=512 and 1<=node<8,"owner")
    raw = body(blob,OPCODE[kind],node,n)
    check(len(raw)>=COUNT.size and COUNT.unpack_from(raw)==(n,),"count")
    raw = raw[COUNT.size:]
    ray = kind.startswith("ray")
    if kind.endswith("_z"):
        raw = expand(raw,89*n if ray else (n+7)//8+1072*n)
    return decode_rows(raw,n) if ray else decode_bitmap(raw,n)
