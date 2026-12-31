"""Compose a single v9 semantic and fixed-point reader for frozen event addresses."""
from pathlib import Path
import ctypes as C
import hashlib
import sys
import re
import numpy as np

ROOT=Path(__file__).resolve().parent
F=ROOT.parent/"story_frames"
H=ROOT.parent/"story_hia"
def sha(raw):return hashlib.sha256(raw).hexdigest()

def check_versions():
    if not __debug__ or sys.byteorder!="little":raise RuntimeError("checked little-endian execution required")
    pins={
        F/'LOCK.sha256':'614349daad41c1db4590f05f83be0547951dcbf846d7cc6896e633335b4f7430',
        F/'INPUTS.json':'f58b6c71bb9909595a878c3c85e321e44e71c30946239718e81bc83df00e8b8b',
        H/'controller.hepta':'26803dbe15ee1e2808638e2af7e89f36d46dd6c247141803c8eaee985200fa4a',
        H/'route.hepta':'515e29e700ae246680a79facabb9fa385963061a074b06cc4cf6f3d09a4cd9ef',
        H/'engine.py':'59472f887f38fb37a1d4d744988d0c95e3d602c488b5f493439e9e84ed30034d',
        H.parent/'field_fraction/integer_kernel.py':'9de05ae804f4769a4acc6987fec2159e143d7ba0aafd2f1c08c086dde37caf83',
        H.parent/'field_fraction/fraction_cell.py':'637d34250cb0c9523fce94a902aa1cfee3ca833bfe9bf60ddc5f192ec942748b',
        H.parent/'action_native/probe.py':'368e7154d0f027e7a6f65e5b1a042e5633f3322041801e33ac588ef3777a3c1a',
        H.parent/'action_native/DEPENDENCIES.json':'d6ecf468c04549bd84317aa3c4704c6e490c1145746e41d26b6f6460e59ad7ad',
        H.parent/'tier_intent/compile.py':'0f4a0b2ec05b89cab29d466ecc342e7e526b7506517c79bd866c947393a7d0e4',
    }
    for path,digest in pins.items():assert sha(path.read_bytes())==digest,path.name
    for line in (F/'LOCK.sha256').read_text().splitlines():
        digest,name=line.split('  ')
        if name.endswith(('.py','.hepta')) or name in ('IMAGES.json','../story_tier/READ_10.json'):
            assert sha((F/name).read_bytes())==digest,name

check_versions()
sys.path[:0]=[str(F),str(H),str(H.parent/'field_fraction'),str(H.parent/'field_decimal')]
from compose import compose,NBYTES,SHAPE,DEN
from engine import Machine,prepare,KINDS
from decimal_cell import split_decimal,position,DIGITS
from fraction_cell import FractionCell

HEADER=b'HIAFRM09'
BASE=12+2*255
FRAME=BASE+NBYTES+4
OUT=1024
Q22=(386063,119570)


def assemble():
    asm,center=compose(*Q22)
    # Only complete integer literal tokens are replaced in their respective functions.
    def numbers(part,table):
        seen=set()
        def replace(match):
            k=int(match[1])
            seen.add(k)
            return 'const '+str(table.get(k,k))
        result=re.sub(r"\bconst ([0-9]+)\b",replace,part)
        assert set(table)<=seen,set(table)-seen
        return result
    def once(text,a,b):
        assert text.count(a)==1,a
        return text.replace(a,b)
    first,t=asm.split("fn finish(")
    first=numbers(first,{76:BASE,100:520,124:544})
    first=first.replace('hepta_story','hepta_frames').replace('byte 76','byte 522').replace(
        'Q20','Q32').replace('one half','0.90')
    schedule,t=t.split("fn clockstep(")
    schedule=numbers(schedule,{64:255,65:256,44:267})
    control,t=t.split("fn story(")
    control=numbers(control,{32:255,31:254,68:259,69:260,66:257,67:258})
    control=control.replace('aligned 32-byte','aligned 255-byte').replace('dst[68]','dst[259]')
    # Every long division processes 63 extra zero digits under the native loop.
    control=once(control,"  branch nonzero bring(src,dst,num,den,width) decline(dst,divzero)",
        """  scale:usize = const 63
  digits:usize = int.add.checked(width,scale)
  branch nonzero bring(src,dst,num,den,digits) decline(dst,divzero)""")
    control=once(control,"""  pi:usize = int.add.checked(x,at)
  value:u8 = buffer.load(s,pi)""","""  shift:usize = const 63
  useinput:bool = compare.ge(at,shift)
  safeat:usize = select(useinput,at,shift)
  real:usize = int.sub.checked(safeat,shift)
  pi:usize = int.add.checked(x,real)
  raw:u8 = buffer.load(s,pi)
  emptydigit:u8 = const 0
  value:u8 = select(useinput,raw,emptydigit)""")
    front,tail=t.split("fn coordinate(")
    front=numbers(front,{31:127,32:255,44:267,66:257,604:OUT})
    asm=(first+'fn finish('+schedule+'fn clockstep('+control+'fn story('+front+'fn coordinate('+tail)
    return numbers(asm,{NBYTES+80:FRAME,int.from_bytes(b'HIASTY09','little'):int.from_bytes(HEADER,'little')}),center


