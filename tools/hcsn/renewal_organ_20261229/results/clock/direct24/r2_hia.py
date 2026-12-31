"""Compile the binary input transducer and published heads to scalar binary64 HIA."""
from pathlib import Path
import ctypes as ct,struct,hashlib
import numpy as np
from hcsn.leased_stem_20261230 import hia_kernel as kernel
from r2_assign import m,open_fields,need,sha,initial
from r2_cubic import load
def bits(x):
    return struct.unpack('<Q',struct.pack('<d',x))[0]
def real(x):
    return struct.unpack('<d',struct.pack('<Q',x))[0]
def line(name,dtype,s):
    return '  '+name+':'+dtype+' = '+s
class Body:
    def __init__(self,name,n):
        args=','.join('v%d:u64'%i for i in range(n))
        self.lines=['fn '+name+'('+args+') -> (u64) effects(read,write,trap) entry(b0)','block b0('+args+')']
        self.i=n
        self.consts={}
    def val(self,op,kind='u64'):
        name='v%d'%self.i
        self.i+=1
        self.lines.append(line(name,kind,op))
        return name
    def num(self,n):
        n=int(n)
        if n not in self.consts:self.consts[n]=self.val('const() {"value":%d}'%n)
        return self.consts[n]
    def call(self,name,*args):
        return self.val('call('+','.join(args)+') {"function":"'+name+'"}')
    def mul(self,x,y):return self.call('mul64',x,y)
    def add(self,x,y):return self.call('add64',x,y)
    def finite(self,x):return self.call('finite64',x)
    def body(self,out):return '\n'.join(self.lines+['  ret('+out+')','end'])+'\n'
def lane(name,bank,ready):
    # Input 0,1,2 = negative, terminal, positive. Four lane indices: fast +/- and slow +/-.
    b=Body(name,4)
    lane=b.val('int.sub.checked('+b.num(3)+',v0)')
    symbol=b.val('int.sub.checked('+b.num(2)+',v1)')
    # Restore both original indices through checked arithmetic.
    ix=b.val('int.sub.checked('+b.num(3)+','+lane+')')
    event=b.val('int.sub.checked('+b.num(2)+','+symbol+')')
    triple=b.val('int.mul.checked('+b.num(3)+','+ix+')')
    ix=b.val('int.add.checked('+triple+','+event+')')
    a=bank.transpose(1,3,0,2).reshape(12,5)
    def select(col):
        out=b.num(bits(a[0,col]))
        for j in range(1,12):
            test=b.val('compare.eq('+ix+','+b.num(j)+')','bool')
            out=b.val('select('+test+','+b.num(bits(a[j,col]))+','+out+')')
        return out
    if ready:y=b.call('renewal_ready64','v3',select(3),select(4))
    else:y=b.call('renewal_boundary64','v2','v3',select(0),select(1),select(2))
    return b.body(y)
def score(name,w):
    b=Body(name,4)
    u=[b.finite('v%d'%i)for i in range(4)]
    terms=[]
    for j,c in enumerate(w.astype(float)):
        if c==0:continue
        if j<4:raw=u[j]
        else:
            p,q,r=m.TRIPLES[j-4]
            raw=b.mul(b.mul(u[p],u[q]),u[r])
        terms.append(b.mul(b.num(bits(c)),raw))
    result=terms[0]
    for x in terms[1:]:result=b.add(result,x)
    return b.body(b.finite(result))
def program(fields):
    q,_=initial()
    ref=(Path(kernel.__file__).parent/'affine_step.hepta').read_bytes()
    need(sha(ref)=='f5bd27856831b3f09643ed2897585c1ba13e3f96a7589b8220411c8e249d945f','upstream')
    src=ref.decode('ascii').splitlines()
    src[0]='hia-asm.v1 hepta.hia.program.v8 hepta_terminal_24'
    exports=['lane_b','lane_a','delta','positive']+list(fields)
    src[1]='exports('+','.join(exports)+')'
    s='\n'.join(src)+'\n'+lane('lane_b',q,False)+lane('lane_a',q,True)
    b=Body('delta',2)
    v=b.val('bit.xor(v1,'+b.num(1<<63)+')')
    s+=b.body(b.finite(b.add(b.finite('v0'),b.finite(v))))
    b=Body('positive',1)
    x=b.finite('v0')
    pos=b.val('compare.gt('+x+','+b.num(0)+')','bool')
    finite=b.val('compare.lt('+x+','+b.num(1<<63)+')','bool')
    flag=b.val('bool.and('+pos+','+finite+')','bool')
    s+=b.body(b.val('select('+flag+','+b.num(1)+','+b.num(0)+')'))
    for name,w in fields.items():
        need(np.array_equal(w[0],-w[1]),'centered')
        s+=score(name,w[1].astype(float)-w[0].astype(float))
    return s
def selected(src,child):
    z=open_fields(src);v=load(child)
    return dict(prior24=z['prior_hcsn'],linear24=z['coupled'],cubic24=v['shape'])
def compile_native(hepta,src,child,d):
    asm,native,_=kernel._compiler(hepta)
    fields=selected(src,child)
    text=program(fields)
    with (d/'terminal24.hepta').open('xb')as f:f.write(text.encode('ascii'))
    print('terminal24.hepta',sha(text.encode('ascii')),flush=True)
    model=asm.assemble_program(text,source_name='terminal24.hepta')
    dest=d/'terminal24.so'
    built=native.build_program_machine(model.as_dict(),dest)
    need(built['ok']and built['artifact_sha256']==sha(dest.read_bytes()),'compile')
    module=ct.CDLL(str(dest.resolve()))
    for name,n in {'lane_a':4,'lane_b':4,'delta':2,'positive':1,**{k:4 for k in fields}}.items():
        fn=getattr(module,name)
        fn.argtypes=[ct.c_uint64]*n
        fn.restype=ct.c_uint64
    return module,fields,{k:built[k]for k in ('target','schema','ok','core_sha256','artifact_bytes',
        'artifact_sha256','implementation_sha256','machine_text_sha256','machine_text_bytes','machine_plan_sha256')}
