"""Causal environment-free HIA field builder. Unordered time hypotheses, integer pulses."""
import hashlib,runpy,json,sys,ctypes as ct
from pathlib import Path
P=Path(__file__).resolve().parent
def need(q):
    if not q:raise ValueError("ID kernel")
def sha(b):return hashlib.sha256(b).hexdigest()
path=P/"history_av_cross_hia.py"
need(path.is_file()and not path.is_symlink()and sha(path.read_bytes())=="00ca61e79d465f44741dac51100fe8646641b83ee0689a9d0ffaeb63fafc6638")
base=runpy.run_path(str(path))
PARAMS=(6,2,3,2,2)
minimum,tol,divisor,exclude,spread=PARAMS
class Code(base["Code"]):
    def either(self,a,b):return self.op("bool.or",a,b,kind="bool")
    def both(self,a,b):return self.op("bool.and",a,b,kind="bool")
    def same(self,a,b):return self.op("compare.eq",a,b,kind="bool")
    def intersect(self,a,b):return self.op("bit.and",a,b)
    def mass(self):
        src,qry,a,b=[self.checked(i,510)for i in range(4)]
        bias=self.value(255)
        one=self.value(1)
        zero=self.value(0)
        low=self.value(255+minimum)
        weak=self.either(self.less(a,low),self.less(b,low))
        def dist(x,top):
            diff=self.sub(top,x)
            return self.either(self.less(diff,self.value(tol+1)),
                 self.less(self.add(self.mul(diff,self.value(divisor)),bias),self.add(top,one)))
        alive=self.either(dist(src,a),dist(qry,b))
        p=self.sub(self.which(self.less(bias,src),src,self.value(256)),bias)
        return self.finish(self.which(weak,zero,self.which(alive,self.mul(p,p),zero)))
    def certify(self):
        bits,p,n=[self.checked(i,511)for i in range(3)]
        zero=self.value(0)
        unanimous=self.either(self.same(self.intersect(bits,p),bits),self.same(self.intersect(bits,n),bits))
        answer=self.which(unanimous,zero,self.value(4))
        far=zero
        for i in range(spread+1,9):far=self.op("bit.or",far,self.shr(bits,i))
        wide=self.less(zero,self.intersect(bits,far))
        cross=self.both(self.less(zero,self.masked(bits,4)),self.less(zero,self.shr(bits,5)))
        answer=self.which(self.either(wide,cross),self.value(3),answer)
        around=self.value(sum(1<<i for i in range(9)if abs(i-4)<exclude))
        answer=self.which(self.less(zero,self.intersect(bits,around)),self.value(2),answer)
        return self.finish(self.which(self.same(bits,zero),self.value(1),answer))
    def mix(self):
        field=self.checked(0,(1<<48)-1)
        z=self.value(0)
        for i in range(3):
            w=self.masked(self.shr(field,16*i)if i else field,16)
            z=self.add(z,self.mul(w,self.checked(i+1,1<<21)))
        return self.finish(z)
def program():
    head="hia-asm.v1 hepta.hia.program.v8 av_id\nexports(mass,certify,mix)\n"
    return (head+Code("mass",4).mass()+Code("certify",3).certify()+Code("mix",4).mix()).encode("ascii")
def build(tools,hepta,lib,emit):
    source=program()
    path=P/"history_av_id.hepta"
    if emit:path.open("xb").write(source)
    need(path.read_bytes()==source)
    sys.path.insert(0,str(tools.resolve()))
    from hcsn.leased_stem_20261230 import hia_kernel as k
    need(sha(Path(k.__file__).read_bytes())=="1401a4eec111d49e335221090e362cff11a616df32ffe3b7f948d4d9d36650ad")
    asm,native,_=k._compiler(hepta)
    m=asm.assemble_program(source.decode("ascii"),source_name=path.name)
    need(not lib.exists()and not lib.is_symlink())
    r=native.build_program_machine(m.as_dict(),lib.resolve())
    need(r["ok"]and sha(lib.read_bytes())==r["artifact_sha256"])
    out={k:r[k]for k in ("target","implementation_sha256","artifact_bytes","artifact_sha256","machine_text_bytes","machine_text_sha256")}
    out.update(source=sha(source),builder=sha(Path(__file__).read_bytes()),parameters=PARAMS)
    return out
def load(lib,r):
    need(lib.is_file()and not lib.is_symlink()and sha(lib.read_bytes())==r["artifact_sha256"])
    need(sha(program())==r["source"]and sha(Path(__file__).read_bytes())==r["builder"])
    m=ct.CDLL(str(lib.resolve()))
    for f,n in ((m.mass,4),(m.certify,3),(m.mix,4)):
        f.argtypes=[ct.c_uint64]*n
        f.restype=ct.c_uint64
    return m
if __name__=="__main__":
    tools,hepta,lib,dest=map(Path,sys.argv[1:5])
    base["clock"].emit(dest,build(tools,hepta,lib,"--emit"in sys.argv[5:]))
