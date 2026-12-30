"""Sealed CPU event field. No cross-story state."""
from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory
import ctypes as C,struct,base64,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from eventfield_build import ELF
def require(c):
    if not c:raise ValueError('event field')
def digest(b):return sha256(b).hexdigest()
def bank(values):
    require(len(values)==32 and all(len(row)==2 and all(type(t)is int and t in (0,1)for t in row)for row in values))
    return (C.c_uint64*64)(*(x for row in values for x in row))
def direct(stream,weights):
    state=[[0,0,0]for _ in range(512)]
    for op,d,src,g,v,t in stream:
        require(0<=op<32 and 0<d<512 and max(src,g,v)<512 and min(src,g,v)>=0)
        if weights[2*op] and state[g][0]==v:
            x=state[src][0] if weights[2*op+1]else src
            if state[d][0]!=x:
                state[d]=[x,state[d][0],t]
    return [x for row in state for x in row]
class Engine:
    def __init__(self,path):
        b=path.read_bytes()
        if path.suffix=='.b64':b=base64.b64decode(b,validate=True)
        require(digest(b)==ELF)
        with TemporaryDirectory()as td:
            f=Path(td)/'eventfield.so'
            f.write_bytes(b)
            self.lib=C.CDLL(str(f))
        self.fn=self.lib.eventfield
        self.fn.argtypes=[C.c_void_p,C.c_size_t]*3
        self.fn.restype=C.c_uint64
        self.calls=self.rows=0
    def step(self,stream,w,cross=False):
        require(0<len(stream)<=4096 and len(w)==64)
        data=b''.join(struct.pack('<6Q',*x)for x in stream)
        y=(C.c_uint64*1536)()
        self.calls+=1
        self.rows+=len(stream)
        code=self.fn(data,len(data),w,512,y,12288)
        require(code==0)
        if cross:require(list(y)==direct(stream,w))
        return y
