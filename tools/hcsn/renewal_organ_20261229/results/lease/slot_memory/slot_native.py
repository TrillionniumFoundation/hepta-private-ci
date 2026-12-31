"""Two distinct HIA v9 experiments. The posthoc port has no bit or age input.
The auxiliary Q6 recurrence consumes the pulse and its following idle together.
"""
import ctypes as C
from pathlib import Path
from hashlib import sha256
from slot_trace import need,digest,struct

W6=((1258,44998),(803,38139),(1108,43228))
CUT8=(144,154,161,170,178,189)
CUT6=(35,39,41,43,45,48)
OUT=(0,1,3,1,0,2,0)

def source(mode):
    s=['hia-asm.v2 hepta.hia.program.v9 '+mode,
       f'fn {mode}(a:readbuf,o:mutbuf) -> (u32) effects(read,write,trap) entry(start)','block start(*)']
    def emit(code,t='i64'):
        n='q'+str(len(s));s.append(f'  {n}:{t} = {code}')
        return n
    def val(x,t='i64'):return x if isinstance(x,str)else emit('const '+str(x),t)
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
    def allof(x,y):return emit(f'bool.and({x},{y})','bool')
    def choose(c,x,y):return emit(f'select({c},{val(x)},{val(y)})')
    if mode=='readslot':
        raw=read(0);half=0x3fe0000000000000;one=0x3ff0000000000000
        ok=allof(ge(raw,half),ge(one-1,raw))
        z=add(128,div(sub(choose(ok,raw,half),half),2**45))
        cuts=CUT8;arity=1
    elif mode=='fixedslot':
        q=read(0);bit=read(1)
        ok=allof(allof(ge(q,0),ge(63,q)),allof(ge(bit,0),ge(1,bit)))
        def advance(u,v,x):return div(add(add(mul(u,x),v),1024),2048)
        ab=[choose(ge(bit,1),W6[1][i],W6[0][i]) for i in (0,1)]
        t=advance(ab[0],ab[1],choose(ok,q,0))
        z=advance(*W6[2],t)
        cuts=CUT6;arity=2
    else:raise ValueError(mode)
    pair=OUT[0]
    for k,value in zip(cuts,OUT[1:],strict=True):pair=choose(ge(z,k),value,pair)
    write(0,choose(ok,z,-1));write(1,choose(ok,pair,-1))
    s.extend(['  ret('+val(0,'u32')+')','end'])
    return '\n'.join(s)+'\n',arity
def build(name,tmp):
    from hepta import hia_agent_assembly as asm,hia_program_native as native
    text,n=source(name)
    obj=asm.assemble_program(text)
    code=native.emit_program_machine(obj,foreign_buffer_exports=((name,4096),))
    path=Path(tmp)/(name+'.so')
    native.compile_program_machine(code,program=obj,output=path,linker='ld')
    fun=getattr(C.CDLL(str(path.resolve())),name)
    fun.argtypes=[C.c_void_p,C.c_size_t]*2;fun.restype=C.c_uint64
    pin=struct.Struct('<'+'q'*n)
    stats=dict(source=sha256(text.encode()).hexdigest(),compiler=code.implementation_sha256,
               core=obj.sha256,object=code.sha256,elf=digest(path),calls=0)
    def call(*args):
        x=pin.pack(*args);z=C.create_string_buffer(16)
        need(fun(x,len(x),z,16)==0,'HIA ABI')
        stats['calls']+=1
        return struct.unpack('<qq',z.raw)
    return call,stats
def bits(x):return struct.unpack('<q',struct.pack('<d',x))[0]
class Read:
    def __init__(self,tmp):
        self.raw,s=build('readslot',tmp)
        self.six,g=build('fixedslot',tmp)
        self.stats=dict(readslot=s,fixedslot=g)
        for x in [float('inf'),float('nan'),.499,1.,-1.,-.0]:
            need(self.raw(bits(x))==(-1,-1),'duration endpoint')
        for p in [(-1,0),(64,1),(13,2),(4,-1)]:need(self.six(*p)==(-1,-1),'Q6 invalid')
        for i in range(128,256):
            expected=OUT[sum(i>=k for k in CUT8)]
            for x in [i/256.,(i+1)/256.-2**-53]:
                need(self.raw(bits(x))==(i,expected),'threshold semantics')
    def answer(self,state):
        """Paired boundary, already authenticated pulse/idle prefix, no target input."""
        need(state.core_id=='fff8ca5f36cfe0e2f7e2f2953850a0ab906f2a4161d6176ada0315cc883aeee9'
             and state.cursor%2==0,'profile')
        _,code=self.raw(bits(state.ready[0,63]))
        need(code>=0,'slot domain')
        return code
