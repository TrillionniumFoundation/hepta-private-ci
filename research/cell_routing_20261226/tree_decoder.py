"""HGN1: HIA generation using three supervised tree fits. Prefixes only."""
import ctypes as ct
from hashlib import sha256
from pathlib import Path
import struct
import numpy as np

from tree_native import EDGE,MAX_N,fence,require


MAGIC = int.from_bytes(b"HGN1","little")
LIMIT = 16384
IMAGE = "bc6125c63b292bdf9b991306372c6d14d840f9415a57f1d79c3396f8e6536626"
FLOOR = 2.**-60


def message(models,prefixes):
    require(len(models)==3 and 0<len(prefixes)<=LIMIT,"batch")
    require(all(type(x) is bytes and len(x)==8 and max(x)<29 for x in prefixes),"prefix")
    n = [t.size for t,w in models]
    require(min(n)>0 and max(n)<=MAX_N,"rows")
    chunks = [struct.pack("<5Q",MAGIC,*n,len(prefixes))]
    for t,w in models:
        require(w.shape==(t.size,30) and w.dtype==np.float64,"fit")
        row = np.empty((t.size,32),dtype="<u8")
        row[:,0],row[:,1] = t.keys,t.parent
        row[:,2:].view("<f8")[:] = w
        chunks.append(row.tobytes())
    chunks.append(b"".join(prefixes))
    return b"".join(chunks)


def unpack(paths):
    result = []
    for p in paths:
        p = int(p)
        seq = []
        while p:
            digit = p&3
            require(digit>0,"unknown leader")
            seq.append(digit-1)
            p >>= 2
        require(9<=len(seq)<=16,"leader length")
        result.append(bytes(reversed(seq)))
    return result


class Decoder:
    def __init__(self,image):
        path = Path(image).resolve(strict=True)
        require(sha256(path.read_bytes()).hexdigest()==IMAGE,"generator image")
        self.so = ct.CDLL(str(path))
        self.fn = self.so.f0
        self.fn.argtypes = [ct.c_void_p,ct.c_uint64]*3
        self.fn.restype = ct.c_uint32

    def invoke(self,data,dl,rl):
        require(0<=dl<=LIMIT*8+1 and 0<=rl<=LIMIT*8+1 and
                len(data)<=3*MAX_N*256+41+8*LIMIT,"size")
        sizes = (len(data),dl,rl)
        marks = (91,167,201)
        arrays = [np.full(n+2*EDGE,m,dtype=np.uint8) for n,m in zip(sizes,marks)]
        src,dst,path = arrays
        src[EDGE:-EDGE] = np.frombuffer(data,dtype=np.uint8)
        rc = self.fn(*(v for arr,n in zip(arrays,sizes) for v in (arr.ctypes.data+EDGE,n)))
        for arr,mark in zip(arrays,marks):
            fence(arr,mark)
        require(rc in (0,1,2) and src[EDGE:-EDGE].tobytes()==data,"input mutation or status")
        if rc:
            require(np.all(dst==167) and np.all(path==201),"failure published output")
            return rc,None,None
        return rc,dst[EDGE:-EDGE].tobytes(),path[EDGE:-EDGE].tobytes()

    def generate(self,data):
        require(len(data)>=40,"header")
        size = 8*struct.unpack_from("<5Q",data)[-1]
        rc,raw,track = self.invoke(data,size,size)
        require(rc==0,"HGN1 rejected "+str(rc))
        out = np.frombuffer(raw,dtype=np.uint8).reshape(-1,8)
        paths = np.frombuffer(track,dtype="<u8")
        require(out.max()<=29,"symbol")
        for y,leaders in zip(out.tolist(),unpack(paths),strict=True):
            stop = y.index(29)+1 if 29 in y else 8
            require(all(v==29 for v in y[stop:]) and len(leaders)==8+stop,"padding")
        return out,paths
