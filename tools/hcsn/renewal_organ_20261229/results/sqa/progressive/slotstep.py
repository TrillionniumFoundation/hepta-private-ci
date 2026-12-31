"""Inline the clock and the frozen row transducers in a single v9 SSA program."""
import ctypes as C,re,struct,subprocess,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import slot_clock as core
from slot_clock import need,sha

def source(regen):
    sys.path.insert(0,str(Path(regen).resolve()))
    import row_regen_native as g
    L=['hia-asm.v2 hepta.hia.program.v9 slotstep',
       'fn slotstep(a:readbuf,o:mutbuf) -> (u32) effects(read,write,trap) entry(begin)',
       'block begin(*)']
    def var(t,expr):
        n='s'+str(len(L))
        L.append(f'  {n}:{t} = {expr}')
        return n
    def inline(raw,x,outs):
        names={};offsets={};result={}
        for ins in raw.splitlines()[3:-2]:
            lhs,rhs=ins.strip().split(' = ')
            if lhs=='_':
                m=re.fullmatch(r'buffer.store.u64.le\(o,(\w+),(\w+)\)',rhs)
                need(m,'store');i=offsets[m[1]]
                need(i not in result,'duplicate')
                result[i]=names[m[2]];continue
            name,t=lhs.split(':')
            if t=='usize':
                n=int(rhs.split()[1]);need(n%8==0,'layout')
                offsets[name]=n//8;continue
            if t=='u32':
                need(rhs=='const 0','return code')
                continue
            if rhs.startswith('buffer.load'):
                m=re.fullmatch(r'buffer.load.u64.le\(a,(\w+)\)',rhs)
                need(m and t=='u64','load')
                names[name]=x[offsets[m[1]]]
            else:
                names[name]=var(t,re.sub(r'\b[qv]\d+\b',lambda m:names[m[0]],rhs))
        need(sorted(result)==list(range(outs)),'arity')
        return [result[i]for i in range(outs)]
    zero,one,two=[var('u64',f'const {x}')for x in range(3)]
    def eq(x,y):return var('bool',f'compare.eq({x},{y})')
    def choose(c,x,y):return var('u64',f'select({c},{x},{y})')
    def test(k,a,b):return var('bool',f'bool.{k}({a},{b})')
    def offset(i):return var('usize',f'const {8*i}')
    row,mode,X,Y,b,e0,e1,e2,e3,target,write=[
        var('u64',f'buffer.load.u64.le(a,{offset(i)})')for i in range(11)]
    old=inline(core.source(),[mode,row,X,Y,zero,one],8)
    raw=inline(g.source('rowpulse'),[old[5],old[6],b,e0,e1,e2,e3],3)
    new=inline(g.source('rowregen'),raw[:2],4)
    w=eq(write,one);nop=eq(write,zero)
    for x in (b,e0,e1,e2,e3):nop=test('and',nop,eq(x,zero))
    valid=test('or',w,nop)
    # Regeneration has no direct access to the old history, errors, or input bit.
    final=inline(core.source(),[choose(w,two,mode),row,choose(w,new[0],X),choose(w,new[1],Y),
                               choose(w,old[3],zero),target],8)
    for status in (old[-1],raw[-1],new[-1],final[-1]):valid=test('and',valid,eq(status,zero))
    for i,v in enumerate([choose(valid,x,zero)for x in final[:5]]+[choose(valid,zero,one)]):
        off=offset(i)
        L.append(f'  _ = buffer.store.u64.le(o,{off},{v})')
    done=var('u32','const 0');L+=['  ret('+done+')','end']
    return '\n'.join(L)+'\n'
class Slot:
    def __init__(self,deps,regen,td):
        sys.path.insert(0,str(Path(deps).resolve()))
        from hepta import hia_agent_assembly as asm,hia_program_native as hia
        src=source(regen);obj=asm.assemble_program(src)
        code=hia.emit_program_machine(obj,foreign_buffer_exports=(('slotstep',4096),))
        need(code.implementation_sha256=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991','compiler')
        a,b=[Path(td)/('step'+s+'.so')for s in 'ab']
        for dest in (a,b):hia.compile_program_machine(code,program=obj,output=dest,linker='ld')
        need(a.read_bytes()==b.read_bytes(),'relink')
        f=C.CDLL(str(a.resolve())).slotstep
        f.argtypes=[C.c_void_p,C.c_size_t]*2;f.restype=C.c_uint64
        ri=struct.Struct('<11q');ro=struct.Struct('<6q')
        def run(*args):
            x=ri.pack(*args);y=C.create_string_buffer(ro.size)
            need(f(x,len(x),y,ro.size)==0,'kernel')
            return ro.unpack(y.raw)
        self.raw=run
        self.build=dict(compiler=code.implementation_sha256,core=obj.sha256,source=sha(src.encode()),
                        object=code.sha256,elf=sha(a.read_bytes()),elf_bytes=a.stat().st_size,
                        instructions=src.count(' = '),linker=subprocess.check_output(['ld','--version'],text=True).splitlines()[0])
    def call(self,row,state,s,noise,target,write):
        mode,x,y=state
        w=self.raw(row,mode,x,y,s,*noise,target,write)
        need(not w[-1],'slot refused')
        return (target,w[0],w[1]),w[2],w[3],w[4]
    def migrate(self,row,state,target):
        return self.call(row,state,0,(0,0,0,0),target,0)
    def update(self,row,state,s,noise=(0,0,0,0),target=1):
        return self.call(row,state,s,noise,target,1)
if __name__=='__main__':print(source(sys.argv[1]),end='')
