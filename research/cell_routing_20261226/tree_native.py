"""Bind the HTR1 message to the double-built native tree solver."""
import ctypes as ct
from hashlib import sha256
from pathlib import Path
import struct
import numpy as np

IMAGE = "68a1bf38f645d15384cb5f48055969414e692e2d7aa98a661d3cc410c613f80e"
MAGIC = int.from_bytes(b"HTR1","little")
MAX_N = 262144
MAX_E = 1048576
EDGE = 32


def require(ok,label):
    if not ok:
        raise ValueError(label)


def encode(t,k):
    require(type(k) is int and k in (1,8,64),"lambda")
    require(0<t.size<=MAX_N and t.count.shape==(t.size,30) and
            0<int(t.n.sum())<=MAX_E,"capacity")
    rows = np.empty((t.size,32),dtype="<u8")
    rows[:,0],rows[:,1],rows[:,2:] = t.keys,t.parent,t.count
    return struct.pack("<4Q",MAGIC,t.size,k,int(t.n.sum()))+rows.tobytes()


def buffer(n,fill):
    require(0<=n<=MAX_N*256+64,"bound")
    return np.full(n+2*EDGE,fill,dtype=np.uint8)


def fence(a,fill):
    require(np.all(a[:EDGE]==fill) and np.all(a[-EDGE:]==fill),"buffer boundary")


class Native:
    def __init__(self,image):
        p = Path(image).resolve(strict=True)
        require(sha256(p.read_bytes()).hexdigest()==IMAGE,"image")
        self.so = ct.CDLL(str(p))
        self.fn = self.so.f0
        self.fn.argtypes = [ct.c_void_p,ct.c_uint64]*3
        self.fn.restype = ct.c_uint64

    def invoke(self,payload,out_len,work_len):
        src,dst,temp = (buffer(len(payload),77),buffer(out_len,118),buffer(work_len,193))
        src[EDGE:-EDGE] = np.frombuffer(payload,dtype=np.uint8)
        rc = int(self.fn(src.ctypes.data+EDGE,len(payload),
                         dst.ctypes.data+EDGE,out_len,temp.ctypes.data+EDGE,work_len))
        fence(src,77)
        fence(dst,118)
        fence(temp,193)
        require(rc in (0,1,2) and src[EDGE:-EDGE].tobytes()==payload,"status and input")
        if rc:
            require(np.all(dst==118),"partial publication")
            return rc,None
        return rc,dst[EDGE:-EDGE].tobytes()

    def solve(self,payload):
        require(len(payload)>=32,"header")
        _,n,_,_ = struct.unpack_from("<4Q",payload)
        require(0<n<=MAX_N,"input count")
        rc,data = self.invoke(payload,n*240,n*248)
        require(rc==0,"native refusal "+str(rc))
        return np.frombuffer(data,dtype="<f8").reshape(n,30)


def descending(t,k):
    # Scalar binary64 in the exact order of the portable kernel. No BLAS.
    h = t.n.astype(float).tolist()
    v = t.count.astype(float).tolist()
    parent = t.parent.tolist()
    lam = float(k)
    for i in range(t.size-1,0,-1):
        p = parent[i]
        scale = lam/(lam+h[i])
        h[p] = h[p]+scale*h[i]
        for j in range(30):
            v[p][j] = v[p][j]+scale*v[i][j]
    for i,p in enumerate(parent):
        den = h[i]+lam
        for j in range(30):
            up = v[p][j] if i else 1./30
            v[i][j] = (v[i][j]+lam*up)/den
    return np.asarray(v,dtype="<f8")
