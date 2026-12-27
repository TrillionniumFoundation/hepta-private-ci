"""One bounded native merge of the 528 + 128 entries for two disjoint groups."""
import ctypes as ct
from hashlib import sha256
from pathlib import Path
from struct import Struct

PIN = "ad922ad9c00aa761946e8618ef7a81e357827b82253a219353c512a63725a78e"
D = 32
U = 256
COUNT = D*(D+1)//2+4*D
OFFSET = 1<<26
RAW = Struct("<"+str(COUNT)+"Q")


def need(test,why):
    if not test:
        raise ValueError(why)


def encode(row):
    need(len(row)==COUNT and all(type(v) is int and -OFFSET<=v<=OFFSET for v in row),"component")
    return RAW.pack(*(x+OFFSET for x in row))


def plus(a,b):
    need(len(a)==len(b)==COUNT,"sum")
    return [x+y for x,y in zip(a,b,strict=True)]


class Kernel:
    def __init__(self,folder):
        lib = Path(folder)/"collect_sum.so"
        need(lib.is_file() and not lib.is_symlink() and sha256(lib.read_bytes()).hexdigest()==PIN,
             "pinned native image")
        self.library = ct.CDLL(str(lib.resolve()))
        self.fn = self.library.f0
        self.fn.argtypes = [ct.c_void_p,ct.c_uint64]*3
        self.fn.restype = ct.c_uint64

    def raw(self,data,n):
        source = ct.create_string_buffer(data)
        target = ct.create_string_buffer(b"\x9a"*n)
        work = ct.create_string_buffer(b"\x51"*8)
        status = self.fn(source,len(data),target,n,work,8)
        need(work.raw==b"\x51"*8+b"\0" and source.raw==data+b"\0","read-only arguments")
        need(target.raw[n:]==b"\0","boundary")
        if status:
            need(target.raw[:n]==b"\x9a"*n,"reject before writing")
        return status,target.raw[:n]

    def add(self,a,b):
        raw = encode(a)+encode(b)
        status,values = self.raw(raw,RAW.size)
        need(not status,"HIA return")
        return [x-2*OFFSET for x in RAW.unpack(values)]


def controls(engine):
    v = list(range(-COUNT//2,COUNT//2))
    t = [OFFSET,-OFFSET]*(COUNT//2)
    check = 0
    for x in (v,t,[-OFFSET]*COUNT,[OFFSET]*COUNT):
        for y in (v,t,[-OFFSET]*COUNT,[OFFSET]*COUNT):
            need(engine.add(x,y)==plus(x,y),"extremes")
            check += 1
    raw = encode(v)+encode(t)
    for bad in (raw[:-1],raw+b"\0",b""):
        need(engine.raw(bad,RAW.size)[0]==1,"shape")
    for size in (0,1,RAW.size-1):
        need(engine.raw(raw,size)[0]==4,"output size")
    for j in (0,COUNT-1,COUNT,2*COUNT-1):
        item = bytearray(raw)
        item[8*j:8*j+8] = (2*OFFSET+1).to_bytes(8,"little")
        need(engine.raw(bytes(item),RAW.size)[0]==2,"component range")
    status,values = engine.raw(raw,RAW.size+7)
    need(not status and values[RAW.size:]==b"\x9a"*7,"slack")
    return [check,10,1]
