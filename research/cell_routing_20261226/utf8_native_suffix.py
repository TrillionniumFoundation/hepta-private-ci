"""Strict harness for the larger native suffix workspace and independent count image."""
from hashlib import sha256
from math import fsum
from struct import pack,unpack_from,iter_unpack
import ctypes as ct
from pathlib import Path
from time import perf_counter_ns

from massive_panel import require
from utf8_content import SIZE,SETS,STOP,Prefix,LETTERS,UNIT,train,encode,frame
from utf8_guard import Head
from utf8_suffix import table,context,discount

PIN="c192f0712254718d14db7265e7457bf55993f92237d6a1a5ef8b99130ddb6fba"
BINS=1<<18
COVER=SIZE+BINS*16
SALT=11400714819323198485
MASK=(1<<64)-1
LIMIT=12288
MAX=65536


class Native:
    pin=PIN
    stride=32
    workspace=COVER

    def __init__(self,path):
        x=Path(path).resolve()
        require(sha256(x.read_bytes()).hexdigest()==self.pin,"image")
        self.lib=ct.CDLL(str(x))
        self.fn=self.lib.f0
        self.fn.argtypes=[ct.c_void_p,ct.c_uint64]*3
        self.fn.restype=ct.c_uint64

    def invoke(self,data,n,short=0,wshort=0,inspect=False):
        require(0<=n<=MAX and short in (0,1) and wshort in (0,1) and len(data)<=1024*1024,"size")
        exposed=self.stride*n-short
        capacity=self.workspace+self.stride*n-wshort
        require(exposed>=0,"capacity")
        a=ct.create_string_buffer(data+b"\x87"*16)
        b=ct.create_string_buffer(b"\x94"*(exposed+16))
        c=ct.create_string_buffer(capacity+16)
        ct.memset(c,0xda,capacity+16)
        start=perf_counter_ns()
        rc=self.fn(a,len(data),b,exposed,c,capacity)
        elapsed=perf_counter_ns()-start
        sz=0 if rc else exposed
        require(rc in (0,1,2) and a.raw==data+b"\x87"*16+b"\x00" and
                b.raw[sz:]==b"\x94"*(exposed+16-sz)+b"\x00" and
                ct.string_at(ct.addressof(c)+capacity,16)==b"\xda"*16,"return buffers")
        return rc,b.raw[:sz],ct.string_at(c,COVER) if inspect and not rc else None,elapsed


def base_key(key):
    state,*symbols=key
    require(0<=state<8 and 1<=len(symbols)<=5 and all(0<=x<=256 for x in symbols),"key")
    tail=0
    for y in symbols:
        tail=tail*512+y
    return (((state*8+len(symbols))<<45)+tail)*512


def expand(stats):
    expected={}
    for key,(n,d,row) in stats.items():
        root=base_key(key)
        require(root+257 not in expected,"alias")
        expected[root+257]=n+65536*d
        expected.update({root+y:v for y,v in row.items()})
    return expected


def verify_image(image,native,params):
    require(len(image)==COVER and image[:SIZE]==native.raw(),"base table")
    expected=expand(params)
    depth=0
    for j,(key,v) in enumerate(iter_unpack("<QQ",image[SIZE:])):
        if key==0:
            require(v==0,"empty")
            continue
        require(expected.pop(key,None)==v,"sparse count")
        first=((key*SALT)&MASK)>>46
        chain=(j-first)%BINS
        require(chain<128,"bounded linear probe")
        require(all(unpack_from("<Q",image,SIZE+16*((first+i)%BINS))[0] for i in range(chain)),
                "no gap")
        depth=max(depth,chain+1)
    require(not expected,"missing entries")
    return depth


class Reference:
    def __init__(self,words):
        self.training=encode(words)
        self.native=train(self.training)
        self.head=Head(self.native)
        self.params=table(words)

    def ref(self,items,sampling=False):
        prev=Prefix()
        history=[STOP]
        out=bytearray()
        for x in items:
            slot=prev.slot()
            state=slot[0]
            keys=context(state,history)
            sn,sd=self.native.factors(slot,STOP) if not state else (0,1)
            def calc(y):
                p=self.head.trained(slot,y)[0]
                return p,discount(self.params,keys,y,p)
            if sampling:
                require(0<=x<UNIT**2,"ticket")
                u,v=divmod(x,UNIT)
                if u*sd<sn*UNIT:
                    y=STOP
                else:
                    cdf=0.
                    for y in LETTERS[state]:
                        require(y!=STOP,"cdf")
                        _,q=calc(y)
                        cdf+=q
                        if v/UNIT<cdf:
                            break
            else:
                y=x
                require(y in SETS[state],"input")
            a,b=(0.,0.) if y==STOP else calc(y)
            out.extend(pack("<Qddd",y,a,b,sn/sd))
            prev.append(y)
            history=[STOP] if y==STOP else [*history[-4:],y]
        require(sampling or history==[STOP],"terminal")
        return bytes(out)

    def run(self,lib,seq,gen=False,table_check=True):
        rc,actual,image,duration=lib.invoke(frame(self.training,seq,int(gen)),len(seq),inspect=table_check)
        require(rc==0,"kernel rc "+str(rc))
        depth=verify_image(image,self.native,self.params) if table_check else None
        expected=self.ref(seq,gen)
        if expected!=actual:
            i=next(j for j,(a,b) in enumerate(zip(expected,actual,strict=True)) if a!=b)//32
            raise ValueError(("record",i,unpack_from("<Qddd",expected,i*32),unpack_from("<Qddd",actual,i*32)))
        return actual,duration,depth
