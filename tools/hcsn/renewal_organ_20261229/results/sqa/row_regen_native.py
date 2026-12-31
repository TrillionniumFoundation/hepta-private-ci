"""Emit and check three physically separate HIA v9 kernels, no calls into the host."""
from pathlib import Path
from hashlib import sha256
from struct import Struct
import ctypes as C,json,subprocess,sys,tempfile,itertools
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from row_regen import MAT,inspect,encode,write,repair
COMPILER='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991'
def need(x,msg):
    if not x:raise ValueError(msg)
def sha(x):return sha256(x).hexdigest()
def source(name):
    lines=['hia-asm.v2 hepta.hia.program.v9 '+name,
       f'fn {name}(a:readbuf,o:mutbuf) -> (u32) effects(read,write,trap) entry(begin)','block begin(*)']
    const={}
    def let(expr,t='i64'):
        ident='v'+str(len(lines))
        lines.append(f'  {ident}:{t} = {expr}')
        return ident
    def val(k,t='i64'):
        if type(k)is str:return k
        if (k,t)not in const:const[k,t]=let('const '+str(k),t)
        return const[k,t]
    def op(fn,a,b):return let(f'int.{fn}.checked({val(a)},{val(b)})')
    def add(a,b):return op('add',a,b)
    def sub(a,b):return op('sub',a,b)
    def mul(a,b):return op('mul',a,b)
    def div(a,b):return op('div',a,b)
    def mod(a,b):return sub(a,mul(div(a,b),b))
    def comp(fn,a,b):return let(f'compare.{fn}({val(a)},{val(b)})','bool')
    def ge(a,b):return comp('ge',a,b)
    def eq(a,b):return comp('eq',a,b)
    def bit(fn,a,b):return let(f'bool.{fn}({a},{b})','bool')
    def both(a,*rest):
        for b in rest:a=bit('and',a,b)
        return a
    def pick(c,a,b):return let(f'select({c},{val(a)},{val(b)})')
    def bounds(x,a,b):return both(ge(x,a),ge(b,x))
    def cast(x,t):return let('int.cast('+x+') {"mode":"wrap"}',t)
    def load(i):return cast(let('buffer.load.u64.le(a,'+val(8*i,'usize')+')','u64'),'i64')
    def save(i,x):
        v=cast(x,'u64');at=val(8*i,'usize')
        lines.append(f'  _ = buffer.store.u64.le(o,{at},{v})')
    def anchor(j):
        z=add(mul(17,j),pick(eq(j,1),0,1))
        for k,c in [(4,1),(5,2),(6,3)]:z=add(z,pick(ge(j,k),c,0))
        return z
    def sp(i,j):return both(eq(i,7),eq(j,4))
    def grid(i,j,e):
        special=sp(i,j)
        B=pick(special,sub(63,e),add(mul(i,8),pick(ge(i,8),7,0)))
        A=pick(special,69,add(anchor(j),e))
        return B,A
    def encode(h):return grid(mod(add(div(h,2),7),16),mod(add(div(h,32),4),8),mod(h,2))
    def ordinal(i,j):return add(mod(add(i,9),16),mul(16,mod(add(j,4),8)))
    def clip(x):return pick(ge(x,127),127,pick(ge(x,0),x,0))
    def pulse(B,A,c,e,f):
        u,v,w,x,y=tuple(pick(c,b,a)if a!=b else a for a,b in zip(*MAT))
        z=div(add(add(mul(u,B),mul(v,A)),63),127)
        return clip(add(add(z,w),e)),clip(add(add(div(add(mul(x,A),63),127),y),f))
    def row(A,thresholds):
        j=0
        for c in thresholds:j=add(j,pick(ge(A,c),1,0))
        return j
    args=[load(k)for k in range(7 if name=='rowpulse'else 2)]
    ok=both(*(bounds(x,l,h)for x,(l,h)in zip(args,[(0,127)]*2+[(0,1)]+[(-1,1)]*4)))
    B,A=pick(ok,args[0],0),pick(ok,args[1],0)
    if name in ('rowpeek','rowpulse'):
        i=div(B,8);j=row(A,(17,35,52,69,89,109,126))
        e=pick(eq(A,69),sub(63,B),sub(A,anchor(j)))
        x,y=grid(i,j,e)
        ok=both(ok,bounds(e,0,1),eq(B,x),eq(A,y))
        if name=='rowpeek':outputs=[add(mul(ordinal(i,j),2),e)]
        else:
            s=eq(args[2],1)
            d=[pick(ok,v,0)for v in args[3:]]
            x,y=pulse(B,A,eq(args[2],0),*d[:2])
            outputs=pulse(x,y,s,*d[2:])
    elif name=='rowregen':
        j=row(A,(35,45,54,63,74,85,94))
        one=ge(1,0);zero=ge(0,1)
        u,v=pulse(0,anchor(j),one,-1,-1)
        _,cut=pulse(u,v,zero,-1,-1)
        exception=both(eq(A,67),bounds(B,56,61))
        s=pick(exception,0,pick(comp('lt',A,cut),1,0))
        z=eq(s,0);t=eq(s,1)
        i=0
        for delta in (8,4,2,1):
            k=add(i,delta)
            x,y=grid(k,j,pick(sp(k,j),1,0))
            x,y=pulse(x,y,z,-1,-1)
            lo,_=pulse(x,y,t,-1,-1)
            i=pick(ge(B,lo),k,i)
        hit=zero
        for e in (0,1):
            x,y=grid(i,j,e)
            for n in (-1,0,1):
                l,r=pulse(x,y,z,-1,n)
                h,_=pulse(x,y,z,1,n)
                bl,al=pulse(l,r,t,-1,-1)
                bh,ah=pulse(h,r,t,1,1)
                hit=bit('or',hit,both(bounds(B,bl,bh),bounds(A,al,ah)))
        ok=both(ok,hit)
        word=add(ordinal(i,j),mul(128,s))
        outputs=[*encode(word),word]
    else:raise ValueError(name)
    for k,x in enumerate(outputs):save(k,pick(ok,x,0))
    save(len(outputs),pick(ok,0,1))
    status=val(0,'u32')
    lines+=['  ret('+status+')','end']
    return '\n'.join(lines)+'\n'
