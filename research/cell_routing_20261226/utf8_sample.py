"""Native constrained byte sampling from the ten-cell causal router."""
import ctypes as ct
from hashlib import sha256
from pathlib import Path
from struct import pack
from time import perf_counter_ns

from massive_panel import require
from utf8_native_switch import PREFIX,header
from utf8_fused import train_words

PIN="14946192d9539d3ab83a2804780160ebd595ad7e11f4491bab6e3f65d7d20f81"
WORK=42760768
LIMIT=12288
MAX=65536



STRIDE=104
TAG=1<<52


def frame(groups,words,span,edges,table,mode=0):
    n=len(words)
    require(1<=n<=MAX and 1<=span<=1024 and n%span==0,"shape")
    return (header(n,mode,edges,table)+pack("<Q",span)+train_words(groups)
            +pack(f"<{n}Q",*words))


class Sampler:
    pin=PIN
    work=WORK

    def __init__(self,image):
        p=Path(image).resolve()
        require(sha256(p.read_bytes()).hexdigest()==self.pin,"HIA image")
        self.lib=ct.CDLL(str(p))
        self.fn=self.lib.f0
        self.fn.argtypes=[ct.c_void_p,ct.c_uint64]*3
        self.fn.restype=ct.c_uint64

    def invoke(self,data,n,short=0,work_short=0):
        require(0<=n<=MAX and short in (0,1) and work_short in (0,1)
                and len(data)<=PREFIX+88+80*LIMIT+8*MAX+1,"invocation")
        dest=n*STRIDE-short
        space=n*STRIDE+self.work-work_short
        require(dest>=0,"capacity")
        src=ct.create_string_buffer(data+b"\x5a"*16)
        out=ct.create_string_buffer(b"\x6d"*(dest+16))
        work=ct.create_string_buffer(space+16)
        ct.memset(work,0xad,space+16)
        t=perf_counter_ns()
        rc=self.fn(src,len(data),out,dest,work,space)
        elapsed=perf_counter_ns()-t
        size=dest if rc==0 else 0
        require(rc in (0,1,2,3) and src.raw==data+b"\x5a"*16+b"\x00"
                and out.raw[size:]==b"\x6d"*(dest+16-size)+b"\x00"
                and ct.string_at(ct.addressof(work)+space,16)==b"\xad"*16,"buffers")
        return rc,out.raw[:size],elapsed
