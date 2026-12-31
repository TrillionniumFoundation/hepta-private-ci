"""Lower a fixed 49-fractional-bit transition table to a pure integer HIA program."""
import argparse,ctypes as ct,hashlib,runpy,sys,json
from pathlib import Path
HERE=Path(__file__).resolve().parent

def need(x):
    if not x:raise ValueError("fixed point kernel")

def sha(b):return hashlib.sha256(b).hexdigest()
def read(f,h):
    need(f.is_file() and not f.is_symlink())
    b=f.read_bytes()
    need(sha(b)==h)
    return b

core=HERE/"history_av_clock_int.py"
read(core,"f034829c24f71334e7f11fe43eb9655b5220af916d2662ed742da80c8795d1f9")
ref=runpy.run_path(str(core))
clock=ref["clock"]
receipt=json.loads(read(HERE/"history_av_clock_int.json","37f50051f723e4a3d90832f26d0cf302a770f8b55b616e5bbeebb3c1cf8ff5d2"))
P=receipt["chosen"]
need(P==49)
CAP=1<<P
D=CAP//2
BLOB=bytes.fromhex(receipt["weights_hex"])
need(BLOB==ref["blob"](P) and sha(BLOB)==receipt["weights_sha256"])
W=ref["unblob"](BLOB,P)
ENTRY={"fast":2,"slow":2,"boundary":3,"q12":6}

class Code:
    def __init__(self,name,n):
        args=",".join("v%d:u64"%k for k in range(n))
        self.text=["fn "+name+"("+args+") -> (u64) effects(read,write,trap) entry(b0)",
                   "block b0("+args+")"]
        self.count=n
        self.literals={}

    def op(self,op,*args,kind="u64",extra=""):
        out="v%d"%self.count
        self.count+=1
        self.text.append("  %s:%s = %s(%s)%s"%(out,kind,op,",".join(args),extra))
        return out

    def value(self,x):
        if x not in self.literals:self.literals[x]=self.op("const",extra=' {"value":%d}'%x)
        return self.literals[x]

    def add(self,x,y):return self.op("int.add.checked",x,y)
    def sub(self,x,y):return self.op("int.sub.checked",x,y)
    def shr(self,x,k):return self.op("int.shr.checked",x,self.value(k))
    def shl(self,x,k):return self.op("int.shl.checked",x,self.value(k))
    def less(self,x,y):return self.op("compare.lt",x,y,kind="bool")
    def which(self,c,x,y):return self.op("select",c,x,y)
    def masked(self,x,k):return self.op("bit.and",x,self.value((1<<k)-1))

    def checked(self,i,lim=CAP):
        upper=self.value(lim)
        return self.sub(upper,self.sub(upper,"v%d"%i))

    def rounded(self,quotient,lo,k):
        v=self.add(self.masked(lo,k),self.value((1<<(k-1))-1))
        v=self.add(v,self.masked(quotient,1))
        return self.add(quotient,self.shr(v,k))

    def weight(self,s,j):
        a,b,c=[self.value(row[j]) for row in W]
        return self.which(self.less(s,self.value(1)),a,
                          self.which(self.less(s,self.value(2)),b,c))

    def pair(self,x,y):
        return (self.op("call",x,y,extra=' {"function":"multiply_high"}'),self.op("int.mul.wrap",x,y))

    def affine(self,cols):
        s=self.checked(0,2)
        hi,lo=self.pair(self.checked(1),self.weight(s,cols[0]))
        if len(cols)==3:
            u,v=self.pair(self.checked(2),self.weight(s,cols[1]))
            combined=self.op("int.add.wrap",lo,v)
            carry=self.which(self.less(combined,lo),self.value(1),self.value(0))
            hi,lo=self.add(self.add(hi,u),carry),combined
        quotient=self.add(self.shl(hi,64-P),self.shr(lo,P))
        quotient=self.add(quotient,self.weight(s,cols[-1]))
        return self.finish(self.rounded(quotient,lo,P))

    def score(self):
        def weighted(j):
            a=self.shl(self.checked(j),3)
            b=self.op("int.mul.checked",self.checked(j+2),self.value(6))
            c=self.op("int.mul.checked",self.checked(j+4),self.value(3))
            return self.add(self.add(a,b),c)
        left=weighted(0)
        right=weighted(1)
        neg=self.less(right,left)
        mag=self.sub(self.which(neg,left,right),self.which(neg,right,left))
        z=self.rounded(self.shr(mag,P-11),mag,P-11)
        bound=self.value(16384)
        n=self.which(self.less(z,bound),z,bound)
        return self.finish(self.which(neg,self.sub(bound,n),self.add(bound,n)))

    def finish(self,out):return "\n".join(self.text+["  ret("+out+")","end"])+"\n"

def program(terminal):
    text=read(terminal,ref["event"]["PROGRAM"]).decode("ascii")
    a=text.index("fn multiply_high(")
    helper=text[a:text.index("\nend\n",a)+5]
    src="hia-asm.v1 hepta.hia.program.v8 av_clock_integer\nexports("+",".join(ENTRY)+")\n"
    src+=helper
    for name,cols in [("fast",(0,1)),("slow",(5,6)),("boundary",(2,3,4))]:
        src+=Code(name,ENTRY[name]).affine(cols)
    src+=Code("q12",6).score()
    return src.encode("ascii")

def compile_kernel(tools,hepta,terminal,dest,emit):
    source=program(terminal)
    file=HERE/"history_av_clock_integer.hepta"
    if emit:file.open("xb").write(source)
    need(file.read_bytes()==source)
    sys.path.insert(0,str(tools.resolve()))
    from hcsn.leased_stem_20261230 import hia_kernel as k
    read(Path(k.__file__),"1401a4eec111d49e335221090e362cff11a616df32ffe3b7f948d4d9d36650ad")
    asm,native,_=k._compiler(hepta)
    prog=asm.assemble_program(source.decode("ascii"),source_name=file.name)
    need(not dest.exists() and not dest.is_symlink())
    built=native.build_program_machine(prog.as_dict(),dest.resolve())
    need(built["ok"] and sha(dest.read_bytes())==built["artifact_sha256"])
    info={k:built[k] for k in ("schema","target","implementation_sha256","artifact_bytes","artifact_sha256",
                                "machine_text_bytes","machine_text_sha256")}
    info.update(program=sha(source),weights=sha(BLOB))
    return info

def load_kernel(dest,info):
    read(dest,info["artifact_sha256"])
    read(HERE/"history_av_clock_integer.hepta",info["program"])
    need(info["weights"]==sha(BLOB))
    m=ct.CDLL(str(dest.resolve()))
    for k,v in ENTRY.items():
        f=getattr(m,k)
        f.argtypes=[ct.c_uint64]*v
        f.restype=ct.c_uint64
    return m

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("tools","hepta","terminal","lib","output"):
        p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--emit",action="store_true")
    a=p.parse_args()
    clock.emit(a.output,compile_kernel(a.tools,a.hepta,a.terminal,a.lib,a.emit))
