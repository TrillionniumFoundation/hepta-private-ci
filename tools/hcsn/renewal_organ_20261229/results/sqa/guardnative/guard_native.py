"""HIA v9 exact finite decision tests for one signed four-unit edit."""
from pathlib import Path
from hashlib import sha256
import ctypes as C,sys,struct,subprocess,json
COMPILER='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991'
NAMES=('ask','cell','measure','scope','answer','replay','wide','what','owner','unit','eq','use','anchor','valid','pair')
FUNCS=('sortgate','signgate','anchors','edgegate')
NR,NC=30,10
def need(x,m):
    if not x:raise ValueError(m)
def sha(b):return sha256(b).hexdigest()
def program(name):
    L=['hia-asm.v2 hepta.hia.program.v9 '+name,
       f'fn {name}(a:readbuf,o:mutbuf) -> (u32) effects(read,write,trap) entry(begin)','block begin(*)']
    const={}
    def emit(expr,t='i64'):
        v='q'+str(len(L))
        L.append(f'  {v}:{t} = {expr}')
        return v
    def val(v,t='i64'):
        if type(v)is str:return v
        if (v,t)not in const:const[v,t]=emit('const '+str(int(v)),t)
        return const[v,t]
    def op(f,a,b):return emit(f'int.{f}.checked({val(a)},{val(b)})')
    def add(a,b):return op('add',a,b)
    def sub(a,b):return op('sub',a,b)
    def mul(a,b):return op('mul',a,b)
    def div(a,b):return op('div',a,b)
    def mod(a,b):return sub(a,mul(div(a,b),b))
    def comp(f,a,b):return emit(f'compare.{f}({val(a)},{val(b)})','bool')
    def gt(a,b):return comp('gt',a,b)
    def ge(a,b):return comp('ge',a,b)
    def eq(a,b):return comp('eq',a,b)
    def bit(f,a,b):return emit(f'bool.{f}({a},{b})','bool')
    def both(a,*xs):
        for b in xs:a=bit('and',a,b)
        return a
    def anyof(a,*xs):
        for b in xs:a=bit('or',a,b)
        return a
    def pick(c,a,b):return emit(f'select({c},{val(a)},{val(b)})')
    def num(c):return pick(c,1,0)
    def yes(a):return gt(a,0)
    def no(c):return eq(num(c),0)
    def mux(c,a,b):return yes(pick(c,num(a),num(b)))
    def cast(a,t):return emit('int.cast('+a+') {"mode":"wrap"}',t)
    def load(i):return cast(emit('buffer.load.u64.le(a,'+val(8*i,'usize')+')','u64'),'i64')
    def save(i,x):
        a=cast(x,'u64');off=val(i*8,'usize')
        L.append(f'  _ = buffer.store.u64.le(o,{off},{a})')
    def read(bounds):
        args=[load(i)for i in range(len(bounds))]
        ok=both(*(both(ge(x,l),ge(h,x))for x,(l,h) in zip(args,bounds,strict=True)))
        return len(args),ok,[pick(ok,x,0)for x in args]
    def total(xs):
        z=0
        for x in xs:z=add(z,x)
        return z
    def pack(bits):return total(pick(x,1<<i,0)for i,x in enumerate(bits))
    def best(values,n):
        top=0;v=values[0]
        for i,x in list(enumerate(values))[1:]:
            change=both(gt(n,i),gt(x,v))
            top=pick(change,i,top);v=pick(change,x,v)
        return top

    def band(a,b):return emit(f'bit.and({val(a)},{val(b)})')
    def bor(a,b):return emit(f'bit.or({val(a)},{val(b)})')
    def inv(a):return sub(4095,a)
    def union(vec):
        z=0
        for x in vec:z=bor(z,x)
        return z
    A=(0,4095);P=(-(1<<28),1<<28);B=(0,1)
    if name=='sortgate':
        count,ok,data=read([(1,10)]+[P,A,A]*10)
        n=data[0];v=data[1::3]
        b=best(v,n)
        def take(field):return total(pick(eq(b,i),x,0)for i,x in enumerate(field))
        peak=take(v)
        active=[both(gt(n,i),ge(add(z,pick(gt(b,i),4,3)),peak))for i,z in enumerate(v)]
        out=[b]
        for p in (data[2::3],data[3::3]):
            bestp=take(p)
            minus=band(bestp,union(pick(c,inv(x),0)for x,c in zip(p,active)))
            plus=band(inv(bestp),union(pick(c,x,0)for x,c in zip(p,active)))
            out.extend([minus,plus])
    elif name=='signgate':
        count,ok,data=read([P,A,B]*12)
        plus=[];minus=[]
        for x,m,e in zip(data[::3],data[1::3],data[2::3]):
            plus.append(pick(both(yes(e),ge(x,-3),ge(0,x)),m,0))
            minus.append(pick(both(yes(e),ge(x,1),ge(4,x)),m,0))
        out=[minus[0],plus[0],minus[1],plus[1],union(minus[2:]),union(plus[2:])]
    elif name=='anchors':
        count,ok,(s,m)=read([P,A])
        out=[pick(gt(s,4),4095,pick(yes(s),inv(m),0)),pick(yes(s),4095,pick(gt(s,-4),m,0))]
    elif name=='edgegate':
        count,ok,(mc,mj,d,first)=read([A,A,P,B])
        gap=sub(d,sub(1,first))
        def covers(zero,one):
            return pick(ge(gap,4),4095,pick(ge(gap,0),bor(inv(zero),one),
                pick(ge(gap,-4),band(one,inv(zero)),0)))
        out=[covers(mj,mc),covers(mc,mj)]
    else:raise ValueError(name)
    for k,x in enumerate(out):save(k,pick(ok,x,0))
    save(len(out),pick(ok,0,1))
    done=val(0,'u32');L+=['  ret('+done+')','end']
    return '\n'.join(L)+'\n',count,len(out)
def build(deps,td,name):
    sys.path.insert(0,str(Path(deps).resolve()))
    from hepta import hia_agent_assembly as asm,hia_program_native as hia
    src,n,m=program(name)
    obj=asm.assemble_program(src)
    code=hia.emit_program_machine(obj,foreign_buffer_exports=((name,4096),))
    need(code.implementation_sha256==COMPILER,'compiler')
    a,b=[Path(td)/(name+x+'.so')for x in 'ab']
    for dest in (a,b):hia.compile_program_machine(code,program=obj,output=dest,linker='ld')
    need(a.read_bytes()==b.read_bytes(),'relink')
    f=getattr(C.CDLL(str(a.resolve())),name)
    f.argtypes=[C.c_void_p,C.c_size_t]*2;f.restype=C.c_uint64
    ri=struct.Struct('<'+'q'*n);ro=struct.Struct('<'+'q'*(m+1))
    def run(*args):
        x=ri.pack(*args);y=C.create_string_buffer(ro.size)
        need(f(x,len(x),y,ro.size)==0,'kernel')
        return ro.unpack(y.raw)
    return run,dict(source=sha(src.encode()),core=obj.sha256,object=code.sha256,elf=sha(a.read_bytes()),
         elf_bytes=a.stat().st_size,instructions=src.count(' = '),inputs=n,outputs=m+1)
