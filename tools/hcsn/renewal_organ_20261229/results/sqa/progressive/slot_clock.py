"""Tagged progressive migration, HIA v9. No historical word passes through the transient clock."""
from pathlib import Path
from hashlib import sha256
import sys,ctypes as C,tempfile,struct,itertools,json,subprocess
HERE=Path(__file__).resolve().parent
def need(x,msg):
    if not x:raise ValueError(msg)
def sha(x):return sha256(x).hexdigest()
def source():
    L=['hia-asm.v2 hepta.hia.program.v9 slotclock',
       'fn slotclock(a:readbuf,o:mutbuf) -> (u32) effects(read,write,trap) entry(begin)','block begin(*)']
    const={}
    def make(v,t='i64'):
        n='q'+str(len(L))
        L.append(f'  {n}:{t} = {v}')
        return n
    def val(k,t='i64'):
        if type(k)is str:return k
        if (k,t)not in const:const[k,t]=make('const '+str(k),t)
        return const[k,t]
    def op(fn,x,y):return make(f'int.{fn}.checked({val(x)},{val(y)})')
    def add(x,y):return op('add',x,y)
    def sub(x,y):return op('sub',x,y)
    def mul(x,y):return op('mul',x,y)
    def div(x,y):return op('div',x,y)
    def mod(x,y):return sub(x,mul(div(x,y),y))
    def cmp(fn,x,y):return make(f'compare.{fn}({val(x)},{val(y)})','bool')
    def ge(x,y):return cmp('ge',x,y)
    def eq(x,y):return cmp('eq',x,y)
    def bit(fn,x,y):return make(f'bool.{fn}({x},{y})','bool')
    def both(x,*rest):
        for y in rest:x=bit('and',x,y)
        return x
    def either(x,*rest):
        for y in rest:x=bit('or',x,y)
        return x
    def pick(h,x,y):return make(f'select({h},{val(x)},{val(y)})')
    def bounds(v,x,y):return both(ge(v,x),ge(y,v))
    def cast(x,t):return make('int.cast('+x+') {"mode":"wrap"}',t)
    def load(i):return cast(make('buffer.load.u64.le(a,'+val(8*i,'usize')+')','u64'),'i64')
    def save(i,x):
        v=cast(x,'u64');t=val(8*i,'usize')
        L.append(f'  _ = buffer.store.u64.le(o,{t},{v})')
    def anchor(j):
        y=add(mul(17,j),pick(eq(j,1),0,1))
        for c,d in ((4,1),(5,2),(6,3)):y=add(y,pick(ge(j,c),d,0))
        return y
    def canonical(h):
        i=mod(add(div(h,2),7),16);j=mod(add(div(h,32),4),8);e=mod(h,2)
        sp=both(eq(i,7),eq(j,4))
        return pick(sp,sub(63,e),add(mul(i,8),pick(ge(i,8),7,0))),pick(sp,69,add(anchor(j),e))
    def pow2(k):
        t=1
        for j in range(1,9):t=pick(ge(k,j),1<<j,t)
        return t
    inp=[load(i)for i in range(6)]
    ok=both(*(bounds(v,0,w)for v,w in zip(inp,[2,1,127,127,8,1])))
    src,row,x,y,carry,dst=[pick(ok,v,0)for v in inp]
    r=add(1,row);base=pick(eq(row,1),64,128)
    isshort=eq(src,0);packed=eq(src,1);commit=eq(src,2);shortout=eq(dst,0)
    # Recover the untagged canonical word. Validate by an exact round trip.
    i=div(x,8);j=0
    for w in (17,35,52,69,89,109,126):j=add(j,pick(ge(y,w),1,0))
    e=pick(eq(y,69),sub(63,x),sub(y,anchor(j)))
    h0=add(mul(2,add(mod(add(i,9),16),mul(16,mod(add(j,4),8)))),e)
    hc=pick(bounds(h0,0,255),h0,0)
    a,b=canonical(hc)
    full=both(bounds(e,0,1),eq(x,a),eq(y,b))
    # A unary length in the leading binary digit packs all partial states.
    tagged=bounds(x,1,2)
    z=add(mul(sub(x,1),128),y);k=0
    for j in range(1,8):k=add(k,pick(ge(z,1<<j),1,0))
    p=pow2(k)
    hp=mul(sub(z,p),div(256,p))
    partial=both(tagged,ge(k,r))
    # Only a public known-length value crosses a physical pulse transaction.
    nextk=pick(ge(carry,7),8,add(carry,1))
    legal=both(commit,full,ge(carry,r),eq(mod(hc,div(256,pow2(nextk))),0))
    ok=both(ok,either(both(isshort,eq(carry,0),eq(y,0),ge(add(1,mul(2,row)),x)),
       both(packed,eq(carry,0),either(full,partial)),legal))
    H=pick(isshort,mul(x,base),pick(both(packed,partial),hp,hc))
    H=pick(ok,H,0)
    K=pick(isshort,r,pick(commit,nextk,pick(partial,k,8)))
    K=pick(shortout,r,K)
    v=div(H,base)
    H=pick(shortout,mul(v,base),H)
    B,A=canonical(H)
    level=pow2(K)
    label=add(level,div(H,div(256,level)))
    complete=eq(K,8)
    X=pick(shortout,v,pick(complete,B,add(1,div(label,128))))
    Y=pick(shortout,0,pick(complete,A,mod(label,128)))
    for idx,u in enumerate((X,Y,v,K,pick(complete,H,-1),B,A)):save(idx,pick(ok,u,0))
    save(7,pick(ok,0,1))
    done=val(0,'u32');L+=['  ret('+done+')','end']
    return '\n'.join(L)+'\n'
