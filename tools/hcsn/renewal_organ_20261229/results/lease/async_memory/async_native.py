"""Generate one straight-line HIA v9 function on five binary64 bit patterns."""
import ctypes as C
from pathlib import Path
from hashlib import sha256
import struct
from async_bound import K,D,Q,N,LINES,need

def source(iq,depth=N):
    s=['hia-asm.v2 hepta.hia.program.v9 unphase',
       'fn unphase(a:readbuf,o:mutbuf) -> (u32) effects(read,write,trap) entry(start)','block start(*)']
    cache={}
    def emit(code,t='i64'):
        n='q'+str(len(s));s.append(f'  {n}:{t} = {code}')
        return n
    def val(x,t='i64'):
        if isinstance(x,str):return x
        if (x,t)not in cache:cache[x,t]=emit('const '+str(x),t)
        return cache[x,t]
    def cast(x,t):return emit('int.cast('+x+') {"mode":"wrap"}',t)
    def read(i):return cast(emit('buffer.load.u64.le(a,'+val(i*8,'usize')+')','u64'),'i64')
    def write(i,x):
        p=val(i*8,'usize');u=cast(x,'u64')
        s.append(f'  _ = buffer.store.u64.le(o,{p},{u})')
    def mul(x,y):return emit(f'int.mul.checked({val(x)},{val(y)})')
    def add(x,y):return emit(f'int.add.checked({val(x)},{val(y)})')
    def sub(x,y):return emit(f'int.sub.checked({val(x)},{val(y)})')
    def div(x,y):return emit(f'int.div.checked({val(x)},{val(y)})')
    def ge(x,y):return emit(f'compare.ge({val(x)},{val(y)})','bool')
    def both(x,y):return emit(f'bool.and({x},{y})','bool')
    def either(x,y):return emit(f'bool.or({x},{y})','bool')
    def choose(c,x,y):return x if x==y else emit(f'select({c},{val(x)},{val(y)})')
    def dot(row,x):
        v=0
        for a,b in zip(row,(*x,Q),strict=True):
            if a!=0:v=add(v,mul(a,b))
        return v
    x=[]
    for j in range(D):
        raw=read(j)
        unit=1<<52
        good=both(ge(raw,1020*unit),ge(1023*unit-1,raw))
        ok=good if not x else both(ok,good)
        safe=choose(good,raw,1022*unit)
        for r in (3,2,1):
            edge=(1023-r)*unit
            q=div(sub(safe,edge-unit),2**(52+r)//Q)
            value=q if r==3 else choose(ge(safe,edge),q,value)
        x.append(value)
    ans=cnt=0
    alive=ok
    for step in range(depth):
        live=both(alive,ge(mul(x[0],100),54*Q))
        one,zero=[ge(dot(w,x),0)for w in LINES]
        ans=add(ans,choose(both(live,one),add(cnt,1),0))
        cnt=add(cnt,choose(both(live,either(one,zero)),1,0))
        alive=both(live,ge(1,cnt))
        if step+1==depth:break
        u=[]
        for j in range(D):
            row=[choose(one,b,choose(zero,a,c)) for a,b,c in zip(*(y[j]for y in iq),strict=True)]
            z=add(dot(row,x),Q//2)
            z=div(choose(ge(z,0),z,0),Q)
            u.append(choose(ge(z,Q),Q,z))
        x=u
    write(0,choose(ok,choose(alive,-1,ans),-1))
    s.extend(['  ret('+val(0,'u32')+')','end'])
    return '\n'.join(s)+'\n'
def build(iq,tmp,depth=N):
    from hepta import hia_agent_assembly as asm,hia_program_native as native
    text=source(iq,depth)
    obj=asm.assemble_program(text)
    code=native.emit_program_machine(obj,foreign_buffer_exports=(('unphase',4096),))
    path=Path(tmp)/('unphase'+str(depth)+'.so')
    native.compile_program_machine(code,program=obj,output=path,linker='ld')
    fun=C.CDLL(str(path.resolve())).unphase
    fun.argtypes=[C.c_void_p,C.c_size_t]*2;fun.restype=C.c_uint64
    pin=struct.Struct('<'+'d'*D)
    stats=dict(source=sha256(text.encode()).hexdigest(),compiler=code.implementation_sha256,
               core=obj.sha256,object=code.sha256,elf=sha256(path.read_bytes()).hexdigest(),
               depth=depth,lines=len(text.splitlines()),calls=0)
    def call(*args):
        x=pin.pack(*args);z=C.create_string_buffer(8)
        need(fun(x,len(x),z,8)==0,'HIA ABI')
        stats['calls']+=1
        return struct.unpack('<q',z.raw)[0]
    return call,stats
def coordinates(state):
    return [float((state.boundary if j>=64 else state.ready)[0,j%64])for j in K]
