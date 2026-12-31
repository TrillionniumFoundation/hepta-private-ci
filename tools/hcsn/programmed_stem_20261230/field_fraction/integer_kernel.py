"""Native unsigned integer arithmetic and signed subtraction. No Python integer fallback."""
from collections import Counter
import ctypes as C
from hashlib import sha256
import importlib.util
from pathlib import Path
import sys
import tempfile

ROOT=Path(__file__).resolve().parent
PRIOR=ROOT.parent/"field_decimal"
PINS={
    "decimal_cell.py":"a3292cf90ece57b3bf8da64fafcc33026ffb020b0517eba4fb9df217c14a7b8b",
    "field_program.py":"d27f27b477db8245438d6b168997df2014cbfea193260d6570d80de61746903a",
    "dispatch.hepta":"77a2979ee186cbe5412c21e499ed37a9601da1a5b34c7ab809bade608de70bdc",
}
for name,pin in PINS.items():
    if sha256((PRIOR/name).read_bytes()).hexdigest()!=pin:
        raise ValueError("changed finite-decimal dependency")
sys.path.insert(0,str(PRIOR))
from decimal_cell import digest,DIGITS,_load,_BUILD_LOCK,split_decimal,position
from field_program import compose,HEADER,FRAME,OUT,LIMBS
for k in ("decimal_cell","field_program"):
    if Path(sys.modules[k].__file__).resolve().parent!=PRIOR:
        raise ValueError("unexpected arithmetic module")


def source(physical):
    asm=compose(physical)
    old="""  exact:bool = compare.eq(widthr,empty)
  nonintegral:u8 = const 1
  branch exact final(pd,empty) decline(pd,nonintegral)"""
    new="""  index:usize = const 194
  remaining:u8 = int.cast(widthr) {"mode":"checked"}
  _ = buffer.store(pd,index,remaining)
  jump final(pd,empty)"""
    old_sign="  absflag:usize = const 0\n  done:u32 = call finish(dest,absflag)"
    if asm.count(old)!=1 or asm.count(old_sign)!=1:
        raise ValueError("unexpected division kernel")
    return asm.replace(old,new).replace(old_sign,"  done:u32 = call finish(dest,minus)").replace(
        "hepta_decimal_field","hepta_rational_field")


def load(deps,physical,tmp):
    spec=importlib.util.spec_from_file_location("_fraction_probe",ROOT.parent/"action_native"/"probe.py")
    p=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(p)
    paths=sys.path[:]
    try:
        _,native=p.prepare(deps)
        from hepta import hia_agent_assembly
        text=source(physical)
        core=hia_agent_assembly.assemble_program(text)
        obj=native.emit_program_machine(core,foreign_buffer_exports=(('fieldcalc',1<<20),('quantize',1<<20)))
        first,second=tmp/"one.so",tmp/"two.so"
        for f in first,second:
            native.compile_program_machine(obj,program=core,output=f,linker="ld")
        if first.read_bytes()!=second.read_bytes():raise ValueError("native emitter mismatch")
        lib=C.CDLL(str(first))
        for fn in lib.quantize,lib.fieldcalc:
            fn.restype=C.c_uint32
            fn.argtypes=[C.c_void_p,C.c_size_t,C.c_void_p,C.c_size_t]
        return lib,dict(asm=digest(text.encode('ascii')),core=core.sha256,
                        object=digest(obj.object_bytes),elf=digest(first.read_bytes()))
    finally:
        sys.path[:]=paths


class Refuse(Exception):
    pass


class IntegerMachine:
    def __init__(self,deps,checkpoint,base):
        if sys.byteorder!="little":raise RuntimeError("little endian required")
        path=Path(deps).resolve()
        with _BUILD_LOCK,tempfile.TemporaryDirectory() as td:
            tmp=Path(td)
            packet,info=_load(path,checkpoint,base,tmp)
            self.lib,program=load(path,checkpoint is not None,tmp)
            raw=C.create_string_buffer(92160)
            if self.lib.quantize(packet,len(packet),raw,len(raw)):
                raise ValueError("Q conversion")
            self.identity={**info,**program,"source":digest(packet),"model":digest(raw.raw)}
            self.src=C.create_string_buffer(bytes(12+2*LIMBS)+raw.raw+bytes(4),FRAME)
            self.dst=(C.c_ubyte*OUT)()
        self.counts=Counter()

    def call(self,op,x,y):
        if not (1<=len(x)<=190 and 1<=len(y)<=190):
            raise Refuse("capacity")
        if op=="mul" and max(len(x),len(y))>64:raise Refuse("capacity")
        kind=("add","sub","mul","div").index(op)
        packet=HEADER+bytes((kind,len(x),len(y),0))+b"".join(
            bytes(DIGITS.index(c) for c in reversed(t)).ljust(LIMBS,b'\0') for t in (x,y))
        C.memmove(self.src,packet,len(packet))
        self.counts[op]+=1
        if self.lib.fieldcalc(self.src,FRAME,self.dst,OUT):raise Refuse("native")
        out=self.dst
        for i,k in enumerate(("digit_add","digit_sub","digit_mul")):
            self.counts[k]+=int.from_bytes(bytes(out[388+i*8:396+i*8]),"little")
        if out[195]:raise Refuse("zero" if out[195]==2 else "native")
        n,m=out[193],out[194]
        if not (1<=n<=LIMBS and m<=LIMBS and out[192]<=1):raise Refuse("native")
        def read(start,count):
            buf=out[start:start+count]
            if any(v>9 for v in buf):raise Refuse("native")
            return "".join(DIGITS[v] for v in reversed(buf)) or "0"
        return read(0,n),bool(out[192]),read(196,m)

    def mul(self,x,y):
        return self.call("mul",x,y)[0]

    def add(self,x,y):
        return self.call("add",x,y)[0]

    def sub(self,x,y):
        return self.call("sub",x,y)[:2]

    def div(self,x,y):
        quotient,negative,remainder=self.call("div",x,y)
        if negative:raise Refuse("native")
        return quotient,remainder
