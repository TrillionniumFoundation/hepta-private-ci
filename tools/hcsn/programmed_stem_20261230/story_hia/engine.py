"""Checked v9 assembly and native single-frame execution."""
from pathlib import Path
import ctypes as C
import sys
import numpy as np
from compose import ROOT, HEADER, DEN, FRAME, WIDTH, SHAPE, NBYTES, compose
sys.path.insert(0,str(ROOT.parent/'action_native'))
from probe import prepare,sha

KINDS=('stop','add','diff','mul','div')
DIGITS="0123456789"


def wire(row,col,x,y):
    if type(row) is not int or type(col) is not int or not 0<=row<11 or not 0<=col<128:
        raise ValueError("program address")
    if any(type(s) is not str or not 1<=len(s)<=31 or not s.isascii() or not s.isdigit()
           or (len(s)>1 and s[0]=="0") for s in (x,y)):
        raise ValueError("decimal range")
    return (HEADER+bytes((row,len(x),len(y),col))+
        b''.join(bytes(DIGITS.index(c) for c in reversed(s)).ljust(32,b'\0') for s in (x,y)))


class Machine:
    def __init__(self,deps,out,params):
        _,native=prepare(deps)
        from hepta import hia_agent_assembly
        asm,self.center=compose(*params)
        core=hia_agent_assembly.assemble_program(asm)
        obj=native.emit_program_machine(core,foreign_buffer_exports=tuple(
            (name,1<<20) for name in ('story','projection','quantize')))
        files=(out/'one.so',out/'two.so')
        for f in files:
            native.compile_program_machine(obj,program=core,output=f,linker='ld')
        assert files[0].read_bytes()==files[1].read_bytes()
        self.meta=dict(asm=sha(asm.encode()),core=core.sha256,object=sha(obj.object_bytes),
                       elf=sha(files[0].read_bytes()),elf_bytes=files[0].stat().st_size)
        self.lib=C.CDLL(str(files[0]))
        for fn in self.lib.quantize,self.lib.projection,self.lib.story:
            fn.argtypes=[C.c_void_p,C.c_size_t,C.c_void_p,C.c_size_t]
            fn.restype=C.c_uint32
        self.clock=self.lib.clockstep
        self.clock.argtypes=[C.c_uint64]*3
        self.clock.restype=C.c_uint64

    def build(self,array):
        assert array.shape==SHAPE and array.dtype==np.dtype('<f4')
        dst=C.create_string_buffer(NBYTES)
        assert self.lib.quantize(array.tobytes(),NBYTES,dst,NBYTES)==0
        payload=dst.raw
        # Compare independent conversion. Only the native output is bound to the reader.
        assert payload==(np.rint(array.astype(float)*2**32)+2**31).astype('<u4').tobytes()
        return Reader(self,payload)


class Reader:
    def __init__(self,machine,payload):
        self.machine=machine
        self.payload=payload
        self.src=C.create_string_buffer(bytes(76)+payload+bytes(4),FRAME)
        self.dst=(C.c_ubyte*WIDTH)()

    def forward(self,row,col,x,y):
        message=wire(row,col,x,y)
        C.memmove(self.src,message,76)
        code=self.machine.lib.story(self.src,FRAME,self.dst,WIDTH)
        if code:
            raise ValueError("native refusal "+str(code))
        count,op,reason=self.dst[65:68]
        assert op<5 and reason in (0,1,2)
        if not op:
            assert not count and not reason
            return [],None,0
        command=[KINDS[op],x,y]
        if reason:
            assert op==4 and count==0
            return command,None,reason
        assert self.dst[64]==0 and 1<=count<=62
        answer=''.join(DIGITS[n] for n in reversed(self.dst[:count]))
        return command,answer,0

    def project(self):
        z=np.empty(SHAPE,dtype=np.int64)
        out=(C.c_uint64*1)()
        for plane in range(23):
            for row in range(11):
                C.memmove(self.src,HEADER+bytes((plane,row,0,0)),12)
                for slot in range(128):
                    self.src[10]=bytes([slot])
                    assert self.machine.lib.projection(self.src,FRAME,out,8)==0
                    z[plane,row,slot]=out[0]-self.machine.center
        return z
