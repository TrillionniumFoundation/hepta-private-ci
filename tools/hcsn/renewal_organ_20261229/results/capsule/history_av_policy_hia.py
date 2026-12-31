"""Runtime-editable HIA cut in a finite distortion field. No media access."""
from pathlib import Path
import hashlib,sys,ctypes as ct,runpy
P=Path(__file__).resolve().parent
def need(x):
    if not x:raise ValueError("policy")
def sha(b):return hashlib.sha256(b).hexdigest()
file=P/"history_av_id_hia.py"
need(not file.is_symlink() and sha(file.read_bytes())=="67ba9a0d6c442eeab7d5fc97daee18c8d5667ac58cf668a9f3411b0dc861ece5")
old=runpy.run_path(str(file))
base=old["base"]
SCALE=4096
class Code(old["Code"]):
    def cut(self):
        # Encoded value 0 is disabled. k0 and k1 are upward-rounded costs.
        a,s,q=[self.checked(i,SCALE)for i in range(3)]
        strength=self.checked(3,255)
        active=self.either(self.less(s,a),self.less(q,a))
        w=self.which(self.less(strength,self.value(1)),self.value(1),strength)
        return self.finish(self.which(active,self.mul(w,w),self.value(0)))
def program():
    s="hia-asm.v1 hepta.hia.program.v8 av_policy\nexports(cut,certify,mix)\n"
    return (s+Code("cut",4).cut()+Code("certify",3).certify()+Code("mix",4).mix()).encode("ascii")
def build(tools,hepta,lib,emit):
    source=program()
    path=P/"history_av_policy.hepta"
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
    out.update(source=sha(source),builder=sha(Path(__file__).read_bytes()),grid=SCALE)
    return out
def load(lib,r):
    need(lib.is_file()and not lib.is_symlink()and sha(lib.read_bytes())==r["artifact_sha256"])
    need(sha(program())==r["source"]and sha(Path(__file__).read_bytes())==r["builder"])
    m=ct.CDLL(str(lib.resolve()))
    for f,n in ((m.cut,4),(m.certify,3),(m.mix,4)):
        f.argtypes=[ct.c_uint64]*n
        f.restype=ct.c_uint64
    return m
if __name__=="__main__":
    tools,hepta,lib,dest=map(Path,sys.argv[1:5])
    base["clock"].emit(dest,build(tools,hepta,lib,"--emit"in sys.argv[5:]))
