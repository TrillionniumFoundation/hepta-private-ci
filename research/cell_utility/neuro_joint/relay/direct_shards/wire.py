"""In-memory application frames. All lengths include the same 20-byte envelope."""
from struct import Struct

import numpy as np

from ..model import check
from ..reduction.range.codecs import contract
from ..sparse_ingress.codec import decode,encode
from ..transport.frames import HEADER


MAGIC = b"DSH1"
COUNT = Struct("<I")
DENSE,SPARSE,RAW,LOCAL,REPLICA,MODEL,ACK,INPUT,PARTIAL,ANSWER = range(10)
N = 321
TRI = np.triu_indices(N)
ELEMENTS = len(TRI[0])+N
BITS = (8,12,16,24)
WIDTH = {8:3,12:4,16:5,24:7}


def frame(kind,node,n,raw,bits=0,seq=0):
    check(type(raw) is bytes and 1<=n<=512 and 0<=node<=8,"frame")
    return HEADER.pack(MAGIC,bits,seq,kind,node,n,len(raw))+raw


def body(packet,kind,node,n,bits=0,seq=0):
    check(len(packet)>=HEADER.size,"truncated frame")
    meta = HEADER.unpack_from(packet)
    check(meta==(MAGIC,bits,seq,kind,node,n,len(packet)-HEADER.size),"unexpected frame")
    return packet[HEADER.size:]


def compact(v):
    check(v.shape==(ELEMENTS,) and v.dtype==np.dtype("<f8") and np.isfinite(v).all(),"moments")
    mask = v.view("<u8")!=0
    return np.packbits(mask,bitorder="little").tobytes()+v[mask].tobytes()


def restore(raw):
    size = (ELEMENTS+7)//8
    check(len(raw)>=size,"incomplete bitmap")
    flags = np.unpackbits(np.frombuffer(raw[:size],"u1"),bitorder="little")
    selected = flags[:ELEMENTS].astype(bool)
    check(not flags[ELEMENTS:].any() and len(raw)==size+8*int(selected.sum()),"bitmap")
    values = np.frombuffer(raw[size:],"<f8")
    check(np.isfinite(values).all() and np.all(values.view("<u8")!=0),"noncanonical moment")
    out = np.zeros(ELEMENTS)
    out[selected] = values
    return out


def serialize(kind,node,n,raw):
    packet = frame(kind,node,n,COUNT.pack(n)+raw)
    msg = body(packet,kind,node,n)
    check(COUNT.unpack_from(msg)==(n,),"owner size")
    return msg[COUNT.size:],len(packet)


def raw_rows(node,x,y):
    n = len(x)
    check(0<n<=512 and len(y)==n and np.isin(y,(0,1)).all(),"rows")
    labels = np.packbits(y.astype("u1"),bitorder="little").tobytes()
    raw,size = serialize(RAW,node,n,labels+encode(x))
    z = np.unpackbits(np.frombuffer(raw[:len(labels)],"u1"),bitorder="little")
    check(np.array_equal(z[:n],y) and not z[n:].any() and decode(raw[len(labels):],n,320).tobytes()
          ==x.tobytes(),"raw input")
    return size


def integer_blob(values,width):
    check(values.dtype==np.dtype("<i8") and values.ndim==1 and 1<=width<=8,"signed integers")
    return b"".join(int(v).to_bytes(width,"little",signed=True) for v in values)


def integers(raw,n,width):
    check(len(raw)==n*width and n>0 and 1<=width<=8,"vector width")
    return np.fromiter((int.from_bytes(raw[i:i+width],"little",signed=True)
                       for i in range(0,len(raw),width)),dtype=np.int64,count=n)


def quantize(values,bits):
    check(bits in BITS and np.isfinite(values).all() and np.max(abs(values))<=21.,"scale")
    return np.rint(values.astype(float)*(1<<bits)).astype(np.int64)


def setup(beta,bits,central=False):
    check(beta.shape==(N,) and np.linalg.norm(beta)<=21.,"coefficient norm")
    q = quantize(beta,bits)
    out = {}
    charge = 0
    for node in ((8,) if central else range(8)):
        v = q if central else np.r_[q[:int(node==0)],q[1+node::8]]
        raw = v.astype("<i4").tobytes()
        pkt = frame(MODEL,node,1,raw,bits)
        out[node] = np.frombuffer(body(pkt,MODEL,node,1,bits),"<i4").astype(np.int64)
        check(np.array_equal(out[node],v),"coefficient packet")
        ack = frame(ACK,node,1,b"",bits)
        check(body(ack,ACK,node,1,bits)==b"","ack")
        charge += len(pkt)+len(ack)
    return out,charge


def batch(x,bits,model,seq,central=False):
    contract(x)
    check(x.shape==(len(x),320) and 1<=len(x)<=512,"task")
    n = len(x)
    sums = np.zeros(n,np.int64)
    ingress = partial = 0
    nodes = (8,) if central else range(8)
    bound = 1<<(2*bits+6)
    for node in nodes:
        block = x if central else x[:,node::8].copy()
        f = frame(INPUT,node,n,encode(block),bits,seq)
        v = decode(body(f,INPUT,node,n,bits,seq),n,block.shape[1])
        check(v.tobytes()==block.tobytes(),"lossless")
        ingress += len(f)
        z = quantize(v,bits)
        w = model[node]
        if node in (0,8):
            result = z@w[1:]+w[0]*(1<<bits)
        else:
            result = z@w
            check(np.max(abs(result))<bound,"dot product bound")
            raw = integer_blob(result,WIDTH[bits])
            pkt = frame(PARTIAL,node,n,raw,bits,seq)
            restored = integers(body(pkt,PARTIAL,node,n,bits,seq),n,WIDTH[bits])
            check(np.array_equal(restored,result),"partial mismatch")
            result = restored
            partial += len(pkt)
        sums += result
    clipped = np.clip(sums/(1<<(2*bits)),0.,1.)
    reply = frame(ANSWER,nodes[0],n,clipped.astype("<f8").tobytes(),bits,seq)
    answer = np.frombuffer(body(reply,ANSWER,nodes[0],n,bits,seq),"<f8")
    check(np.array_equal(clipped,answer),"return value")
    return sums,answer,dict(ingress=ingress,partial=partial,answer=len(reply),
                           total=ingress+partial+len(reply))
