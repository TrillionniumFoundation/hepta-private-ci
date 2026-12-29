"""Checked Q48 edits and a Q61 mixed-sign readout with a private destination."""
from pathlib import Path
from fractions import Fraction
import struct
import ctypes as C
from .plan import Q,BIAS,N,OP,MIX,D,need,sha,PUBLIC,read,identity
from ..analytic_q42_20261229.evaluate import build

B=1<<24
PREFIX="523e8b11f2d0524b7561ecad1cb232fe96ceafd98e04e8719183357a8cad74b5"


def load():
    p=PUBLIC/"LOCK.json"
    need(identity(p)==PREFIX,"lock")
    v=read(p)
    need(identity(MIX)==v["reader"] and identity(OP)==v["writer"],"source")
    return v


def simplex(w):
    need(len(w)==N and all(type(x) is int and x>0 for x in w) and sum(w)==Q,"simplex")


def weights(w):
    return struct.pack("<"+"Q"*len(w),*w)


def states(h):
    need(len(h)==N and all(type(x) is int and -D<=x<=D for x in h),"signed row")
    return b"".join((x+D).to_bytes(16,"little") for x in h)


def decode(b):
    r0,r1,r2,r3,u,v=struct.unpack("<6Q",b)
    need(max(r0,r1,r2,u)<B,"canonical limbs")
    raw=r0+B*(r1+B*(r2+B*r3))-D*Q
    obs=u+B*v-D
    need(abs(raw)<=D*Q and abs(obs)<=D,"result range")
    return raw,obs


class Signed:
    def __init__(self,d):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        self.lock=load()
        self.wlib,self.write_info=build(OP,Path(d)/"write.so")
        dest=Path(d)/"read.so"
        r=build_core(assemble_program(MIX.read_bytes()),dest,kind="shared",backend="native",
                     foreign_buffer_exports=(("signed_mix",2416),))
        need(r["ok"] and identity(dest)==r["artifact_sha256"],"compile")
        self.read_info={k:r[k] for k in ("artifact_sha256","core_sha256","artifact_bytes","machine_text_bytes",
                                          "implementation_sha256","target","profile")}
        self.rlib=C.CDLL(str(dest.resolve()))
        self.f=self.rlib.signed_mix
        self.f.argtypes=(C.c_void_p,C.c_uint64)*3
        self.f.restype=C.c_uint64
        self.write=self.wlib.edit_mass
        self.write.argtypes=C.c_uint64,C.c_uint64
        self.write.restype=C.c_uint64

    def transition(self,w,new):
        simplex(w)
        simplex(new)
        moves=[y-x for x,y in zip(w,new)]
        need(max(map(abs,moves))<=BIAS,"edit range")
        candidate=[self.write(x,BIAS+d) for x,d in zip(w,moves)]
        simplex(candidate)
        need(candidate==list(new),"readback")
        return tuple(candidate)

    def raw(self,w,h,n=48):
        need(type(w) is bytes and type(h) is bytes and 0<=n<=56 and max(len(w),len(h))<=2416,"ABI")
        guard=b"\xac"*8
        stage=bytearray(guard+b"\x86"*56+guard)
        snapshot=bytes(stage)
        a=C.create_string_buffer(w)
        b=C.create_string_buffer(h)
        rc=self.f(a,len(w),b,len(h),C.addressof(C.c_uint8.from_buffer(stage,8)),n)
        need(stage[:8]==guard and stage[56:]==snapshot[56:] and
             a.raw==w+b"\x00" and b.raw==h+b"\x00","write isolation")
        need(rc==0 or stage==snapshot,"no stores on invalid input")
        return rc,bytes(stage[8:56]) if rc==0 else None

    def read(self,w,h):
        simplex(w)
        rc,b=self.raw(weights(w),states(h))
        need(rc==0,"execution")
        a,r=decode(b)
        z=sum(x*y for x,y in zip(w,h,strict=True))
        need(a==z and round(Fraction(z,Q))==r,"signed arithmetic")
        return a,r
