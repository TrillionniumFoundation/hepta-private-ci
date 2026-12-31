"""Two bits of live payload. The optional undo buffer is accounted separately."""
from hashlib import sha256
from pathlib import Path
import ctypes as C
import sys,struct
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'async_memory'))
from async_bound import D,LINES,Q,need

def bits(x):return struct.unpack('<q',struct.pack('<d',x))[0]
BANDS=tuple(bits(float.fromhex(x))for x in ('0x1.700ad3d7ace76p-1','0x1.91dee5d01e10cp-1','0x1.253b9642b9055p-1'))
def source(mode):
    name=mode
    need(mode in ('patchstep','patchundo','patchtri'),'entry')
    s=['hia-asm.v2 hepta.hia.program.v9 '+name,
       f'fn {name}(a:readbuf,o:mutbuf) -> (u32) effects(read,write,trap) entry(start)','block start(*)']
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
    # No initial-state callback. One post-update observation per HCSN transition.
    ok=both(ok,ge(mul(x[0],100),54*Q))
    q=read(D)
    valid=both(ok,both(ge(q,0),ge(3,q)))
    code=choose(valid,q,0)
    one,zero=[ge(dot(w,x),0)for w in LINES]
    pulse=either(one,zero)
    hi=div(code,2)
    lo=sub(code,mul(hi,2))
    if mode=='patchtri':
        # Three live codes after warm-up. A63 distinguishes 00 vs 01.
        valid=both(valid,ge(code,1))
        cut,at0,at1=BANDS
        oldhigh=ge(raw,choose(one,at1,at0))
        high=ge(raw,cut)
        merged=ge(1,code)
        priorlow=choose(merged,choose(oldhigh,0,1),lo)
        y=add(mul(priorlow,2),choose(one,1,0))
        payload=choose(ge(y,1),y,choose(high,1,2))
        out=choose(pulse,payload,code)
        reply=choose(both(ge(1,out),high),0,out)
        write(1,choose(valid,reply,-1))
    elif mode=='patchstep': 
        out=choose(pulse,add(mul(lo,2),choose(one,1,0)),code)
        log=choose(pulse,hi,0)
        write(1,choose(valid,log,-1))
    else:
        log=read(D+1)
        valid=both(valid,both(ge(log,0),ge(choose(pulse,1,0),log)))
        previous=add(hi,mul(choose(valid,log,0),2))
        # Pulse low bit must match. The log bit itself cannot be authenticated here.
        expected=choose(one,1,choose(zero,0,lo))
        valid=both(valid,both(ge(lo,expected),ge(expected,lo)))
        out=choose(pulse,previous,code)
    write(0,choose(valid,out,-1))
    s.extend(['  ret('+val(0,'u32')+')','end'])
    return name,'\n'.join(s)+'\n'
def build(tmp,mode='patchstep'):
    undo=mode=='patchundo'
    from hepta import hia_agent_assembly as asm,hia_program_native as native
    name,text=source(mode)
    obj=asm.assemble_program(text)
    code=native.emit_program_machine(obj,foreign_buffer_exports=((name,4096),))
    path=Path(tmp)/(name+'.so')
    native.compile_program_machine(code,program=obj,output=path,linker='ld')
    fun=getattr(C.CDLL(str(path.resolve())),name)
    fun.argtypes=[C.c_void_p,C.c_size_t]*2;fun.restype=C.c_uint64
    pin=struct.Struct('<5d'+('qq' if undo else 'q'))
    pout=struct.Struct('<q'if undo else '<qq')
    stats=dict(source=sha256(text.encode()).hexdigest(),compiler=code.implementation_sha256,
               core=obj.sha256,object=code.sha256,elf=sha256(path.read_bytes()).hexdigest(),
               lines=len(text.splitlines()),calls=0)
    def call(x,*args):
        need(len(x)==D,'ABI arity')
        src=pin.pack(*x,*args);dest=C.create_string_buffer(pout.size)
        need(fun(src,len(src),dest,len(dest))==0,'HIA ABI')
        stats['calls']+=1
        got=pout.unpack(dest.raw)
        return got[0] if undo else got
    return call,stats
if __name__=='__main__':
    name,text=source(sys.argv[1])
    need(sys.argv[1]==name,'entry')
    print(text,end='')
