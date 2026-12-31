"""Specialise immutable HIA assembly constants per patch version."""
import ctypes as C
from pathlib import Path
from hashlib import sha256
import struct,tempfile
from paired_gate import LINES,key,need,canonical,sha
from patch_hia import source as original
PINS={'patchstep':'f956fd2bdff0c715643e1fd22cf8869c6551513fbe06146756f67a5e80bb36cb',
      'patchundo':'2ba110dc16a006839c72c519ca2286e3edb856d570563ef286f113583682bf94'}
def source(rows,name):
    if rows!=LINES:rows=canonical(rows)
    _,base=original(name)
    need(sha256(base.encode()).hexdigest()==PINS[name],'HIA template')
    replacements={x:y for before,after in zip(LINES,rows)for x,y in zip(before,after)if x}
    found=[]
    out=[]
    for s in base.splitlines():
        prefix,sep,tail=s.partition(':i64 = const ')
        if sep and int(tail)in replacements:
            found.append(int(tail));s=prefix+sep+str(replacements[int(tail)])
        if name=='patchstep' and s.startswith('  ret('):
            # Output the event decision as well. It is never an input to the register.
            out+=['  pcode:i64 = select(q150,q108,q152)',
                  '  sym:i64 = select(q131,q157,pcode)',
                  '  sw:i64 = select(q113,sym,q162)',
                  '  su:u64 = int.cast(sw) {"mode":"wrap"}',
                  '  pos:usize = const 16','  _ = buffer.store.u64.le(o,pos,su)']
        out.append(s)
    need(sorted(found)==sorted(replacements),'constant count')
    return '\n'.join(out)+'\n'
class Native:
    def __init__(self,tmp):
        self.cache={};self.stats={};self.tmp=Path(tmp)
    def get(self,rows,mode='patchstep'):
        from hepta import hia_agent_assembly as asm,hia_program_native as native
        sid=key(rows)if rows!=LINES else sha(['reference-Q20',LINES])
        if (sid,mode)in self.cache:return self.cache[sid,mode]
        text=source(rows,mode)
        obj=asm.assemble_program(text)
        code=native.emit_program_machine(obj,foreign_buffer_exports=((mode,4096),))
        path=Path(tempfile.mkdtemp(prefix='build-',dir=self.tmp))/(sid+'-'+mode+'.so')
        native.compile_program_machine(code,program=obj,output=path,linker='ld')
        fun=getattr(C.CDLL(str(path.resolve())),mode)
        fun.argtypes=[C.c_void_p,C.c_size_t]*2;fun.restype=C.c_uint64
        pin=struct.Struct('<5dq'+('q'if mode=='patchundo'else ''))
        pout=struct.Struct('<q' if mode=='patchundo'else '<qqq')
        stats=dict(source=sha256(text.encode()).hexdigest(),compiler=code.implementation_sha256,
                   core=obj.sha256,object=code.sha256,elf=sha256(path.read_bytes()).hexdigest(),calls=0)
        self.stats.setdefault(sid,{})[mode]=stats
        def call(x,*args):
            need(len(x)==5,'arity')
            a=pin.pack(*x,*args);b=C.create_string_buffer(pout.size)
            need(fun(a,len(a),b,len(b))==0,'native ABI')
            stats['calls']+=1
            v=pout.unpack(b.raw)
            return v[0]if mode=='patchundo'else v
        self.cache[sid,mode]=call
        return call
