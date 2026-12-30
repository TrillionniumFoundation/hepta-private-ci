"""Fixed HIA v9 64-bit support intersection. No model or data imported from the benchmark."""
import sys,json,os,ctypes as C,tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'action_native'))
from probe import prepare,sha
from random import Random
U=C.c_uint64
class Segment:
    def __init__(self,deps,tmp):
        _,native=prepare(deps)
        from hepta import hia_agent_assembly
        raw=(HERE/'support.hepta').read_bytes()
        core=hia_agent_assembly.assemble_program(raw.decode('ascii'))
        o=native.emit_program_machine(core,foreign_buffer_exports=(('support',1<<20),))
        first=tmp/'a.so'
        second=tmp/'b.so'
        for file in [first,second]:
            native.compile_program_machine(o,program=core,output=file,linker='ld')
        assert first.read_bytes()==second.read_bytes()
        self.identity=dict(source=sha(raw),core=core.sha256,object=sha(o.object_bytes),elf=sha(first.read_bytes()))
        assert sys.byteorder=='little'
        self.library=C.CDLL(str(first))
        self.fn=self.library.support
        self.fn.argtypes=[C.c_void_p,C.c_size_t,C.c_void_p,C.c_size_t]
        self.fn.restype=C.c_uint32
        self.count=self.words=0
    def intersect(self,flags,gate,n):
        assert 1<=len(flags)<=4 and 0<n<=26214*64
        bits=(1<<n)-1
        assert 0<=gate<=bits and all(0<=x<=bits for x in flags)
        lanes=[*flags,*([bits]*(4-len(flags))),gate]
        length=(n+63)//64
        # Consecutive words give access to a common range of 64 world IDs in five columns.
        encoded=[z.to_bytes(length*8,'little') for z in lanes]
        buf=b''.join(seg[i:i+8] for i in range(0,length*8,8) for seg in encoded)
        result=(U*length)()
        assert self.fn(buf,len(buf),result,C.sizeof(result))==0
        got=int.from_bytes(bytes(result),'little')
        compare=gate
        for v in flags:compare&=v
        assert got==compare
        self.count+=1
        self.words+=length
        return got
def test(deps):
    with tempfile.TemporaryDirectory() as tmp:
        seg=Segment(deps,Path(tmp))
        rng=Random(236)
        for size in (1,2,63,64,65,128,129,2999,3000,3950,4097,16384):
            for order in range(1,5):
                full=(1<<size)-1
                assert seg.intersect([full]*order,full,size)==full
                for j in range(12):seg.intersect([rng.getrandbits(size) for _ in range(order)],rng.getrandbits(size),size)
        raw=(U*10)()
        result=(U*2)()
        for a,b in [(41,8),(40,7),(80,8),(40,16)]:
            assert seg.fn(raw,a,result,b)==1
        print(json.dumps(dict(identity=seg.identity,count=seg.count,words=seg.words,invalid=4),sort_keys=True,indent=1))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('checks required')
    test(Path(sys.argv[1]).resolve())
