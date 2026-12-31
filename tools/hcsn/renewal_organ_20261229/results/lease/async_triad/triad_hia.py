"""Read a trit on pre-state, plus an advance on pre/post observation buffers."""
import ctypes as C
from pathlib import Path
import json,struct,sys
from hashlib import sha256
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/'async_patch'),str(HERE.parent/'async_memory')]
from patch_hia import bits,BANDS
from async_bound import LINES,Q,need
from async_native import coordinates
WEIGHTS=(107,34,14,38,53,104)

def observe(s):
    a,b=s.ready,s.boundary
    return tuple(float(x)for x in [a[0,61],a[1,51],a[1,61],b[1,61],b[0,15],a[1,33],a[0,63]])
def projection(s):
    row=observe(s)
    need(all(.125<=x<1 for x in row),'early projection range')
    return sum(v*(bits(y)-bits(.5))for v,y in zip(WEIGHTS,row[:6]))

def source(data,advance):
    name='triadvance' if advance else 'triread'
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
    def eq(x,y):return emit(f'compare.eq({val(x)},{val(y)})','bool')
    def both(x,y):return emit(f'bool.and({x},{y})','bool')
    def either(x,y):return emit(f'bool.or({x},{y})','bool')
    def select(c,x,y):return emit(f'select({c},{val(x)},{val(y)})')
    row=[read(i)for i in range(7)]
    code=read(7)
    valid=both(ge(code,1),ge(3,code))
    low=ge(data['boundary'],row[0]);z=0
    for b,v in zip(row[:6],WEIGHTS):
        safe=both(ge(b,bits(.125)),ge(bits(1.)-1,b))
        low=both(low,safe)
        z=add(z,mul(v,sub(select(safe,b,bits(.5)),bits(.5))))
    matches=[eq(z,t)for t in data['projection']]
    while len(matches)>1:
        matches=[either(a,b)for a,b in zip(matches[::2],matches[1::2])]+(matches[-1:]if len(matches)%2 else [])
    lone=both(low,matches[0])
    prev=select(eq(code,1),select(ge(row[6],BANDS[0]),0,1),
                select(eq(code,2),2,select(lone,0,3)))
    if not advance:write(0,select(valid,prev,-1))
    else:
        x=[]
        for j in range(5):
            raw=read(8+j);unit=1<<52
            good=both(ge(raw,1020*unit),ge(1023*unit-1,raw))
            valid=both(valid,good)
            safe=select(good,raw,1022*unit)
            for r in (3,2,1):
                edge=(1023-r)*unit
                q=div(sub(safe,edge-unit),2**(52+r)//Q)
                value=q if r==3 else select(ge(safe,edge),q,value)
            x.append(value)
        flag=[]
        for w in LINES:
            dot=w[-1]*Q
            for i in range(5):dot=add(dot,mul(w[i],x[i]))
            flag.append(ge(dot,0))
        one,zero=flag
        lo=sub(prev,mul(div(prev,2),2))
        ans=select(either(one,zero),add(mul(lo,2),select(one,1,0)),prev)
        new=select(eq(ans,0),select(ge(raw,BANDS[0]),1,3),ans)
        write(0,select(valid,new,-1));write(1,select(valid,ans,-1))
    s.extend(['  ret('+val(0,'u32')+')','end'])
    return name,'\n'.join(s)+'\n'
def build(data,tmp,advance):
    from hepta import hia_agent_assembly as asm,hia_program_native as native
    name,text=source(data,advance)
    obj=asm.assemble_program(text)
    code=native.emit_program_machine(obj,foreign_buffer_exports=((name,4096),))
    path=Path(tmp)/(name+'.so')
    native.compile_program_machine(code,program=obj,output=path,linker='ld')
    fun=getattr(C.CDLL(str(path.resolve())),name)
    fun.argtypes=[C.c_void_p,C.c_size_t]*2;fun.restype=C.c_uint64
    pin=struct.Struct('<7dq'+('5d'if advance else ''))
    pout=struct.Struct('<qq'if advance else '<q')
    stats=dict(source=sha256(text.encode()).hexdigest(),compiler=code.implementation_sha256,
               core=obj.sha256,object=code.sha256,elf=sha256(path.read_bytes()).hexdigest(),
               lines=len(text.splitlines()),calls=0)
    def call(pre,q,post=None):
        n=coordinates(post)if advance else []
        src=pin.pack(*observe(pre),q,*n);dest=C.create_string_buffer(pout.size)
        need(fun(src,len(src),dest,len(dest))==0,'HIA ABI')
        stats['calls']+=1
        got=pout.unpack(dest.raw)
        return got if advance else got[0]
    return call,stats
if __name__=='__main__':
    profile=json.loads((HERE/'triad_report.json').read_text())
    name,text=source(profile['weights'],sys.argv[1]=='triadvance')
    need(name==sys.argv[1] and sha256(text.encode()).hexdigest()==profile[name]['source'],'assembly')
    print(text,end='')