def build(deps,name,td):
    sys.path.insert(0,str(Path(deps).resolve()))
    from hepta import hia_agent_assembly as asm,hia_program_native as hia
    src=source(name);obj=asm.assemble_program(src)
    code=hia.emit_program_machine(obj,foreign_buffer_exports=((name,4096),))
    need(code.implementation_sha256==COMPILER,'compiler')
    left,right=[Path(td)/(name+x+'.so')for x in 'ab']
    for dest in (left,right):hia.compile_program_machine(code,program=obj,output=dest,linker='ld')
    need(left.read_bytes()==right.read_bytes(),'relink')
    f=getattr(C.CDLL(str(left.resolve())),name)
    f.argtypes=[C.c_void_p,C.c_size_t]*2
    f.restype=C.c_uint64
    ins,outs={'rowpulse':(7,3),'rowregen':(2,4),'rowpeek':(2,2)}[name]
    ri,ro=Struct('<'+'q'*ins),Struct('<'+'q'*outs)
    def call(*x):
        buf=C.create_string_buffer(ri.pack(*x),ri.size);out=C.create_string_buffer(ro.size)
        need(f(buf,ri.size,out,ro.size)==0,'native call')
        return ro.unpack(out.raw)
    return call,dict(core=obj.sha256,source=sha(src.encode()),object=code.sha256,
        elf=sha(left.read_bytes()),elf_bytes=left.stat().st_size,instructions=src.count(' = '))
def replay(deps):
    with tempfile.TemporaryDirectory(dir=HERE) as td:
        builds={};api={}
        for name in ('rowpulse','rowregen','rowpeek'):
            api[name],builds[name]=build(deps,name,td)
        pulse,regen,peek=api.values()
        canonical={encode(h):h for h in range(256)}
        need(len(canonical)==256 and encode(0)==(63,69),'cold')
        known={};count=0
        for h in range(256):
            st=encode(h)
            for s in (0,1):
                target=(h>>1)|(s<<7)
                for noise in itertools.product((-1,0,1),repeat=4):
                    raw=write(st,s,noise)
                    need(pulse(*st,s,*noise)==(*raw,0),'pulse')
                    need(known.setdefault(raw,target)==target,'alias')
                    u,v,w,z=regen(*raw)
                    need((u,v,w,z)==(*encode(target),target,0)and peek(u,v)==(target,0),'repair')
                    count+=1
        for q in itertools.product(range(128),repeat=2):
            h=canonical.get(q)
            need(inspect(q)==h and peek(*q)==((0,1)if h is None else(h,0)),'peek')
            if h is None:need(pulse(*q,0,0,0,0,0)==(0,0,1),'invalid old')
            m=known.get(q)
            expected=None if m is None else (encode(m),m)
            need(repair(q)==expected,'python support')
            need(regen(*q)==((0,0,0,1)if m is None else(*encode(m),m,0)),'native support')
        invalid=0
        for call,initial,limits in [(peek,[63,69],[(0,127)]*2),(regen,[60,69],[(0,127)]*2),
          (pulse,[63,69,0,0,0,0,0],[(0,127)]*2+[(0,1)]+[(-1,1)]*4)]:
            for k,(a,b)in enumerate(limits):
                for x in (a-1,b+1,-(1<<63),(1<<63)-1):
                    q=initial.copy();q[k]=x
                    v=call(*q)
                    need(v[-1]==1 and not any(v[:-1]),'invalid wire')
                    invalid+=1
        edge=None
        for h in range(256):
            for s in (0,1):
                for noise in itertools.product(range(-2,3),repeat=4):
                    if max(map(abs,noise))<=1:continue
                    raw=write(encode(h),s,noise);m=(h>>1)+128*s
                    if raw in known and known[raw]!=m:
                        edge=dict(old=h,s=s,noise=noise,raw=raw,expected=m,observed=regen(*raw)[2]);break
                if edge:break
            if edge:break
        need(edge and edge['observed']!=edge['expected'],'out of range')
        return dict(compiler=COMPILER,linker=subprocess.check_output(['ld','--version'],text=True).splitlines()[0],
          builds=builds,canonical=len(canonical),endpoints=len(known),endpoint_rejects=128**2-len(known),
          transitions=count,malformed=invalid,outside_arithmetic_example=edge)
if __name__=='__main__':
    if sys.argv[1]=='emit':print(source(sys.argv[2]),end='')
    else:print(json.dumps(replay(sys.argv[1]),separators=(',',':'),sort_keys=True))
