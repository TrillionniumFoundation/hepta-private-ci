"""HIA v9 translation of the frozen positive triangular recurrence.
CPU only. Q31 exact back-and-forth between operations. Not a new fit.
"""
from pathlib import Path
import ctypes as C,hashlib,json,sys,tempfile,struct,os
ROOT=Path(__file__).resolve().parent;sys.path.insert(0,str(ROOT))
from span_dual import Store,maps,np,BOX
Q=1<<31
def digest(b):return hashlib.sha256(b).hexdigest()
def rounding(dst,x,power):
    # Inputs in Q62 for products, Q31 for sums. Round each operation separately.
    # A nonzero argument lies between 2**-7 and 2. At the lower end, one ULP
    # occupies 2 Q31 units. Halve on quotient parity to resolve ties to even.
    a=[]
    def emit(k,v,t='u64'):
        name=dst+'_'+k;a.append('  '+name+':'+t+' = '+v);return name
    def const(k,v):return emit(k,'const() {"value":'+str(v)+'}')
    stride=const('d7',2)
    for exp in range(6,-1,-1):
        cutoff=const('cut'+str(exp),1<<(power-exp))
        choose=emit('ge'+str(exp),'compare.ge('+x+','+cutoff+')','bool')
        n=const('step'+str(exp),1<<(8-exp))
        stride=emit('d'+str(exp),'select('+choose+','+n+','+stride+')')
    div=emit('quant','int.mul.checked('+stride+',unit)')if power==62 else stride
    quot=emit('floor','int.div.checked('+x+','+div+')')
    rem=emit('mod','int.rem.checked('+x+','+div+')')
    twice=emit('twice','int.add.checked('+rem+','+rem+')')
    odd=emit('odd','bit.and('+quot+',uno)')
    tie=emit('test','int.add.checked('+twice+','+odd+')')
    up=emit('up','compare.gt('+tie+','+div+')','bool')
    inc=emit('inc','select('+up+',uno,nil)')
    rounded=emit('round','int.add.checked('+quot+','+inc+')')
    a.append('  '+dst+':u64 = int.mul.checked('+rounded+','+stride+')')
    return '\n'.join(a)
def program():
    out="""hia-asm.v1 hepta.hia.program.v9 memory_doc
fn dual(src:readbuf,w:readbuf,dst:mutbuf) -> (u32) effects(read,write,trap) entry(start)
block start(src:readbuf,w:readbuf,dst:mutbuf)
  nx:usize = buffer.len(src)
  ny:usize = buffer.len(dst)
  nw:usize = buffer.len(w)
  zero:usize = const() {"value":0}
  oct:usize = const() {"value":8}
  two:usize = const() {"value":16}
  bank:usize = const() {"value":707920}
  tail:usize = int.rem.checked(nx,oct)
  whole:bool = compare.eq(tail,zero)
  live:bool = compare.gt(nx,zero)
  both:bool = compare.eq(ny,two)
  frozen:bool = compare.eq(nw,bank)
  s1:bool = bool.and(whole,live)
  s2:bool = bool.and(both,frozen)
  valid:bool = bool.and(s1,s2)
  branch valid begin(src,w,dst,zero,oct) bad()
block begin(a:readbuf,k:readbuf,o:mutbuf,startpos:usize,s8:usize)
  binit:u64 = buffer.load.u64.le(o,startpos)
  rinit:u64 = buffer.load.u64.le(o,s8)
  jump next(a,k,o,startpos,binit,rinit)
block next(x:readbuf,c:readbuf,y:mutbuf,i:usize,b:u64,r:u64)
  index:u64 = buffer.load.u64.le(x,i)
  limit:u64 = const() {"value":17698}
  lowerb:u64 = const() {"value":268435456}
  lowerr:u64 = const() {"value":536870912}
  upper:u64 = const() {"value":2149631232}
  known:bool = compare.lt(index,limit)
  bmin:bool = compare.ge(b,lowerb)
  bmax:bool = compare.le(b,upper)
  rmin:bool = compare.ge(r,lowerr)
  rmax:bool = compare.le(r,upper)
  brange:bool = bool.and(bmin,bmax)
  rrange:bool = bool.and(rmin,rmax)
  okay:bool = bool.and(brange,rrange)
  safe:bool = bool.and(okay,known)
  branch safe tick(x,c,y,i,b,r,index) bad()
block tick(e:readbuf,mat:readbuf,result:mutbuf,at:usize,z:u64,h:u64,row:u64)
  rn:usize = int.cast(row) {"mode":"wrap"}
  pitch:usize = const() {"value":40}
  stride:usize = const() {"value":8}
  offset:usize = int.mul.checked(rn,pitch)
  a1:usize = int.add.checked(offset,stride)
  a2:usize = int.add.checked(a1,stride)
  a3:usize = int.add.checked(a2,stride)
  a4:usize = int.add.checked(a3,stride)
  d:u64 = buffer.load.u64.le(mat,offset)
  g:u64 = buffer.load.u64.le(mat,a1)
  rb:u64 = buffer.load.u64.le(mat,a2)
  da:u64 = buffer.load.u64.le(mat,a3)
  ra:u64 = buffer.load.u64.le(mat,a4)
  unit:u64 = const() {"value":2147483648}
  uno:u64 = const() {"value":1}
  nil:u64 = const() {"value":0}
"""
    for suffix,operation,l,r in [('bz','mul','d','z'),('bh','mul','g','h'),('bs','add','bz','bh'),('bn','add','bs','rb'),('rh','mul','da','h'),('rr','add','rh','ra')]:
        tmp='unrounded'+suffix
        out+='  '+tmp+':u64 = int.'+operation+'.checked('+l+','+r+')\n'
        out+=rounding(suffix,tmp,62 if operation=='mul'else 31)+'\n'
    return out+"""  nextrow:usize = int.add.checked(at,stride)
  endpos:usize = buffer.len(e)
  more:bool = compare.lt(nextrow,endpos)
  branch more next(e,mat,result,nextrow,bn,rr) done(result,bn,rr)
block done(target:mutbuf,left:u64,right:u64)
  head:usize = const() {"value":0}
  second:usize = const() {"value":8}
  _ = buffer.store.u64.le(target,head,left)
  _ = buffer.store.u64.le(target,second,right)
  success:u32 = const() {"value":0}
  ret(success)
block bad()
  failed:u32 = const() {"value":1}
  ret(failed)
end
"""

