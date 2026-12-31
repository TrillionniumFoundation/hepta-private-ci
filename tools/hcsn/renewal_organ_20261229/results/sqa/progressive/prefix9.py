"""Nine persistent bits. One transition is a single native HIA v9 call."""
import ctypes as C,re,struct,subprocess,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from slot_clock import need,sha
import slotstep
def source(regen):
    L=['hia-asm.v2 hepta.hia.program.v9 prefix9',
       'fn prefix9(a:readbuf,o:mutbuf) -> (u32) effects(read,write,trap) entry(begin)',
       'block begin(*)']
    nums={}
    def var(t,rhs):
        name='p'+str(len(L));L.append(f'  {name}:{t} = {rhs}')
        return name
    def val(x):
        if isinstance(x,str):return x
        if x not in nums:nums[x]=var('i64',f'const {x}')
        return nums[x]
    def cast(x,t):return var(t,'int.cast('+x+') {"mode":"wrap"}')
    def op(fn,x,y):return var('i64',f'int.{fn}.checked({val(x)},{val(y)})')
    def add(x,y):return op('add',x,y)
    def sub(x,y):return op('sub',x,y)
    def mul(x,y):return op('mul',x,y)
    def div(x,y):return op('div',x,y)
    def mod(x,y):return sub(x,mul(div(x,y),y))
    def cmp(f,x,y):return var('bool',f'compare.{f}({val(x)},{val(y)})')
    def ge(x,y):return cmp('ge',x,y)
    def eq(x,y):return cmp('eq',x,y)
    def both(a,b):return var('bool',f'bool.and({a},{b})')
    def pick(p,a,b):return var('i64',f'select({p},{val(a)},{val(b)})')
    def pos(i):return var('usize',f'const {8*i}')
    row,m,s,*tail=[var('u64',f'buffer.load.u64.le(a,{pos(i)})')for i in range(9)]
    x=cast(m,'i64');fits=both(ge(x,0),ge(511,x))
    m=pick(fits,x,0)
    # The upper half indexes complete words, the lower half contains compact and tagged states.
    full=ge(m,256);mode=pick(ge(m,pick(eq(cast(row,'i64'),1),4,2)),1,0)
    h=mod(m,256)
    i=mod(add(div(h,2),7),16);j=mod(add(div(h,32),4),8);e=mod(h,2)
    special=both(eq(i,7),eq(j,4))
    b=pick(special,sub(63,e),add(mul(i,8),pick(ge(i,8),7,0)))
    a=add(mul(j,17),pick(eq(j,1),0,1))
    for cut,v in ((4,1),(5,2),(6,3)):a=add(a,pick(ge(j,cut),v,0))
    a=pick(special,69,add(a,e))
    X=pick(full,b,pick(eq(mode,1),add(1,div(m,128)),m))
    Y=pick(full,a,pick(eq(mode,1),mod(m,128),0))
    args=[row,*[cast(v,'u64')for v in(mode,X,Y)],s,*tail]
    offsets={};out={};alias={}
    for line in slotstep.source(regen).splitlines()[3:-2]:
        name,rhs=line.strip().split(' = ')
        if name=='_':
            u=re.fullmatch(r'buffer.store.u64.le\(o,(\w+),(\w+)\)',rhs)
            need(u,'store')
            out[offsets[u[1]]]=cast(u[2],'i64');continue
        z,t=name.split(':')
        if t=='usize':
            byte=int(rhs.split()[1]);need(byte%8==0,'layout')
            offsets[z]=byte//8
        elif t=='u32':need(rhs=='const 0','return code')
        elif rhs.startswith('buffer.load'):
            u=re.fullmatch(r'buffer.load.u64.le\(a,(\w+)\)',rhs);need(u,'load')
            alias[z]=args[offsets[u[1]]]
        else:L.append('  '+name+' = '+re.sub(r'\bs\d+\b',lambda m:alias.get(m[0],m[0]),rhs))
    need(sorted(out)==list(range(6)),'arity')
    x,y,v,k,h,status=[out[i]for i in range(6)]
    target=cast(tail[-2],'i64')
    good=both(fits,eq(status,0))
    encoded=pick(eq(target,0),x,pick(eq(k,8),add(h,256),add(mul(sub(x,1),128),y)))
    for i,z in enumerate([pick(good,z,0)for z in(encoded,v,k,h)]+[pick(good,0,1)]):
        off=pos(i);u=cast(z,'u64')
        L.append(f'  _ = buffer.store.u64.le(o,{off},{u})')
    code=var('u32','const 0');L+=['  ret('+code+')','end']
    return '\n'.join(L)+'\n'

class Prefix9:
    def __init__(self,deps,regen,td):
        sys.path.insert(0,str(Path(deps).resolve()))
        from hepta import hia_agent_assembly as asm,hia_program_native as hia
        src=source(regen);obj=asm.assemble_program(src)
        code=hia.emit_program_machine(obj,foreign_buffer_exports=(('prefix9',4096),))
        need(code.implementation_sha256=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991','compiler')
        a,b=[Path(td)/('nine'+s+'.so')for s in 'ab']
        for dest in (a,b):hia.compile_program_machine(code,program=obj,output=dest,linker='ld')
        need(a.read_bytes()==b.read_bytes(),'relink')
        f=C.CDLL(str(a.resolve())).prefix9
        f.argtypes=[C.c_void_p,C.c_size_t]*2;f.restype=C.c_uint64
        ri=struct.Struct('<9q');ro=struct.Struct('<5q')
        def run(*args):
            x=ri.pack(*args);y=C.create_string_buffer(ro.size)
            need(f(x,len(x),y,ro.size)==0,'kernel')
            return ro.unpack(y.raw)
        self.raw=run
        self.build=dict(compiler=code.implementation_sha256,core=obj.sha256,source=sha(src.encode()),
                       object=code.sha256,elf=sha(a.read_bytes()),elf_bytes=a.stat().st_size,
                       instructions=src.count(' = '),linker=subprocess.check_output(['ld','--version'],text=True).splitlines()[0])
    def call(self,row,m,s,noise,target,write):
        *out,err=self.raw(row,m,s,*noise,target,write)
        need(not err,'prefix refused')
        return tuple(out)
    def migrate(self,row,m,target):return self.call(row,m,0,(0,0,0,0),target,0)
    def update(self,row,m,s,noise=(0,0,0,0),target=1):return self.call(row,m,s,noise,target,1)
if __name__=='__main__':print(source(sys.argv[1]),end='')
