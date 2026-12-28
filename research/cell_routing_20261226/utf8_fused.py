"""Ten trainable suffix heads, local adaptation and causal graph routing in one HIA invocation."""
import ctypes as ct
from hashlib import sha256
from pathlib import Path
from struct import pack
from time import perf_counter_ns

from massive_panel import require
from utf8_native_switch import PREFIX,STRIDE,header
from utf8_content import encode

PIN="5c3018aed7d11f5535e77b6ea6bba278dac91810fa5b6a37eb611c764d1fc5a9"
WORK=42759232
LIMIT=12288
MAX=65536


def train_words(groups):
    require(len(groups)==10,"ten cells")
    data=bytearray()
    for group in groups:
        rows=encode(group)
        require(0<len(rows)<=LIMIT,"training bound")
        data.extend(pack("<"+str(len(rows)+1)+"Q",len(rows),*rows))
    return bytes(data)


def stream(words):
    values=[]
    for s in words:
        b=s.encode()
        require(1<=len(b)<=1024,"request bytes")
        values.extend([256+b[0],*b[1:]])
    require(1<=len(values)<=MAX,"event count")
    return pack("<"+str(len(values))+"Q",*values)


def frame(groups,words,edges,table,mode=0):
    data=stream(words)
    return header(len(data)//8,mode,edges,table)+train_words(groups)+data


class Fused:
    def __init__(self,image):
        p=Path(image).resolve()
        require(sha256(p.read_bytes()).hexdigest()==PIN,"HIA image")
        self.lib=ct.CDLL(str(p))
        self.fn=self.lib.f0
        self.fn.argtypes=[ct.c_void_p,ct.c_uint64]*3
        self.fn.restype=ct.c_uint64

    def invoke(self,data,n,short=0,work_short=0):
        require(0<=n<=MAX and short in (0,1) and work_short in (0,1)
                and len(data)<=PREFIX+80+80*LIMIT+8*MAX+1,"invocation")
        dest=n*STRIDE-short
        space=n*STRIDE+WORK-work_short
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
