"""Native room9 CPU interface. Pointer ranges are private, disjoint ctypes arrays."""
from pathlib import Path
import ctypes as C
import hashlib
import sys
N=1995394186
M=247333536
PINS='4931a4542c708f62641d772bc86c84832d6d6cf2d66706b8244c4edb2e67cdd5'
WIDTHS=dict(room31=31,room32=32,fast31=31,fast32=32,plain40=40,plain41=41,radix32=32,roomfreeze=28,roomread=28)
MASK=(1<<48)-1
class Kernel:
    def __init__(self,path):
        if sys.byteorder!='little':raise ValueError('little endian CPU required')
        path=Path(path).resolve()
        if hashlib.sha256(path.read_bytes()).hexdigest()!=PINS:raise ValueError('binary fingerprint')
        self.lib=C.CDLL(str(path))
        self.fn={}
        for name in WIDTHS:
            f=getattr(self.lib,name)
            f.argtypes=[C.c_void_p,C.c_size_t,C.c_void_p,C.c_size_t]
            f.restype=C.c_uint64
            self.fn[name]=f
    def run(self,mode,seed,commands):
        """commands = [(event, question)] with 0 unknown, 1..9 move, 10 read-only.
        Question 0 asks current in flagged modes and last known in unflagged modes.
        roomfreeze: online 31-bit seed -> 28-bit archival answer table.
        roomread: 28-bit archival seed. Both require (10,1..9).
        """
        if type(seed)!=int or not 0<=seed<1<<64:raise ValueError('seed')
        vec=[seed]
        for y,q in commands:
            if type(y)!=int or type(q)!=int or not(0<=y<=10 and 0<=q<=9):raise ValueError('command')
            vec.append(16*q+y)
        n=len(vec)-1
        if n<1 or n>131071:raise ValueError('length')
        x=(C.c_uint64*(n+1))(*vec)
        dest=(C.c_uint64*n)()
        status=self.fn[mode](x,C.sizeof(x),dest,C.sizeof(dest))
        if status:raise ValueError('native request rejected; discard complete output')
        return [(v&MASK,v>>48) for v in dest]
    def step(self,mode,seed,event=10,target=0):
        return self.run(mode,seed,[(event,target)])[0]
def pack_array(codes,width):
    """Compact persistence; no ABI padding between consecutive records."""
    if not 1<=width<=41:raise ValueError('width')
    b=bytearray((width*len(codes)+7)//8)
    for i,x in enumerate(codes):
        if type(x)!=int or not 0<=x<(1<<width):raise ValueError('value')
        j,k=divmod(width*i,8)
        value=x<<k
        for t in range((width+k+7)//8):b[j+t]|=(value>>(8*t))&255
    return bytes(b)
def load_at(data,width,i):
    if not 1<=width<=41 or not 0<=i or (i+1)*width>8*len(data):raise ValueError('offset')
    j,k=divmod(width*i,8)
    return (int.from_bytes(data[j:j+(width+k+7)//8],'little')>>k)&((1<<width)-1)