class Native(Machine):
    def __init__(self,deps,tmp):
        text,self.center=assemble()
        old=sys.path[:]
        try:
            _,emitter=prepare(deps)
            from hepta import hia_agent_assembly
            core=hia_agent_assembly.assemble_program(text)
            obj=emitter.emit_program_machine(core,foreign_buffer_exports=tuple(
                (k,1<<20) for k in ('story','projection','quantize')))
            files=tmp/'one.so',tmp/'two.so'
            for path in files:
                emitter.compile_program_machine(obj,program=core,output=path,linker='ld')
            assert files[0].read_bytes()==files[1].read_bytes()
            self.meta=dict(asm=sha(text.encode('ascii')),core=core.sha256,object=sha(obj.object_bytes),
                           elf=sha(files[0].read_bytes()),elf_bytes=files[0].stat().st_size)
            self.lib=C.CDLL(str(files[0]))
            for fn in self.lib.story,self.lib.projection,self.lib.quantize:
                fn.restype=C.c_uint32
                fn.argtypes=[C.c_void_p,C.c_size_t,C.c_void_p,C.c_size_t]
            self.clock=self.lib.clockstep
            self.clock.argtypes=[C.c_uint64]*3
            self.clock.restype=C.c_uint64
        finally:
            sys.path[:]=old
    def attach(self,w):
        # The parent loader checks v9 Q32 byte-for-byte against an independent conversion.
        return Reader(self,self.build(w).payload)


def message(row,col,x,y):
    if not (type(row) is int and 0<=row<11 and type(col) is int and 0<=col<128):
        raise ValueError("address")
    a,b=split_decimal(x),split_decimal(y)
    if a is None or b is None:raise ValueError("literal")
    t=max(a[1],b[1])
    def align(q):return (q[0]+'0'*(t-q[1])).lstrip('0') or '0'
    u,v=align(a),align(b)
    assert max(len(u),len(v))<=127
    return HEADER+bytes((row,len(u),len(v),col))+b''.join(
        bytes(DIGITS.index(c) for c in reversed(s)).ljust(255,b'\0') for s in (u,v)),t


class Reader:
    def __init__(self,machine,payload):
        self.machine=machine
        self.payload=payload
        self.src=C.create_string_buffer(bytes(BASE)+payload+bytes(4),FRAME)
        self.dst=(C.c_uint8*OUT)()
        self.reset()
    def reset(self):
        self.digits=[0,0,0]
        self.seen=0
        self.calls=0
    def stats(self):
        return dict(calls=self.calls,digit_calls=dict(zip(('add','sub','mul'),self.digits)),
                    distinct_digits=self.seen.bit_count())
    def project(self):
        z=np.empty(SHAPE,dtype=np.int64)
        answer=(C.c_uint64*1)()
        for plane,row,col in np.ndindex(SHAPE):
            C.memmove(self.src,HEADER+bytes((plane,row,col,0)),12)
            assert not self.machine.lib.projection(self.src,FRAME,answer,8)
            z[plane,row,col]=answer[0]-self.machine.center
        return z
    def forward(self,row,col,x,y):
        packet,t=message(row,col,x,y)
        C.memmove(self.src,packet,BASE)
        self.calls+=1
        code=self.machine.lib.story(self.src,FRAME,self.dst,OUT)
        if code:raise ArithmeticError(code)
        out=self.dst
        for k in range(3):
            self.digits[k]+=int.from_bytes(bytes(out[520+8*k:528+8*k]),'little')
        self.seen|=int.from_bytes(bytes(out[544:]),'little')
        sign,n,kind,fault=out[255:259]
        assert not sign and kind<5 and fault in (0,1,2)
        op=KINDS[kind]
        if not kind:
            assert not n and not fault
            return op,None,'stop'
        if fault:
            assert kind==4 and not n
            return op,None,'zero' if fault==2 else 'remainder'
        assert 1<=n<=254 and not any(c>9 for c in out[:n])
        places=63 if kind==4 else 2*t if kind==3 else t
        val=position(''.join(DIGITS[c] for c in reversed(out[:n])),places)
        return (op,val,'ok') if split_decimal(val) else (op,None,'capacity')
