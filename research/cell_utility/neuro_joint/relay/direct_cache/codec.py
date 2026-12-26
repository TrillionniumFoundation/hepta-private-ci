"""Canonical coding of the already quantized lexical payload, without changing any symbol."""
from struct import Struct

import numpy as np

from ..direct_lexical.wire import EXP,width
from ..model import check


HEAD = Struct("<hBH")
SIZE = width(4)


def split(raw):
    check(len(raw)==SIZE,"lexical input")
    exp = np.asarray(EXP.unpack_from(raw),dtype=int)
    codes = np.frombuffer(raw,"u1",offset=16)
    q = np.empty(256,dtype="i1")
    q[::2],q[1::2] = codes&15,codes>>4
    q[q>=8] -= 16
    check(q.min()>=-7 and exp.min()>=-149 and exp.max()<=127,"quantizer bounds")
    return exp,q


def join(e,q):
    check(-149<=e.min() and e.max()<=127 and q.min()>=-7 and q.max()<=7,"decoded range")
    n = q.astype("i1").view("u1")&15
    return EXP.pack(*e)+(n[::2]|(n[1::2]<<4)).tobytes()


def select(u,w):
    sizes = [32*(k+1)+(u>>k).sum(axis=1) for k in range(3)]
    return np.argmin(np.stack([*sizes,np.full(8,32*w)]),axis=0).tolist()


def pack(raw,base=None):
    exp,q = split(raw)
    bits = 4 if base is None else 5
    if base is not None:
        old,p = split(base)
        exp,q = exp-old,q-p
    low = int(exp.min())
    w = (int(exp.max())-low).bit_length()
    e = sum((int(v)-low)<<(i*w) for i,v in enumerate(exp))
    values = np.where(q>=0,q*2,-q*2-1).reshape(8,32)
    modes = select(values,bits)
    selector = sum(k<<(2*j) for j,k in enumerate(modes))
    stream = count = 0
    for k,block in zip(modes,values.tolist(),strict=True):
        if k==3:
            for v in block:
                stream |= v<<count
                count += bits
        else:
            mask = (1<<k)-1
            for v in block:
                count += v>>k
                stream |= (1+((v&mask)<<1))<<count
                count += k+1
    check(count<=256*bits,"fixed option")
    return HEAD.pack(low,w,selector)+e.to_bytes(w,"little")+stream.to_bytes((count+7)//8,"little")


def unpack(raw,base=None,*,missing=False):
    delta = base is not None or missing
    bits = 5 if delta else 4
    check(HEAD.size<=len(raw)<=HEAD.size+10+32*bits,"packet")
    low,w,modes = HEAD.unpack_from(raw)
    check(w<=(10 if delta else 9) and len(raw)>=HEAD.size+w,"exponent width")
    prefix = int.from_bytes(raw[HEAD.size:HEAD.size+w],"little")
    e = np.array([low+((prefix>>(i*w))&((1<<w)-1)) for i in range(8)],dtype=int)
    check(e.min()==low and (int(e.max())-low).bit_length()==w,"non-minimal exponent code")
    blob = raw[HEAD.size+w:]
    stream = int.from_bytes(blob,"little")
    count = 0
    values = []
    maximum = 28 if delta else 14
    for j in range(8):
        k = (modes>>(2*j))&3
        for _ in range(32):
            if k==3:
                value = stream&((1<<bits)-1)
                stream >>= bits
                count += bits
            else:
                check(stream>0,"truncated unary")
                z = (stream&-stream).bit_length()-1
                stream >>= z+1
                value = (z<<k)|(stream&((1<<k)-1))
                stream >>= k
                count += z+1+k
            check(value<=maximum,"unused integer code")
            values.append(value)
    check(not stream and (count+7)//8==len(blob),"tail")
    v = np.asarray(values,dtype=int)
    selected = select(v.reshape(8,32),bits)
    check(modes==sum(k<<(2*j) for j,k in enumerate(selected)),"non-minimal selector")
    q = np.where(v&1,-1-(v>>1),v>>1)
    if missing:
        check(-276<=e.min() and e.max()<=276,"delta exponents")
        return None
    if base is not None:
        old,p = split(base)
        e,q = old+e,p+q
    return join(e,q)
