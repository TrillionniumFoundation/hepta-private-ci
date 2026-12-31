"""Read the bound HCSN unit planes and run the native v9 gate. One caller at a time."""
from pathlib import Path
import base64
import ctypes as C
import importlib.util
import sys
import tempfile
import zlib
from hashlib import sha256

D=Path(__file__).resolve().parent
E=D.parent
HEADER=b'HIAQTY09'
WEIGHTS=8*17*128*4
FRAME=24+WEIGHTS+4
DEN=129*2**42
RESPONSE=(386063,119570)
CENTER=(RESPONSE[0]+16*RESPONSE[1])*135*2**31
MARGIN=(9*DEN+9)//10
assert 0<CENTER-MARGIN<CENTER+MARGIN<2*CENTER<2**63
DIGEST="eaae8e375d148cf970c9b878a923ac03b76d95c68dafa48586c40877dca7889d"
PINS={
    'arithmetic_hia/decimal.hepta':'a83b8df72ad42c940296f6b2ef78b712c5145d7949a205eb893a7a14ef81e5ca',
    'action_native/probe.py':'368e7154d0f027e7a6f65e5b1a042e5633f3322041801e33ac588ef3777a3c1a',
    'action_native/DEPENDENCIES.json':'d6ecf468c04549bd84317aa3c4704c6e490c1145746e41d26b6f6460e59ad7ad',
    'field_fraction/fraction_cell.py':'637d34250cb0c9523fce94a902aa1cfee3ca833bfe9bf60ddc5f192ec942748b',
    'field_fraction/integer_kernel.py':'9de05ae804f4769a4acc6987fec2159e143d7ba0aafd2f1c08c086dde37caf83',
    'quantity_hia/gate.hepta':'2fd97317a26de0b643f0b7ce84db6ffc78dd0633c6a063014411bf4dc1786d83',
}
def sha(data):return sha256(data).hexdigest()
if not __debug__ or sys.byteorder!='little':raise RuntimeError("checked little-endian execution required")
for source,digest in PINS.items():
    if sha((E/source).read_bytes())!=digest:raise ValueError("changed source "+source)


def assemble():
    seed=(E/'arithmetic_hia/decimal.hepta').read_text()
    prefix=seed[:seed.index('# Address:')]
    quant=seed[seed.index("fn convert("):]
    inspect=seed[seed.index("fn coordinate("):seed.index("# Copy-on-write")]
    gate=(D/'gate.hepta').read_text()
    magic=int.from_bytes(HEADER,'little')
    def change(s,pairs):
        for a,b in pairs:
            assert a in s,a
            s=s.replace(a,str(b))
        return s
    prefix=change(prefix,[('hepta_decimal','hepta_quantity'),('byte 76','byte 24'),('Q20','Q32'),
        ('const 76','const 24'),('const 5120','const 8704'),('endrow:usize = const 10','endrow:usize = const 17'),
        ('const 434499','const '+str(RESPONSE[0])),('const 134571','const '+str(RESPONSE[1]))])
    quant=change(quant,[('const 92160','const '+str(WEIGHTS)),('const 138','const 126'),
                        ('const 106','const 94'),('const 130','const 118')])
    gate=change(gate,[('MAGIC',magic),('FRAME',FRAME),('MINIMUM',CENTER-MARGIN),('MAXIMUM',CENTER+MARGIN)])
    inspect=change(inspect,[('planes:u8 = const 18','planes:u8 = const 8'),('rows:u8 = const 10','rows:u8 = const 17'),
        ('const 92240','const '+str(FRAME)),('4120867623820937544',magic)])
    return '\n'.join((prefix,gate,inspect,quant))


def compile_units(deps,tmp):
    spec=importlib.util.spec_from_file_location("_quantity_probe",E/"action_native"/"probe.py")
    p=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(p)
    paths=sys.path[:]
    try:
        _,emitter=p.prepare(deps)
        from hepta import hia_agent_assembly
        asm=assemble()
        core=hia_agent_assembly.assemble_program(asm)
        names=("quantize","projection","unitgate")
        obj=emitter.emit_program_machine(core,foreign_buffer_exports=tuple((fn,1<<20) for fn in names))
        first,second=tmp/"one.so",tmp/"two.so"
        for f in (first,second):emitter.compile_program_machine(obj,program=core,output=f,linker='ld')
        if first.read_bytes()!=second.read_bytes():raise ValueError("emitter mismatch")
        identity=dict(asm=sha(asm.encode('ascii')),core=core.sha256,object=sha(obj.object_bytes),
                      elf=sha(first.read_bytes()),elf_bytes=first.stat().st_size)
        lib=C.CDLL(str(first))
        for name in names:
            fn=getattr(lib,name)
            fn.argtypes=[C.c_void_p,C.c_size_t]*2
            fn.restype=C.c_uint64
        return lib,identity
    finally:
        sys.path[:]=paths


def read_planes():
    raw=zlib.decompress(base64.b64decode((D/"UNIT.z.base64").read_text().strip(),validate=True))
    if len(raw)!=WEIGHTS or sha(raw)!=DIGEST:raise ValueError("unexpected unit planes")
    return raw


class UnitMachine:
    def __init__(self,deps):
        raw=read_planes()
        with tempfile.TemporaryDirectory() as folder:
            self.lib,self.identity=compile_units(Path(deps).resolve(),Path(folder))
        converted=C.create_string_buffer(WEIGHTS)
        if self.lib.quantize(raw,WEIGHTS,converted,WEIGHTS):raise ValueError("unit quantization")
        self.identity.update(source=DIGEST,model=sha(converted.raw))
        if self.identity["model"]!="ffcb6fb7ebf85c327d0b63337305e670f29828393877790a016da722dd7f7bf4":
            raise ValueError("unexpected native Q32 readback")
        self.src=C.create_string_buffer(bytes(24)+converted.raw+bytes(4),FRAME)
        self.dst=C.create_string_buffer(8)

    def invoke(self,request):
        if len(request)!=24:raise ValueError("header")
        C.memmove(self.src,request,24)
        return self.lib.unitgate(self.src,FRAME,self.dst,8),self.dst.raw

    def gate(self,op,x,y):
        request=HEADER+bytes([op])+bytes(i+8 for i in x+y)+bytes(3)
        rc,payload=self.invoke(request)
        if rc:
            return (rc if rc in (1,2,3) and not any(payload) else 4),None,None
        if payload[6:]!=bytes((op,9)) or max(payload[:6])>=17:return 4,None,None
        return 0,payload[6],tuple(i-8 for i in payload[:6])

    def projection(self,plane,row,col):
        request=HEADER+bytes((plane,row,col,0))+bytes(12)
        C.memmove(self.src,request,24)
        if self.lib.projection(self.src,FRAME,self.dst,8):raise ValueError("projection")
        return int.from_bytes(self.dst.raw,'little')-CENTER