def compile_clock(deps,td):
    sys.path.insert(0,str(Path(deps).resolve()))
    from hepta import hia_agent_assembly as asm,hia_program_native as hia
    raw=source();obj=asm.assemble_program(raw)
    machine=hia.emit_program_machine(obj,foreign_buffer_exports=(('slotclock',4096),))
    need(machine.implementation_sha256=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991','compiler')
    a,b=[Path(td)/('slot'+s+'.so')for s in 'ab']
    for f in (a,b):hia.compile_program_machine(machine,program=obj,output=f,linker='ld')
    need(a.read_bytes()==b.read_bytes(),'relink')
    f=C.CDLL(str(a.resolve())).slotclock
    f.argtypes=[C.c_void_p,C.c_size_t]*2;f.restype=C.c_uint64
    ri=struct.Struct('<6q');ro=struct.Struct('<8q')
    def run(*args):
        x=ri.pack(*args);y=C.create_string_buffer(ro.size)
        need(f(x,len(x),y,ro.size)==0,'kernel')
        return ro.unpack(y.raw)
    return run,dict(compiler=machine.implementation_sha256,core=obj.sha256,source=sha(raw.encode()),
                    object=machine.sha256,elf=sha(a.read_bytes()),elf_bytes=a.stat().st_size,
                    instructions=raw.count(' = '),linker=subprocess.check_output(['ld','--version'],text=True).splitlines()[0])

class Progressive:
    """Caller stores (format,X,Y) only. Use format=0 for compact, 1 for tagged full size."""
    def __init__(self,deps,regen,td):
        sys.path.insert(0,str(Path(regen).resolve()))
        import row_regen_native as g
        self.clock,m=compile_clock(deps,td)
        self.pulse,a=g.build(deps,'rowpulse',td)
        self.restore,b=g.build(deps,'rowregen',td)
        self.build=dict(clock=m,pulse=a,regen=b)
    def migrate(self,row,state,target):
        mode,x,y=state
        need(mode in (0,1)and target in (0,1),'format')
        w=self.clock(mode,row,x,y,0,target)
        need(w[-1]==0,'state refused')
        return (target,w[0],w[1]),w[2],w[3],w[4]
    def update(self,row,state,s,noise=(0,0,0,0),target=1):
        mode,x,y=state
        need(mode in (0,1)and target in (0,1),'format')
        old=self.clock(mode,row,x,y,0,1)
        need(not old[-1],'state refused')
        raw=self.pulse(old[5],old[6],s,*noise)
        need(not raw[-1],'pulse refused')
        new=self.restore(raw[0],raw[1])
        need(not new[-1],'noise refused')
        w=self.clock(2,row,new[0],new[1],old[3],target)
        need(not w[-1],'commit refused')
        return (target,w[0],w[1]),w[2],w[3],w[4]
if __name__=='__main__':print(source(),end='')
