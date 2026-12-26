"""Losslessly transmit local integer statistics. Only trusted public replays are in scope."""
import struct
import zlib

import numpy as np
from scipy import sparse

from talk_data import need
from talk_topology import decode,entries

SCHEMA = struct.Struct("<4sHHBI")
SIZE = struct.Struct("<I")
GRAM = (2055,2055)
CROSS = (2056,157)


def pack(a):
    m,n = a.shape
    need(0<m<65536 and 0<n<65536)
    need(a.has_canonical_format)
    lengths = np.diff(a.indptr)
    need(len(lengths)==m and np.all((lengths>=0)&(lengths<=n)))
    i = a.indices.astype(np.int64)
    need(np.all((i>=0)&(i<n)))
    col = np.diff(i,prepend=0) if i.size else i
    first = a.indptr[:-1][lengths>0]
    col[first] = i[first]+1
    need(np.all((col>0)&(col<=n)))
    data = a.data
    need(np.isfinite(data).all() and np.all(data!=0) and
         np.all(data>=-2147483648) and np.all(data<=2147483647) and
         np.array_equal(data,data.astype("<i4")))
    w = next(w for w in (1,2,4) if np.array_equal(data,data.astype(f"<i{w}")))
    return (SCHEMA.pack(b"INT1",m,n,w,len(data))+lengths.astype("<u2").tobytes()+
            col.astype("<u2").tobytes()+data.astype(f"<i{w}").tobytes())


def unpack(buf,shape):
    need(len(buf)>=SCHEMA.size)
    marker,m,n,w,nz = SCHEMA.unpack_from(buf)
    need((m,n)==shape and marker==b"INT1" and w in (1,2,4) and 0<m<=2056 and 0<n<=2055)
    need(nz<=m*n and len(buf)==SCHEMA.size+2*m+(2+w)*nz)
    lengths = np.frombuffer(buf,"<u2",m,SCHEMA.size).astype(np.int64)
    ptr = np.r_[0,lengths.cumsum()]
    need(np.all(lengths<=n) and ptr[-1]==nz)
    pos = SCHEMA.size+2*m
    delta = np.frombuffer(buf,"<u2",nz,pos)
    need(np.all(delta>0))
    end = delta.cumsum(dtype=np.int64)
    offset = np.r_[0,end][ptr[:-1]]
    cols = end-np.repeat(offset,lengths)-1
    need(np.all((cols>=0)&(cols<n)))
    values = np.frombuffer(buf,f"<i{w}",nz,pos+2*nz).astype(np.int64)
    need(np.all(values!=0))
    a = sparse.csr_matrix((values,cols,ptr),shape=shape)
    need(a.has_canonical_format)
    return a


def compress(buf):
    packet = zlib.compress(buf,6)
    return SIZE.pack(len(packet))+packet


def inflate(frame,shape):
    need(len(frame)>=4 and len(frame)==4+SIZE.unpack_from(frame)[0])
    m,n = shape
    need(0<m<=2056 and 0<n<=2055)
    limit = SCHEMA.size+2*m+6*m*n
    z = zlib.decompressobj()
    try:
        body = z.decompress(frame[4:],limit+1)
    except zlib.error as exc:
        raise ValueError("invalid frame") from exc
    need(len(body)<=limit and z.eof and not z.unconsumed_tail and not z.unused_data)
    return unpack(body,shape)


def frame(a):
    raw = pack(a)
    return 4+len(raw),compress(raw)


def convert(buf,shape):
    i,j,v = decode(buf,*shape)
    q = sparse.csr_matrix((v,(i,j)),shape=shape)
    need(q.nnz==len(v))
    return q


def same(q,r):
    need(q.shape==r.shape and np.array_equal(q.indptr,r.indptr) and
         np.array_equal(q.indices,r.indices) and np.array_equal(q.data,r.data))


def restore(q):
    a = q.tocoo()
    return entries(a.row,a.col,a.data)
