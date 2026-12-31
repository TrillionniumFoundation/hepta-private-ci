"""v9 page quantization and native single-event dispatch. No target labels on this path."""
from pathlib import Path
import ctypes as C
import sys
from hashlib import sha256
import numpy as np

D=Path(__file__).resolve().parent
E=D.parent
HEADER=b'HCFLPG09'
WEIGHTS=8*28*1024*4
PAGE=16+WEIGHTS+4
DEN=129*2**42
RANGE=(485785,150455)
CENTER=(RANGE[0]+7*RANGE[1])*135*2**31
MARGIN=(9*DEN+9)//10
assert 0<CENTER-MARGIN<CENTER+MARGIN<2*CENTER<2**63
PINS={
    'arithmetic_hia/decimal.hepta':'a83b8df72ad42c940296f6b2ef78b712c5145d7949a205eb893a7a14ef81e5ca',
    'action_native/probe.py':'368e7154d0f027e7a6f65e5b1a042e5633f3322041801e33ac588ef3777a3c1a',
    'action_native/DEPENDENCIES.json':'d6ecf468c04549bd84317aa3c4704c6e490c1145746e41d26b6f6460e59ad7ad',
    'tier_intent/compile.py':'0f4a0b2ec05b89cab29d466ecc342e7e526b7506517c79bd866c947393a7d0e4',
    'tier_intent/PINS.json':'034bb2dc727c918a5b03f394bc867ea1605a91e723690e74e1eca9bcf76b5256',
    'stem_capacity/bank.py':'251d3e34ad785c6a389f39bd310d7faba5ce95614299e9835cfe771207d998ad',
    'stem.py':'ceffc3bd724bc4c1ce120678b502d27782057e9fb0c225aae18881809f55da25',
    'confluence/BUILT.json':'2ce32235f51787911391012685446bdd375e5b8506888c3ab1b0542846a9dacb',
}
def sha(data):return sha256(data).hexdigest()
if not __debug__ or sys.byteorder!='little':raise RuntimeError("checked little-endian execution required")
for source,digest in PINS.items():assert sha((E/source).read_bytes())==digest,source
sys.path[:0]=[str(E),str(E/'action_native')]
from probe import prepare


def assemble():
    seed=(E/'arithmetic_hia/decimal.hepta').read_text()
    prefix=seed[:seed.index('# Address:')]
    quant=seed[seed.index("fn convert("):]
    route=(D/'route.hepta').read_text()
    def change(s,pairs):
        for a,b in pairs:
            assert a in s,a
            s=s.replace(a,str(b))
        return s
    prefix=change(prefix,[('hepta_decimal','hepta_confluence'),('byte 76','byte 16'),('Q20','Q32'),
        ('const 76','const 16'),('const 5120','const 4096'),('endrow:usize = const 10','endrow:usize = const 8'),
        ('const 434499','const '+str(RANGE[0])),('const 134571','const '+str(RANGE[1]))])
    quant=change(quant,[('const 92160','const '+str(WEIGHTS)),('const 138','const 126'),
                        ('const 106','const 94'),('const 130','const 118')])
    route=change(route,[('MAGIC',int.from_bytes(HEADER,'little')),('PAGE',PAGE),
        ('MINIMUM',CENTER-MARGIN),('MAXIMUM',CENTER+MARGIN)])
    return '\n'.join((prefix,route,quant))


