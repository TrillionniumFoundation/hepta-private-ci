"""Stable borrowed buffer ABI. Physical limits are enforced before entering the ELF."""
import ctypes as ct
from hashlib import sha256
from pathlib import Path
import struct
from .generate import generate

NAME="temporal_v2_step_be"
F=1<<37
H=1<<27
T=86400000000
U=(1<<64)-1


def need(x,m):
    if not x:
        raise ValueError(m)


def sha(b):
    return sha256(b).hexdigest()


def trunc(a,b):
    return a//b if a>=0 else -((-a)//b)


def reference(x,d,t,e):
    nxt=trunc(t*x+e*d*F,t+e)
    return nxt,trunc(nxt,F)


def pack(x,d,t,e):
    return x.to_bytes(16,"big",signed=True)+struct.pack(">qQQ",d,t,e)


def unpack(b):
    return int.from_bytes(b[:16],"big",signed=True),int.from_bytes(b[16:],"big",signed=True)


def outcome(x,d,t,e):
    new,proj=reference(x,d,t,e)
    return new.to_bytes(16,"big",signed=True)+struct.pack(">q",proj)


class Controller:
    def __init__(self,directory,max_bytes=40):
        need(type(max_bytes) is int and max_bytes in (40,41),"build profile")
        self.max_bytes=max_bytes
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        src=Path(__file__).with_name("temporal.hepta").read_bytes()
        need(generate().encode()==src,"source drift")
        dest=Path(directory)/"trace.so"
        r=build_core(assemble_program(src),dest,backend="native",kind="shared",
                     foreign_buffer_exports=((NAME,max_bytes),))
        need(r["ok"] and r["artifact_sha256"]==sha(dest.read_bytes()),"build")
        self.data={k:r[k] for k in ("profile","target","artifact_sha256","core_sha256","machine_text_bytes",
                                     "artifact_bytes","implementation_sha256")}
        self.data.update(assembly=sha(src),export=NAME,max_bytes=max_bytes)
        self.lib=ct.CDLL(str(dest.resolve()))
        self.fn=getattr(self.lib,NAME)
        self.fn.argtypes=(ct.c_void_p,ct.c_uint64)*2
        self.fn.restype=ct.c_uint64

    def bytes(self,src,n=24):
        need(type(src) is bytes and len(src)<=self.max_bytes and type(n) is int and 0<=n<=self.max_bytes,"wrapper domain")
        old=b"\x3f"+src+b"\xbc"*8
        before=b"\x81"*3+b"\xa5"*n+b"\xef"*7
        incoming=ct.create_string_buffer(old,len(old))
        out=ct.create_string_buffer(before,len(before))
        status=self.fn(ct.addressof(incoming)+1,len(src),ct.addressof(out)+3,n)
        need(incoming.raw==old and out.raw[:3]==before[:3] and out.raw[n+3:]==before[n+3:],"guard")
        need(status<=5,"wrapper failure")
        need(not status or out.raw==before,"reject wrote output")
        return status,out.raw[3:3+n]

    def checked(self,x,d,t,e):
        status,val=self.bytes(pack(x,d,t,e))
        need(status==0 and val==outcome(x,d,t,e),"incorrect full state or projection")
        return unpack(val)
