"""Generate native HIA for a Q32 clock with a corrective half-step readout."""
from pathlib import Path
import runpy,json,sys,hashlib,ctypes as ct,struct
P=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok):
    if not ok:raise ValueError("HIA cross")
lower=P/"history_av_clock_lower.py"
need(sha(lower.read_bytes())=="772b8e7b4ba09421305e158a9fcf293ed3a51d482fcccae18ef1186a11009a0f")
base=runpy.run_path(str(lower))
ref=base["ref"]
clock=ref["clock"]
data=(P/"history_av_cross_fit.json").read_bytes()
need(sha(data)=="18bd8bf09b198b2dcbb10621396e6774c696f31be30b0bd294a72f1667f2bc87")
receipt=json.loads(data)
blob=bytes.fromhex(receipt["summary"]["fields"])
need(len(blob)==114 and sha(blob)==receipt["summary"]["weights_sha256"])
Q=ref["unblob"](blob[:84],32)
pr=list(zip(blob[84:90:2],blob[85:90:2]))
mask=struct.unpack("<3Q",blob[90:])
def valid():
    for row in Q:
        need(max(row[0]+row[1],row[2]+row[3]+row[4],row[5]+row[6])<1<<32)
valid()
CAP=1<<32
class Code(base["Code"]):
    def mul(self,x,y):return self.op("int.mul.checked",x,y)
    def select(self,s,j):
        a,b,c=[self.value(row[j])for row in Q]
        return self.which(self.less(s,self.value(1)),a,self.which(self.less(s,self.value(2)),b,c))
    def affine(self,cols):
        s=self.checked(0,2)
        v=self.mul(self.checked(1,CAP),self.select(s,cols[0]))
        if len(cols)==3:
            v=self.add(v,self.mul(self.checked(2,CAP),self.select(s,cols[1])))
        q=self.add(self.shr(v,32),self.select(s,cols[-1]))
        return self.finish(self.rounded(q,v,32))
    def xor(self,x,y):return self.op("bit.xor",x,y)
    def raw_score(self):
        def w(j):
            a=self.shl(self.checked(j,CAP),3)
            b=self.mul(self.checked(j+2,CAP),self.value(6))
            c=self.mul(self.checked(j+4,CAP),self.value(3))
            return self.add(self.add(a,b),c)
        a,b=w(0),w(1)
        neg=self.less(b,a)
        mag=self.sub(self.which(neg,a,b),self.which(neg,b,a))
        return neg,mag
    def decision(self,neg,p):
        lim=self.value(16384)
        q=self.which(self.less(p,lim),p,lim)
        return self.which(neg,self.sub(lim,q),self.add(lim,q))
    def score(self):
        neg,mag=self.raw_score()
        k=self.shr(mag,21)
        p=self.rounded(k,mag,21)
        normal=self.decision(neg,p)
        r=self.masked(self.add(mag,self.value(1048602)),21)
        close=self.less(r,self.value(44))
        self.text.append("  branch "+close+" check("+r+","+k+","+p+","+neg+") done("+normal+")")
        self.text+=["block done(plain:u64)","  ret(plain)","block check(row:u64,col:u64,q:u64,sign:bool)"]
        self.literals={}
        bits=[]
        for i,(a,b)in enumerate(pr):
            u=self.add(self.mul("col",self.value(a)),self.mul("row",self.value(b)))
            j=self.masked(self.shr(u,i+2),6)
            bits.append(self.op("int.shr.checked",self.value(mask[i]),j))
        flip=self.masked(self.xor(bits[0],self.xor(bits[1],bits[2])),1)
        def same(i):return self.op("compare.eq","row",self.value(i),kind="bool")
        def either(u,v):return self.op("bool.or",u,v,kind="bool")
        live=either(either(same(0),same(8)),either(same(9),self.less(self.value(13),"row")))
        delta=self.which(live,flip,self.value(0))
        update=self.add("col",self.xor(self.sub("q","col"),delta))
        return self.finish(self.decision("sign",update))
def program():
    src="hia-asm.v1 hepta.hia.program.v8 av_cross_32\nexports(fast,slow,boundary,q12)\n"
    for name,words in [("fast",(0,1)),("slow",(5,6)),("boundary",(2,3,4))]:
        src+=Code(name,len(words)).affine(words)
    return (src+Code("q12",6).score()).encode("ascii")
def build(tools,hepta,output,emit):
    s=program()
    path=P/"history_av_cross_32.hepta"
    if emit:path.open("xb").write(s)
    need(path.read_bytes()==s)
    sys.path.insert(0,str(tools.resolve()))
    from hcsn.leased_stem_20261230 import hia_kernel as k
    need(sha(Path(k.__file__).read_bytes())=="1401a4eec111d49e335221090e362cff11a616df32ffe3b7f948d4d9d36650ad")
    asm,native,_=k._compiler(hepta)
    model=asm.assemble_program(s.decode(),source_name=path.name)
    need(not output.exists() and not output.is_symlink())
    result=native.build_program_machine(model.as_dict(),output.resolve())
    need(result["ok"] and result["artifact_sha256"]==sha(output.read_bytes()))
    out={k:result[k]for k in ["target","schema","artifact_bytes","artifact_sha256","machine_text_bytes","machine_text_sha256","implementation_sha256"]}
    out.update(source=sha(s),fields=sha(blob),builder=sha(Path(__file__).read_bytes()))
    return out
if __name__=="__main__":
    tools,root,lib,out=map(Path,sys.argv[1:5])
    clock.emit(out,build(tools,root,lib,"--emit" in sys.argv[5:]))
