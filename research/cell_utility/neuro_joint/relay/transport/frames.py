"""Length-delimited local streams. Trusted peers, ordered versioned streams."""
from struct import Struct

import numpy as np

from ..model import check
from ..gradient_bounds.codec import allocation
from ..reduction.range.codecs import bounds


HEADER = Struct("<4sIIBBHI")
MAGIC = b"HPR1"
# Actual inside frames, inside bytes sent to remotes, inside bytes received.
COUNTERS = Struct("<III")
HELLO,MODEL,READY,CENTRAL,FULL,COMPRESSED,SINGLE,INITIAL,ASK,REPLY,STATUS,STOP,BYE = range(13)
CLIENT_MODES = (CENTRAL,FULL,COMPRESSED,SINGLE)
STANDALONE = 8
TIMEOUT = 60.
SIZES = (("b",(5,)),("u",(5,4)),("c",(4,)),("r",(4,)),("o",(1,)))


def read(sock,n):
    check(0<=n<=512*320*4,"length")
    buf = bytearray(n)
    view = memoryview(buf)
    while view:
        got = sock.recv_into(view)
        if got==0:
            raise EOFError("partial frame")
        view = view[got:]
    return bytes(buf)


def transmit(sock,version,seq,kind,node,n,raw=b""):
    check(isinstance(raw,bytes),"bytes")
    header = HEADER.pack(MAGIC,version,seq,kind,node,n,len(raw))
    sock.sendall(header+raw)
    return len(raw)+HEADER.size


def receive(sock,node,*,version=None,seq=None,kinds=(),n=None):
    magic,v,s,k,endpoint,rows,size = HEADER.unpack(read(sock,HEADER.size))
    check(magic==MAGIC and node==endpoint and k in kinds and rows<=512,"frame")
    check((version is None or version==v) and (seq is None or s==seq) and
          (n is None or n==rows),"out of order")
    return v,s,k,rows,read(sock,size)


def model_bytes(p,node):
    w = p["w"].astype("<f4")
    power = bounds(w.astype(float))[1].astype("<f8")
    width = allocation(p).astype("u1")
    if node!=STANDALONE:
        w = w[node::8]
    if node in (0,STANDALONE):
        body = w.tobytes()+b"".join(p[k].astype("<f4").tobytes() for k,_ in SIZES)
        return body+power.tobytes() if node==0 else body
    return w.tobytes()+power[node:node+1].tobytes()+width.tobytes()


def unpack_model(raw,node):
    source = memoryview(raw)
    def extract(shape,fmt="<f4"):
        nonlocal source
        size = int(np.prod(shape))*np.dtype(fmt).itemsize
        check(size<=len(source),"truncated model")
        value = np.frombuffer(source[:size],fmt).reshape(shape).astype(float)
        source = source[size:]
        check(np.isfinite(value).all(),"model")
        return value
    p = dict(w=extract((320 if node==STANDALONE else 40,5)))
    if node in (0,STANDALONE):
        p.update({k:extract(shape) for k,shape in SIZES})
        if node==0:
            p["power"] = extract((8,),"<f8")
    else:
        p.update(power=extract((1,),"<f8")[0],width=extract((5,),"u1").astype(np.int64))
        check((p["width"]==6).sum()==2 and np.isin(p["width"],(5,6)).all(),"allocation")
    check(not source,"trailing model")
    return p


def unpack_input(raw,n,node):
    width = 320 if node==STANDALONE else 40
    check(0<n<=512 and len(raw)==n*width*4,"features")
    x = np.frombuffer(raw,"<f4").reshape(n,width).astype(float)
    check(np.isfinite(x).all(),"finite")
    return x
