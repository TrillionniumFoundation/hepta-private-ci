"""Post-seal experiment. Add a first-order predecessor field to the frozen HIA stream."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from native import *
from asm import Emit
from cells import load

def patch():
    s=program()
    need(sha(s.encode())=='eebb4c17bd484798f7c98e4bcd10c8194da08868444195266b7a38c010880a1a')
    need(s.count(" = const 560\n")==2)
    s=s.replace(" = const 560\n"," = const 576\n")
    h=Emit();h.i=1000;h.lines=[]
    add,sub,mul,lt,sel=h.add,h.sub,h.mul,h.lt,h.sel
    def shl(a,b):return h.op("int.shl.checked",a,b)
    def pred(d,k,dest):
        ix=add(mul(sub(k,1),6),sub(dest,1))
        second=lt(20,ix)
        offset=sel(second,568,560)
        bits=mul(sub(ix,sel(second,21,0)),3)
        word=h.load(d,offset)
        old=h.mask(h.shr(word,bits),7)
        return offset,bits,word,old
    h.fn("remember","d:mutbuf,k:u64,y:u64")
    valid=h.AND(lt("k",8),lt(0,"y"))
    h.line("  branch "+valid+" keep(d,k,y) ignore()")
    h.line("block keep(d3:mutbuf,k3:u64,y3:u64)")
    prev=h.call("current","d3","k3")
    offset,bits,word,old=pred("d3","k3","y3")
    fresh=add(sub(word,shl(old,bits)),shl(prev,bits))
    h.write("d3",offset,fresh)
    h.ret(0)
    h.line("block ignore()");h.ret(0);h.end()
    remember="\n".join(h.lines)+"\n"
    marker='fn push('
    need(s.count(marker)==1)
    s=s.replace(marker,remember+marker)
    h.lines=[];h.call("remember","d1","k1","x1")
    marker="block apply(w1:readbuf,d1:mutbuf,k1:u64,x1:u64)\n"
    need(s.count(marker)==1)
    s=s.replace(marker,marker+"\n".join(h.lines)+"\n")
    h.lines=[]
    _,_,_,record=pred("de","ue","ve")
    h.ret(sel(lt(0,"v574"),"v574",record))
    marker="  ret(v574)"
    need(s.count(marker)==1)
    return s.replace(marker,"\n".join(h.lines))

class Augmented:
    def __init__(self,folder,w):
        # Use after the pinned Driver has loaded the checked local compiler.
        from hepta import hia_agent_assembly as asm,hia_program_native as native
        s=patch()
        core=asm.assemble_program(s)
        obj=native.emit_program_machine(core,foreign_buffer_exports=(("story",1<<20),))
        output=Path(folder)/"auxiliary.so"
        native.compile_program_machine(obj,program=core,output=output,linker="ld")
        self.id=dict(source=sha(s.encode()),core=core.sha256,elf=sha(output.read_bytes()),
                     obj=sha(obj.object_bytes),bytes=len(obj.object_bytes))
        self.lib=ct.CDLL(str(output))
        self.fn=self.lib.story
        self.fn.argtypes=[ct.c_void_p,ct.c_size_t]*3
        self.fn.restype=ct.c_uint64
        self.w=w
    def run(self,events):
        cmd=pack(events)
        buf=ct.create_string_buffer(576+len(cmd))
        need(self.fn(self.w,len(self.w),cmd,len(cmd),buf,len(buf))==0)
        return buf.raw[:576],list(struct.unpack_from("<"+"Q"*len(events),buf.raw,576))

def example(driver,extra):
    from grammar import parse
    rooms='hall kitchen salon cafe attic garage'.split()
    def build(x):
        lines=['Ben went to the '+s+'.' for s in rooms]+[
            'Ada moved to the '+rooms[x-1]+'.','Ada got the book.','Ada moved to the garage.']
        lines+=['Ada moved to the '+rooms[3-i%2]+'.' for i in range(24)]
        lines.append('Where was the book before the garage?')
        e,labels,_=parse(lines)
        need(len(e)==len(lines) and e[6]==(1,2,x) and e[-1]==(4,5,6))
        return e
    c,d=build(2),build(3)
    a0,y0=driver.hia.run(c)
    b0,z0=driver.hia.run(d)
    a1,y1=extra.run(c)
    b1,z1=extra.run(d)
    need(a0==b0==a1[:560]==b1[:560] and a1!=b1)
    need(y0[-1]==z0[-1]==0 and y1[-1]==2 and z1[-1]==3)
    for e,x in ((c,2),(d,3)):
        need(driver.run("attention",pack(e))[1][-1]==x)
        need(driver.run("dictionary",pack(e))[1][-1]==x)
    return dict(state=sha(a0),left=sha(a1),right=sha(b1),commands=len(c),
                before=[y0[-1],z0[-1]],after=[y1[-1],z1[-1]])

if __name__=="__main__":
    from driver import Driver
    w=load()
    with tempfile.TemporaryDirectory(dir=TEMP) as path:
        driver=Driver(w,path)
        extra=Augmented(path,w)
        print(example(driver,extra))
