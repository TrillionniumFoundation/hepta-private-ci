"""HIA v9 signed F64 feedback and conjunctive policy. Export only bounded arrays."""
from pathlib import Path
import ctypes as C
import itertools,struct,math
from lease_setup import need,sha

UNIT=1<<48
LIMIT=(UNIT+10**8-1)//10**8

def produce(name):
    src=['hia-asm.v2 hepta.hia.program.v9 '+name,
       f'fn {name}(a:readbuf,o:mutbuf) -> (u32) effects(read,write,trap) entry(start)','block start(*)']
    constants={}
    def make(expr,t='i64'):
        key='q'+str(len(src));src.append(f'  {key}:{t} = {expr}')
        return key
    def val(k,t='i64'):
        if type(k)==str:return k
        if (k,t) not in constants:constants[k,t]=make('const '+str(k),t)
        return constants[k,t]
    def cast(v,t):return make('int.cast('+v+') {"mode":"wrap"}',t)
    def read(i):return cast(make(f'buffer.load.u64.le(a,{val(8*i,"usize")})','u64'),'i64')
    def store(i,x):
        p=val(i*8,'usize');a=cast(x,'u64')
        src.append(f'  _ = buffer.store.u64.le(o,{p},{a})')
    def cmp(kind,a,b):return make(f'compare.{kind}({val(a)},{val(b)})','bool')
    def eq(a,b):return cmp('eq',a,b)
    def ge(a,b):return cmp('ge',a,b)
    def gt(a,b):return cmp('gt',a,b)
    def pick(c,a,b):return make(f'select({c},{val(a)},{val(b)})')
    def add(a,b):return make(f'int.add.checked({val(a)},{val(b)})')
    def both(a,*rest):
        for b in rest:a=make(f'bool.and({a},{b})','bool')
        return a
    def mask(x,k):return make(f'bit.and({val(x)},{val(k)})')
    def number(c):return pick(c,1,0)
    def neg(a):return eq(number(a),0)
    def total(xs):
        s=0
        for x in xs:s=add(s,x)
        return s
    if name=='bitcheck':
        n=5
        y=read(0)
        raw=[read(i) for i in range(1,5)]
        mag=[mask(x,2**63-1)for x in raw]
        valid=both(ge(y,0),ge(3,y),*(ge(0x7fefffffffffffff,x)for x in mag))
        ok=[both(gt(a,0),eq(number(ge(x,0)),number(gt(mask(y,1<<(j%2)),0))))
            for j,(x,a) in enumerate(zip(raw,mag))]
        # 1 and 2 mark the failed bits, 4/8 report old/new pair failures.
        # Losses are counted per bit rather than per pair.
        masks=[add(pick(k,0,1),pick(l,0,2))for k,l in (ok[:2],ok[2:])]
        lost=total(number(both(a,neg(b)))for a,b in zip(ok[:2],ok[2:]))
        result=[number(valid),*masks,*(number(gt(x,0)) for x in masks),lost]
    elif name=='publish':
        n=22
        # Trigger, old contract, independent schedules. Counts are nonnegative.
        v=[read(i) for i in range(n)]
        trig,old,held=(v[:4],v[4:8],v[8:12])
        j,changed,same,epoch,observed,z0,z1,archive,requested,profile=v[12:]
        flags=[both(eq(trig[0],1),eq(trig[1],1),eq(trig[2],0),eq(trig[3],0)),
               both(eq(old[0],510),eq(old[1],0),eq(old[2],0),eq(old[3],0)),
               both(eq(held[0],1020),gt(held[1],held[2]),ge(held[0],held[1]),eq(held[2],0),eq(held[3],0)),
               both(ge(j,0),ge(1,j),eq(changed,pick(eq(j,0),16,32)),eq(same,1)),
               both(ge(z0,LIMIT),ge(z1,LIMIT)),
               both(eq(epoch,observed),ge(epoch,0),ge(requested,archive),gt(archive,0),eq(profile,1))]
        failures=total(pick(v,0,1<<i)for i,v in enumerate(flags))
        result=[number(eq(failures,0)),failures]
    else:raise ValueError(name)
    for ix,k in enumerate(result):store(ix,k)
    src.extend(['  ret('+val(0,'u32')+')','end'])
    return '\n'.join(src)+'\n',n,len(result)

def compile_gate(name,tmp):
    from hepta import hia_agent_assembly as assembly,hia_program_native as compiler
    s,n,m=produce(name)
    checked=assembly.assemble_program(s)
    code=compiler.emit_program_machine(checked,foreign_buffer_exports=((name,4096),))
    d=Path(tmp)/(name+'.so')
    compiler.compile_program_machine(code,program=checked,output=d,linker='ld')
    f=getattr(C.CDLL(str(d.resolve())),name)
    f.argtypes=[C.c_void_p,C.c_size_t]*2;f.restype=C.c_uint64
    inp=struct.Struct('<'+'q'*n);out=struct.Struct('<'+'q'*m)
    stats=dict(source=sha(s.encode()),core=checked.sha256,object=code.sha256,
          compiler=code.implementation_sha256,elf=sha(d.read_bytes()),calls=0,inputs=n,outputs=m)
    def run(*values):
        x=inp.pack(*values);b=C.create_string_buffer(out.size)
        need(f(x,len(x),b,out.size)==0,'HIA gate ABI')
        stats['calls']+=1
        return out.unpack(b.raw)
    return run,stats
def bits(x):return struct.unpack('<q',struct.pack('<d',x))[0]
def tally():
    return [0,0,0,0]
class Gates:
    def __init__(self,tmp):
        self.vote,vc=compile_gate('bitcheck',tmp)
        self.commit,cc=compile_gate('publish',tmp)
        self.stats=dict(bitcheck=vc,publish=cc,scale=UNIT,threshold=LIMIT)
    def apply(self,t,y,z,counters):
        ok,a,b,e,f,d=self.vote(t,*(bits(x)for x in (y[4],y[5],z[4],z[5])))
        need(ok==1,'nonfinite output or invalid feedback')
        for i,v in enumerate((1,e,f,d)):counters[i]+=v
        return a,b
    def challenge(self):
        samples=[-1.,-5e-324,-0.,0.,5e-324,1.]
        for t in range(4):
            for x in itertools.product(samples,repeat=4):
                got=self.vote(t,*map(bits,x))
                masks=[sum((1<<j) for j in (0,1) if x[i+j]*(1 if t&(1<<j) else -1)<=0)for i in (0,2)]
                a,b=masks
                need(got==(1,a,b,int(a>0),int(b>0),(b&~a).bit_count()),'bit parity')
        for x in [math.inf,-math.inf,math.nan]:
            need(self.vote(0,bits(x),0,0,0)[0]==0,'nonfinite')
        baseline=[1,1,0,0,510,0,0,0,1020,1,0,0,1,32,1,0,0,LIMIT,LIMIT,20,50,1]
        for flags in range(64):
            data=baseline.copy()
            for j,k in enumerate([2,7,10,13,17,21]):
                if flags&(1<<j):data[k]=1 if j<=2 else 0
            need(self.commit(*data)==(int(flags==0),flags),'gate parity')
        return dict(signed_tuples=4*len(samples)**4,nonfinite=3,combinations=64)
