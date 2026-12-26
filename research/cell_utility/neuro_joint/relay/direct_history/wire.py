"""Exact binary moments and rounded low-dimensional models in versioned application frames."""
from math import frexp,ldexp
from struct import Struct

import numpy as np

from ..direct_rows.codec import compress,expand
from ..direct_shards.wire import COUNT,body,frame
from ..model import check
from ..transport.frames import HEADER


RAW,ZIPPED,CENTER,ACK = range(90,94)
EXP = Struct("<h")
DIMS = (17,33,65)
PRECISIONS = (4,8,32,64)


def stats(a,y):
    check(a.shape==(len(y),a.shape[1]) and a.shape[1] in DIMS and 0<len(y)<=512
          and y.shape==(len(a),) and np.isin(y,(0,1)).all() and np.isin(a,(0,1)).all()
          and np.all(a[:,0]==1),"binary design")
    d = a.shape[1]
    z = a.astype(float)
    matrix = z.T@z
    return np.r_[matrix[np.triu_indices(d)],z.T@y].astype("<i8")


def encode(state,n,node,seq):
    check(1<=node<=7 and 1<=n<=512 and state[0]==n and state.dtype==np.dtype("<i8")
          and np.all((0<=state)&(state<=n)),"counts")
    raw = state.astype("<u2").tobytes()
    small = compress(raw)
    kind,value = (ZIPPED,small) if len(small)<len(raw) else (RAW,raw)
    return frame(kind,node,n,COUNT.pack(n)+value,seq=seq),HEADER.size+COUNT.size+len(raw)


def decode(blob,node,seq,d):
    check(d in DIMS and len(blob)>=HEADER.size+COUNT.size,"count frame")
    _,_,_,kind,_,n,_ = HEADER.unpack_from(blob)
    check(kind in (RAW,ZIPPED) and 0<n<=512,"count kind")
    data = body(blob,kind,node,n,seq=seq)
    check(COUNT.unpack_from(data)==(n,),"count header")
    length = d*(d+3)
    raw = data[COUNT.size:]
    if kind==ZIPPED:
        raw = expand(raw,length)
    check(len(raw)==length,"count bytes")
    v = np.frombuffer(raw,"<u2").astype("<i8")
    check(v[0]==n and np.max(v)<=n,"counts")
    gram = np.zeros((d,d),np.int64)
    gram[np.triu_indices(d)] = v[:-d]
    check(np.array_equal(np.diag(gram),gram[0]) and np.all(v[-d:]<=gram[0]),"margins")
    return v


def size(d,bits):
    check(d in DIMS and bits in PRECISIONS,"format")
    return (d*bits+7)//8+(EXP.size if bits<32 else 0)


def pack(beta,bits):
    d = len(beta)
    check(beta.shape==(d,) and np.isfinite(beta).all(),"center")
    if bits>=32:
        raw = beta.astype("<f4" if bits==32 else "<f8").tobytes()
    else:
        high = (1<<(bits-1))-1
        peak = float(np.max(abs(beta)))
        exponent = max(-149,frexp(peak)[1]-(bits-1)) if peak else -149
        exponent += int(peak>ldexp(high,exponent))
        check(-149<=exponent<=127,"exponent")
        values = np.rint(np.ldexp(beta,-exponent))
        check(np.max(abs(values))<=high,"codes")
        q = values.astype("i1")
        if bits==4:
            padded = np.r_[q.view("u1"),np.uint8(0)]&15
            blob = (padded[::2]|(padded[1::2]<<4)).tobytes()
        else:
            blob = q.tobytes()
        raw = EXP.pack(exponent)+blob
    check(len(raw)==size(d,bits),"payload")
    return raw


def unpack(raw,d,bits):
    check(len(raw)==size(d,bits),"width")
    if bits>=32:
        beta = np.frombuffer(raw,"<f4" if bits==32 else "<f8").astype(float)
    else:
        exponent, = EXP.unpack_from(raw)
        check(-149<=exponent<=127,"exponent")
        if bits==4:
            codes = np.frombuffer(raw,"u1",offset=EXP.size)
            check(int(codes[-1])<16,"padding")
            q = np.empty(d,"i1")
            q[::2],q[1::2] = codes&15,codes[:-1]>>4
            q[q>=8] -= 16
        else:
            q = np.frombuffer(raw,"i1",offset=EXP.size)
        check(int(q.min())>-(1<<(bits-1)),"reserved")
        beta = np.ldexp(q.astype(float),exponent)
    check(np.isfinite(beta).all(),"decoded")
    return beta


def publish(centers,bits,seq):
    check(len(centers)==8,"roster")
    received,paid = [],0
    for node,beta in enumerate(centers):
        raw = pack(beta,bits)
        if node:
            blob = frame(CENTER,node,1,raw,bits=bits,seq=seq)
            raw = body(blob,CENTER,node,1,bits=bits,seq=seq)
            paid += len(blob)
        value = unpack(raw,len(beta),bits)
        check(pack(value,bits)==raw,"wire reconstruction")
        received.append(value)
    return received,paid


def acknowledge(seq):
    paid = 0
    for node in range(1,8):
        packet = frame(ACK,node,1,bytes([1]),seq=seq)
        check(body(packet,ACK,node,1,seq=seq)==bytes([1]),"receipt")
        paid += len(packet)
    return paid
