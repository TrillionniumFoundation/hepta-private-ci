"""A one-bit timing pilot and HIA delay field for an explicitly instrumented stream."""
from pathlib import Path
import hashlib,sys,runpy,json,ctypes as ct
P=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def need(q):
    if not q:raise ValueError("time marks")
def read(p,h):
    need(p.is_file()and not p.is_symlink())
    z=p.read_bytes()
    need(sha(z)==h)
    return z
builder=P/"history_av_cross_hia.py"
read(builder,"00ca61e79d465f44741dac51100fe8646641b83ee0689a9d0ffaeb63fafc6638")
base=runpy.run_path(str(builder))
pilot="10100100011101011001000111101000110100100"
N=33
BITS=(1<<N)-1
W=int(pilot[::-1],2)
SLOTS=tuple(W>>s & BITS for s in range(9))
D=18
CAP=1<<20
need(len(pilot)==41 and all((x^y).bit_count()==D for i,x in enumerate(SLOTS)for y in SLOTS[:i]))
def decode(raw,known):
    need(0<=raw<=BITS and 0<=known<=BITS)
    cost=[2*((v^raw)&known).bit_count()+N-known.bit_count()for v in SLOTS]
    ok=[1<<(8-i)for i,d in enumerate(cost)if d<D]
    need(len(ok)<=1)
    return sum(ok)
class Code(base["Code"]):
    def pc(self,x):
        for shift in (1,2,4,8,16,32):
            mask=self.value(sum(1<<j for j in range(N) if not(j&shift)))
            a=self.op("bit.and",x,mask)
            b=self.op("bit.and",self.shr(x,shift),mask)
            x=self.add(a,b)
        return x
    def sensor(self):
        raw,valid=self.checked(0,BITS),self.checked(1,BITS)
        known=self.pc(valid)
        out=self.value(0)
        for i,slot in enumerate(SLOTS):
            err=self.op("bit.and",self.xor(raw,self.value(slot)),valid)
            cost=self.add(self.shl(self.pc(err),1),self.value(N-D))
            accepted=self.less(cost,known)
            out=self.add(out,self.which(accepted,self.value(1<<(8-i)),self.value(0)))
        return self.finish(out)
    def partial(self):
        field,group=self.checked(0,511),self.checked(1,2)
        v=self.op("int.shr.checked",field,self.mul(group,self.value(3)))
        out=self.value(0)
        for j in range(3):
            w=self.masked(self.shr(v,j) if j else v,1)
            out=self.add(out,self.mul(w,self.checked(j+2,2*CAP)))
        return self.finish(out)
def program():
    seed="hia-asm.v1 hepta.hia.program.v8 av_mark\nexports(sensor,partial)\n"
    return (seed+Code("sensor",2).sensor()+Code("partial",5).partial()).encode("ascii")
def build(tools,hepta,lib,emit):
    source=program()
    path=P/"history_av_mark.hepta"
    if emit:path.open("xb").write(source)
    need(path.read_bytes()==source)
    sys.path.insert(0,str(tools.resolve()))
    from hcsn.leased_stem_20261230 import hia_kernel as k
    read(Path(k.__file__),"1401a4eec111d49e335221090e362cff11a616df32ffe3b7f948d4d9d36650ad")
    asm,native,_=k._compiler(hepta)
    model=asm.assemble_program(source.decode("ascii"),source_name=path.name)
    need(not lib.exists()and not lib.is_symlink())
    r=native.build_program_machine(model.as_dict(),lib.resolve())
    need(r["ok"]and r["artifact_sha256"]==sha(lib.read_bytes()))
    out={k:r[k]for k in ("target","implementation_sha256","artifact_bytes","artifact_sha256","machine_text_bytes","machine_text_sha256")}
    out.update(source=sha(source),builder=sha(Path(__file__).read_bytes()),pilot=W.to_bytes(6,"little").hex(),slots=list(SLOTS))
    return out
def load(lib,r):
    read(lib,r["artifact_sha256"])
    need(r["source"]==sha(program())and r["builder"]==sha(Path(__file__).read_bytes()))
    m=ct.CDLL(str(lib.resolve()))
    for f,n in [(m.sensor,2),(m.partial,5)]:
        f.argtypes=[ct.c_uint64]*n
        f.restype=ct.c_uint64
    return m
if __name__=="__main__":
    tools,hepta,lib,dest=map(Path,sys.argv[1:5])
    base["clock"].emit(dest,build(tools,hepta,lib,"--emit"in sys.argv[5:]))
