"""A direct threshold decoder on raw bits. HIA inputs carry no event metadata."""
import ctypes as C
from hashlib import sha256
from pathlib import Path
import struct,json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from single_proof import jobs,need,route

def bits(x):return struct.unpack('<q',struct.pack('<d',x))[0]
def source(p):
    s=['hia-asm.v2 hepta.hia.program.v9 singleslot',
       'fn singleslot(a:readbuf,o:mutbuf) -> (u32) effects(read,write,trap) entry(start)','block start(*)']
    def emit(expr,kind='i64'):
        n='n'+str(len(s));s.append(f'  {n}:{kind} = {expr}')
        return n
    def val(x,t='i64'):return emit('const '+str(x),t)
    def ge(x,y):return emit(f'compare.ge({x},{y})','bool')
    def choose(c,x,y):return emit(f'select({c},{x},{y})')
    where=val(0,'usize')
    raw=emit('buffer.load.u64.le(a,'+where+')','u64')
    r=emit('int.cast('+raw+') {"mode":"wrap"}')
    lo,hi=ge(r,val(bits(.25))),ge(val(bits(1.)-1),r)
    ok=emit(f'bool.and({lo},{hi})','bool')
    code=list(map(val,range(4)))
    y=code[p['segments'][0][2]]
    for v,_,i in p['segments'][1:]:
        y=choose(ge(r,val(bits(v/2**p['bits']))),code[i],y)
    y=choose(ok,y,val(-1))
    z=emit('int.cast('+y+') {"mode":"wrap"}','u64')
    s.extend([f'  _ = buffer.store.u64.le(o,{where},{z})','  ret('+val(0,'u32')+')','end'])
    return '\n'.join(s)+'\n'
def sha(b):return sha256(b).hexdigest()
def build(p,tmp,tag):
    from hepta import hia_agent_assembly as asm,hia_program_native as native
    text=source(p)
    obj=asm.assemble_program(text)
    code=native.emit_program_machine(obj,foreign_buffer_exports=(('singleslot',4096),))
    path=Path(tmp)/(tag+'.so')
    native.compile_program_machine(code,program=obj,output=path,linker='ld')
    fn=C.CDLL(str(path.resolve())).singleslot
    fn.argtypes=[C.c_void_p,C.c_size_t]*2;fn.restype=C.c_uint64
    stats=dict(source=sha(text.encode()),compiler=code.implementation_sha256,core=obj.sha256,
               object=code.sha256,elf=sha(path.read_bytes()),lines=len(text.splitlines()),calls=0)
    def run(a):
        y=C.create_string_buffer(8)
        need(fn(struct.pack('<d',a),8,y,8)==0,'ABI')
        stats['calls']+=1
        return struct.unpack('<q',y.raw)[0]
    return run,stats
def regenerate():
    report=json.loads((HERE/'single_report.json').read_text())
    coef=[[float.fromhex(x)for x in row]for row in report['rows']]
    arms=jobs(coef)
    for k,v in arms.items():
        need(v['lower']==report['arms'][k]['lower'],'witness')
        p=v['upper']
        need(sha(source(p).encode())==report['arms'][k]['HIA']['source'],'assembly')
    return arms
if __name__=='__main__':
    arms=regenerate()
    if len(sys.argv)==2:print(source(arms[sys.argv[1]]['upper']),end='')
    else:print('PASS: dyadic covers and assembly hashes. Native runs require single_run.py.')
