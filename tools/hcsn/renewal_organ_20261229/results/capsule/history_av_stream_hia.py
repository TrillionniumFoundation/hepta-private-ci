"""HIA causal timing field with irrevocable unique-prefix acceptance."""
from pathlib import Path
import sys,runpy,hashlib,ctypes as ct,json
P=Path(__file__).resolve().parent
def need(ok):
    if not ok:raise ValueError("stream guard")
def sha(b):return hashlib.sha256(b).hexdigest()
h=P/"history_av_mark_hia.py"
need(sha(h.read_bytes())=="a6d9a3857b9b27601ad8fc23908e20c62b082def23fdbd227d69950956252ca6")
base=runpy.run_path(str(h))
pilot="01111001000111010010111011000101001111001"
W=int(pilot[::-1],2)
MASK=(1<<33)-1
SLOTS=tuple(W>>i & MASK for i in range(9))
class Code(base["Code"]):
    def stream(self):
        n=self.checked(2,33)
        one=self.value(1)
        zero=self.value(0)
        active=self.sub(self.op("int.shl.checked",one,n),one)
        known=self.op("bit.and",active,self.checked(1,MASK))
        raw=self.checked(0,MASK)
        erased=self.sub(n,self.pc(known))
        field=count=zero
        for j,v in enumerate(SLOTS):
            flips=self.pc(self.op("bit.and",known,self.xor(self.value(v),raw)))
            cost=self.add(erased,self.shl(flips,1))
            plausible=self.less(cost,self.value(18))
            field=self.add(field,self.which(plausible,self.value(1<<(8-j)),zero))
            count=self.add(count,self.which(plausible,one,zero))
        return self.finish(self.which(self.less(count,self.value(2)),field,zero))
def program():
    s="hia-asm.v1 hepta.hia.program.v8 av_stream\nexports(sensor,partial)\n"
    return (s+Code("sensor",3).stream()+Code("partial",5).partial()).encode("ascii")

def build(tools,hepta,lib,emit):
    source=program()
    path=P/"history_av_stream.hepta"
    if emit:path.open("xb").write(source)
    need(path.read_bytes()==source)
    sys.path.insert(0,str(tools.resolve()))
    from hcsn.leased_stem_20261230 import hia_kernel as k
    base["read"](Path(k.__file__),"1401a4eec111d49e335221090e362cff11a616df32ffe3b7f948d4d9d36650ad")
    asm,native,_=k._compiler(hepta)
    m=asm.assemble_program(source.decode("ascii"),source_name=path.name)
    need(not lib.exists()and not lib.is_symlink())
    r=native.build_program_machine(m.as_dict(),lib.resolve())
    need(r["ok"]and r["artifact_sha256"]==sha(lib.read_bytes()))
    out={k:r[k]for k in ("target","implementation_sha256","artifact_bytes","artifact_sha256","machine_text_bytes","machine_text_sha256")}
    out.update(source=sha(source),builder=sha(Path(__file__).read_bytes()),pilot=W.to_bytes(6,"little").hex(),slots=list(SLOTS))
    return out
def load(lib,r):
    base["read"](lib,r["artifact_sha256"])
    need(sha(program())==r["source"] and sha(Path(__file__).read_bytes())==r["builder"])
    m=ct.CDLL(str(lib.resolve()))
    for f,n in ((m.sensor,3),(m.partial,5)):
        f.argtypes=[ct.c_uint64]*n
        f.restype=ct.c_uint64
    return m
if __name__=="__main__":
    tools,hepta,lib,dest=map(Path,sys.argv[1:5])
    base["base"]["clock"].emit(dest,build(tools,hepta,lib,"--emit"in sys.argv[5:]))