def build(source,name,deps,out):
    sys.path.insert(0,str(Path(deps).resolve()))
    from hepta import hia_agent_assembly as a,hia_program_native as machine
    t=a.assemble_program(source)
    obj=machine.emit_program_machine(t,foreign_buffer_exports=((name,1<<20),))
    assert obj.implementation_sha256=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991'
    path=out/(name+'.so')
    machine.compile_program_machine(obj,program=t,output=path,linker='ld')
    return dict(hia=digest(source.encode()),compiler=obj.implementation_sha256,elf=digest(path.read_bytes()),size=path.stat().st_size,object=obj.sha256)
def function(path,name):
    lib=C.CDLL(str(path.resolve()));fn=getattr(lib,name)
    fn.argtypes=[C.c_void_p,C.c_size_t]*3;fn.restype=C.c_uint64
    return fn
def encode(mats):
    dense=np.stack(mats,1).astype('f8')
    assert dense.shape==(17698,5)
    assert np.all((dense[0:2,1]>=0)&(dense[0:2,1]<1e-25))
    dense[0:2,1]=0 # below half an ULP when added to round(d*b) >= 0.059
    sample=dense*Q
    assert np.array_equal(sample,sample.astype('u8'))
    return sample.astype('<u8').tobytes()
class Dual(Store):
    def __init__(self,mats,fn):
        self.fn=fn;self.bank=encode(mats);self.microsteps=0
        super().__init__(mats,compact=True)
    def tick(self,index,n=1):
        if not n:return
        assert 0<=index<17698 and 1<=n<=49
        data=struct.pack('<Q',index)*n
        a,b=self.state
        out=(C.c_uint64*2)(int(float(a)*Q),int(float(b)*Q))
        if self.fn(data,len(data),self.bank,len(self.bank),out,16):raise ValueError('recurrent input')
        self.state=tuple(np.float32(q/Q)for q in out)
        self.microsteps+=n
if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=ROOT)as t:
        out=Path(t);print(build(program(),'dual',sys.argv[1],out))
        x=Dual(maps(1024),function(out/'dual.so','dual'))
        print(x.operate(0,0,12),x.operate(3,1,7),x.operate(13),x.operate(1),x.operate(35))
