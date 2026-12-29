"""Generate and build a fixed seven-way online routing update in HIA v8."""
import json
from pathlib import Path
from struct import pack,unpack
import sys

from fp_bootstrap import check,digest,pinned
from fp_compile import emit
from fp_unroll import helper,IMAGE

PLAN = "cd16b41e362384342a46183fcf8e2118d94e8d5b"
CAP = 16384
N = 7
LOW = 2.**-500
STEP = 1/64
BOOT = "56fd8c011dd5942efe86724ac35c0bec7978935f2799f7e5b4fb538b79fa3f8b"


def word(x):
    return unpack("<Q",pack("<d",x))[0]


class Block:
    def __init__(self,lines,key,args):
        self.l = lines
        self.key = key
        self.args = []
        for x in args.split():
            t = {"src":"readbuf","dst":"mutbuf","work":"mutbuf"}.get(x,"u64")
            self.args.append(self.v(x)+":"+t)
        self.l.append("block "+key+"("+",".join(self.args)+")")

    def v(self,x):
        return self.key+"_"+str(x)

    def op(self,name,code,*xs,t="u64",meta=""):
        rhs = code+"("+",".join(map(self.v,xs))+")"
        self.l.append("  "+self.v(name)+":"+t+" = "+rhs+(" "+meta if meta else ""))
        return name

    def const(self,name,num,t="u64"):
        return self.op(name,"const",t=t,meta='{"value":'+str(num)+'}')

    def offset(self,name,base,i):
        return self.op(name,"int.add.wrap",base,self.const("off"+name,i))

    def test(self,name,code,*xs):
        return self.op(name,code,*xs,t="bool")

    def read(self,name,pos):
        return self.op(name,"call","src",pos,meta='{"function":"fp64_read"}')

    def ref(self,desc):
        k,*a = desc.split()
        return k+"("+",".join(map(self.v,a))+")"

    def branch(self,yes,t,f):
        self.l.append("  branch "+self.v(yes)+" "+self.ref(t)+" "+self.ref(f))


def program():
    out = ["hia-asm.v1 hepta.hia.program.v8 selfhost_elf"]
    b = Block(out,"start","src dst work")
    out.insert(1,"fn f0("+",".join(b.args)+") -> (u32) effects(read,write,trap) entry(start)")
    for x in ("src","dst"):
        b.op(x+"n","buffer.len",x,t="usize")
        b.op(x+"size","int.cast",x+"n",meta='{"mode":"wrap"}')
    b.test("ok","compare.ge","srcsize",b.const("header",8))
    b.branch("ok","shape src dst srcsize dstsize","sizeerror")
    for key,val in (("sizeerror",1),("bad",2),("done",0)):
        b = Block(out,key,"")
        b.const("status",val,"u32")
        out.append("  ret("+b.v("status")+")")
    b = Block(out,"shape","src dst ins outs")
    b.const("z",0)
    b.read("n","z")
    b.test("lo","compare.gt","n","z")
    b.test("hi","compare.le","n",b.const("cap",CAP))
    b.test("valid","bool.and","lo","hi")
    b.branch("valid","length src dst ins outs n z","sizeerror")
    b = Block(out,"length","src dst ins outs n z")
    b.op("bytes","int.mul.wrap","n",b.const("stride",64))
    b.offset("total","bytes",8)
    b.op("need","int.mul.wrap","n",b.const("item",8))
    b.test("exact","compare.eq","ins","total")
    b.test("room","compare.ge","outs","need")
    b.test("ok","bool.and","exact","room")
    b.branch("ok","checkrow src dst n z","sizeerror")
    # Complete validation precedes the first write.
    b = Block(out,"checkrow","src dst n i")
    b.op("base","int.mul.wrap","i",b.const("stride",64))
    b.read("flag",b.offset("flagpos","base",8))
    b.test("known","compare.le","flag",b.const("one",1))
    b.test("reset","compare.eq","flag","one")
    b.test("later","compare.gt","i",b.const("zero",0))
    b.test("legal","bool.or","later","reset")
    ok = b.test("flags","bool.and","legal","known")
    b.const("lower",word(LOW))
    b.const("upper",word(1.))
    for i in map(str,range(N)):
        q = b.read("p"+i,b.offset("at"+i,"base",16+8*int(i)))
        lo = b.test("lo"+i,"compare.ge",q,"lower")
        hi = b.test("hi"+i,"compare.le",q,"upper")
        ok = b.test("valid"+i,"bool.and",ok,b.test("range"+i,"bool.and",lo,hi))
    b.branch(ok,"advance src dst n i","bad")
    b = Block(out,"advance","src dst n i")
    b.offset("next","i",1)
    b.test("more","compare.lt","next","n")
    b.const("z",0)
    b.const("uniform",word(1/N))
    b.branch("more","checkrow src dst n next","step src dst n z"+" uniform"*N)
    b = Block(out,"step","src dst n i"+"".join(" w"+str(i) for i in range(N)))
    b.op("base","int.mul.wrap","i",b.const("stride",64))
    b.read("flag",b.offset("flagpos","base",8))
    b.test("reset","compare.eq","flag",b.const("one",1))
    b.const("uniform",word(1/N))
    b.const("remain",word(1-STEP))
    b.const("inject",word(STEP/N))
    total = None
    for i in map(str,range(N)):
        v = b.op("weight"+i,"select","reset","uniform","w"+i)
        p = b.read("p"+i,b.offset("at"+i,"base",16+8*int(i)))
        mass = b.op("mass"+i,"fp64.mul",v,p)
        total = mass if total is None else b.op("sum"+i,"fp64.add",total,mass)
    b.op("index","int.mul.wrap","i",b.const("width",8))
    b.op("write","call","dst","index",total,meta='{"function":"fp64_put"}')
    weights = []
    for i in map(str,range(N)):
        a = b.op("keep"+i,"fp64.mul","remain","mass"+i)
        j = b.op("ratio"+i,"fp64.div",a,total)
        weights.append(b.op("new"+i,"fp64.add",j,"inject"))
    b.offset("next","i",1)
    b.test("more","compare.lt","next","n")
    b.branch("more","step src dst n next "+" ".join(weights),"done")
    out.append("end")
    return ("\n".join(out)+"\n"+helper("fp64_read")+helper("fp64_put")).encode()


def build(tool,seed,compiler,proof,out):
    pinned(tool,seed)
    check(digest(proof)==IMAGE and digest(compiler)==BOOT,"prior")
    original = json.loads(proof.read_bytes())
    check(original["compiler"]["images"]==[BOOT]*3,"compiler")
    sys.path.insert(0,str(tool))
    src = program()
    out.mkdir(mode=0o700)
    a,b = [emit(compiler,src,out/("route"+str(i))) for i in (0,1)]
    check(a==b and a["linker"]==original["programs"]["sequence"]["linker"] and
          a["instructions"]=={"mulsd":14,"addsd":13,"divsd":7},"rebuild")
    pinned(tool,seed)
    manifest = dict(plan=PLAN,image=a,compiler=BOOT,source=digest(Path(__file__)),
                    prior=IMAGE,production=False,settlement=False)
    (out/"prefix_image.json").write_text(json.dumps(manifest,sort_keys=True)+"\n")


if __name__=="__main__":
    build(*(Path(p).resolve() for p in sys.argv[1:]))