class Compiler:
    def __init__(self,deps,folder):
        _,emitter=prepare(deps)
        from hepta import hia_agent_assembly
        asm=assemble()
        core=hia_agent_assembly.assemble_program(asm)
        obj=emitter.emit_program_machine(core,foreign_buffer_exports=(('quantize',1<<20),('confluence',1<<20)))
        files=(folder/'a.so',folder/'b.so')
        for f in files:emitter.compile_program_machine(obj,program=core,output=f,linker='ld')
        assert files[0].read_bytes()==files[1].read_bytes()
        self.identity=dict(asm=sha(asm.encode('ascii')),core=core.sha256,object=sha(obj.object_bytes),
                           elf=sha(files[0].read_bytes()),elf_bytes=files[0].stat().st_size)
        self.lib=C.CDLL(str(files[0]))
        loan=[C.c_void_p,C.c_size_t]
        self.lib.quantize.argtypes=loan+loan
        self.lib.confluence.argtypes=3*loan+[C.c_uint32]+loan
        # Retain both the upper wrapper status and the lower v9 application result.
        self.lib.quantize.restype=self.lib.confluence.restype=C.c_uint64
    def convert(self,planes):
        assert planes.shape==(8,28,8,128) and planes.dtype==np.dtype('<f4')
        result=C.create_string_buffer(WEIGHTS)
        assert self.lib.quantize(planes.tobytes(),WEIGHTS,result,WEIGHTS)==0
        baseline=(np.rint(planes.astype('f8')*2**32)+2**31).astype('<u4')
        assert result.raw==baseline.tobytes()
        return result.raw


def wire(layer,source,query):
    if any(type(k) is not int or not 0<=k<256 for k in (layer,source,query)):
        raise ValueError("address fields must be independent bytes")
    return 9<<24|layer<<16|source<<8|query


class Reader:
    """Independent page buffers. The scratch output is private to a single caller."""
    def __init__(self,machine,planes,tags):
        assert planes.shape==(24,28,8,128) and list(tags)==list(range(24))
        self.machine=machine
        self.pages=[]
        self.output=C.create_string_buffer(252)
        for i in (0,8,16):
            quantized=machine.convert(planes[i:i+8])
            contents=HEADER+bytes(tags[i:i+8])+quantized+bytes(4)
            assert len(contents)==PAGE
            self.pages.append(C.create_string_buffer(contents,PAGE))
        self.initial=[sha(page.raw) for page in self.pages]
    def argument(self):
        return tuple(a for p in self.pages for a in (p,PAGE))
    def invoke(self,address):
        if type(address) is not int or not 0<=address<2**32:raise ValueError("address")
        return self.machine.lib.confluence(*self.argument(),address,self.output,len(self.output))
    def read(self,layer,source,query):
        address=wire(layer,source,query)
        rc=self.invoke(address)
        if rc in (1,2):return None
        if rc:raise RuntimeError("native wrapper failed")
        return self.output.raw[224:]
    def sweep(self):
        code=np.empty((24,8,128,28),'u1')
        scores=np.empty(code.shape,dtype='<i8')
        denied=0
        for layer,row,q in np.ndindex(32,8,128):
            rc=self.invoke(wire(layer,row,q))
            if layer>=24:
                assert rc==1 and not any(self.output.raw)
                denied+=1
                continue
            assert rc==0
            scores[layer,row,q]=np.frombuffer(self.output,'<i8',28)-CENTER
            code[layer,row,q]=np.frombuffer(self.output,'u1',28,224)
        assert [sha(p.raw) for p in self.pages]==self.initial
        assert np.all(abs(scores)>=MARGIN) and np.array_equal(scores>0,code)
        return code,scores,denied


def snapshot(reader,expected):
    """Bind an immutable page bundle to independent trusted digests before accepting requests."""
    expected=tuple(expected)
    pages=tuple(p.raw for p in reader.pages)
    if len(pages)!=3 or any(len(p)!=PAGE for p in pages) or tuple(map(sha,pages))!=expected:
        raise ValueError("wrong active page snapshot")
    fn=reader.machine.lib.confluence
    args=tuple(a for p in pages for a in (p,PAGE))
    def read(layer,source,query):
        try:address=wire(layer,source,query)
        except ValueError:return None
        answer=C.create_string_buffer(252)
        rc=fn(*args,address,answer,len(answer))
        if rc in (1,2):return None
        if rc:raise RuntimeError("native wrapper failed")
        return answer.raw[224:]
    return read
