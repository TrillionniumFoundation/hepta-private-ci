"""AVC1 report checks, optimized C and pinned native HIA on identical frames."""
import ctypes
from hashlib import sha256
from pathlib import Path
import os
import struct
import subprocess
from time import perf_counter_ns as now
import numpy as np
from .archive import need

HERE = Path(__file__).resolve().parent
HEADER = struct.Struct("<4s4I")
PAIR = struct.Struct("<QQ")
MAX_ROWS = 262144
MAX_POS = 1000000
B = MAX_POS+1


def encode(counts,tally):
    need(len(counts)==3 and all(isinstance(v,int) and 0<=v<2**32 for v in counts),"counts")
    need(tally.ndim==2 and tally.shape[1]==4 and tally.dtype.kind in "iu"
         and tally.min()>=0 and tally.max()<2**32,"rows")
    return HEADER.pack(b"AVC1",len(tally),*counts)+tally.astype("<u4",copy=False).tobytes()


def numpy_select(frame,room=16):
    if len(frame)<20 or room<16:
        return 102,None
    magic,n,e,pos,neg = HEADER.unpack_from(frame)
    t = pos+neg
    if magic!=b"AVC1" or not 1<=n<=MAX_ROWS or not 1<=e<=t<=MAX_POS:
        return 100,None
    if len(frame)!=20+16*n:
        return 102,None
    a,h,f,y = np.frombuffer(frame,"<u4",offset=20).reshape(-1,4).T.astype(np.int64)
    if np.any((a>e)|(h>pos)|(f>neg)|(y!=h+neg-f)|(a>y)|(e-a>t-y)|((a==e)&(y!=t))):
        return 101,None
    score = ((a*B+h)*B+neg-f)+1
    score[10*f>neg] = 0
    i = int(score.argmax())
    return (0,(i,int(score[i]))) if score[i] else (103,None)


def build(dest):
    import hia_residual_probe as compiler
    tick = now()
    _,binary,pin = compiler.pinned_source(*(Path(os.environ[k]).resolve()
                                           for k in ("CHAIN","TOOL","CCHIA")))
    raw = (HERE/"price.hepta").read_bytes()
    hia,meta = compiler.build_kernel(raw,binary,dest)
    th = now()-tick
    tick = now()
    src = HERE/"price.c"
    cc = dest/"price.so"
    opts = ["-std=c11","-O3","-Wall","-Wextra","-Werror","-fPIC","-shared","-Wl,--build-id=none"]
    subprocess.run(["gcc",*opts,str(src),"-o",str(cc)],check=True,timeout=30)
    tc = now()-tick
    provenance = dict(binding=pin,driver=sha256(Path(compiler.__file__).read_bytes()).hexdigest(),
                      source=sha256(raw).hexdigest(),hia=meta,c=sha256(cc.read_bytes()).hexdigest(),
                      c_source=sha256(src.read_bytes()).hexdigest(),flags=opts,numpy=np.__version__,
                      gcc=subprocess.check_output(["gcc","--version"]).decode().splitlines()[0])
    functions = {}
    tick = now()
    for name,p in (("hia",hia),("c",cc)):
        fn = ctypes.CDLL(str(p)).f0
        fn.argtypes = [ctypes.c_void_p,ctypes.c_uint64]*3
        fn.restype = ctypes.c_uint64
        functions[name] = fn
    return functions,provenance,dict(hia_build=th,c_build=tc,load=now()-tick)


class Panel:
    def __init__(self,frame,room=16):
        self.frame = frame
        self.room = room
        self.guard = b"AVC1_boundary"
        self.initial = (frame,b"\xa5"*room,b"\x5a"*13)
        self.buf = [ctypes.create_string_buffer(self.guard+v+self.guard) for v in self.initial]
        self.args = []
        for b,v in zip(self.buf,self.initial,strict=True):
            self.args.extend((ctypes.addressof(b)+len(self.guard),len(v)))

    def check(self,expected):
        status,selection = expected
        before,output,scratch = self.initial
        result = output if status else PAIR.pack(*selection)+output[16:]
        for b,v in zip(self.buf,(before,result,scratch),strict=True):
            need(b.raw==self.guard+v+self.guard+b"\0","guard, result or auxiliary buffer")

    def timed(self,fn,expected):
        if fn is None:
            tick = now()
            answer = numpy_select(self.frame,self.room)
            elapsed = now()-tick
            need(answer==expected,"numpy")
            return elapsed
        ctypes.memset(self.args[2],0xa5,self.room)
        tick = now()
        status = fn(*self.args)
        elapsed = now()-tick
        need(status==expected[0],"ABI or status")
        self.check(expected)
        return elapsed
