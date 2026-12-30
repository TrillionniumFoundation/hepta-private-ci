"""Synthesize a generic grouped max-cost and unique-min port in HIA v9."""
from pathlib import Path
from hashlib import sha256
import sys,ctypes as C,subprocess,json,tempfile
import numpy as np
HOME=Path(__file__).resolve().parent
def source():
    lines=["hia-asm.v2 hepta.hia.program.v9 geometry",
       "fn bindcost(x:readbuf,y:mutbuf) -> (u32) effects(read,write,trap) entry(entry)",
       "block entry(*)","  ok:u32 = const 0"]
    def put(s):lines.append('  '+s)
    for i in range(27):
        put(f'p{i}:usize = const {8*i}')
        put(f'v{i}:u64 = buffer.load.u64.le(x,p{i})')
        put(f's{i}:i64 = int.cast(v{i}) {{"mode":"wrap"}}')
    for i in range(10):put(f'k{i}:u64 = const {i}')
    for group,(start,n,arity) in enumerate([(0,9,1),(9,9,1),(18,3,2)]):
        tag=f'g{group}'
        costs=[]
        for j in range(n):
            i=start+j*arity
            if arity==1:costs.append(f's{i}')
            else:
                put(f'h{i}:bool = compare.gt(s{i},s{i+1})')
                put(f't{i}:i64 = select(h{i},s{i},s{i+1})')
                costs.append(f't{i}')
        best,loc=costs[0],'k0'
        for j in range(1,n):
            key=f'{tag}_{j}'
            put(f'lt{key}:bool = compare.lt({costs[j]},{best})')
            put(f'eq{key}:bool = compare.eq({costs[j]},{best})')
            put(f'keep{key}:u64 = select(eq{key},k{n},{loc})')
            put(f'loc{key}:u64 = select(lt{key},k{j},keep{key})')
            put(f'best{key}:i64 = select(lt{key},{costs[j]},{best})')
            best=f'best{key}';loc=f'loc{key}'
        put(f'_ = buffer.store.u64.le(y,p{group},{loc})')
        put(f'unit{group}:u64 = int.cast({best}) {{"mode":"wrap"}}')
        put(f'_ = buffer.store.u64.le(y,p{group+3},unit{group})')
    put('sent:i64 = const -1024')
    carry='sent'
    for j in range(3):
        put(f'pick{j}:bool = compare.eq({loc},k{j})')
        put(f'value{j}:i64 = select(pick{j},s{24+j},{carry})')
        carry=f'value{j}'
    put('final:u64 = int.cast(value2) {"mode":"wrap"}')
    put('_ = buffer.store.u64.le(y,p6,final)')
    put('ret(ok)')
    lines.append('end')
    return '\n'.join(lines)+'\n'
def build(deps,tmp):
    sys.path.insert(0,str(Path(deps).resolve()))
    from hepta import hia_agent_assembly as asm,hia_program_native as native
    code=source()
    assert code.encode('ascii')==(HOME/'bindcost.hepta').read_bytes()
    program=asm.assemble_program(code)
    obj=native.emit_program_machine(program,foreign_buffer_exports=(('bindcost',216),))
    paths=[Path(tmp)/(s+'.so')for s in ('one','two')]
    for path in paths:native.compile_program_machine(obj,program=program,output=path,linker='ld')
    assert paths[0].read_bytes()==paths[1].read_bytes()
    state=dict(source=sha256(code.encode()).hexdigest(),program=program.sha256,object=obj.sha256,
               compiler=obj.implementation_sha256,elf=sha256(paths[0].read_bytes()).hexdigest(),
               target=obj.target,linker=subprocess.check_output(['ld','--version'],text=True).splitlines()[0])
    fn=C.CDLL(str(paths[0])).bindcost
    fn.argtypes=[C.c_void_p,C.c_size_t]*2
    fn.restype=C.c_uint64
    def apply(x):
        if x.ndim!=2 or x.shape[1]!=27 or x.dtype!=np.dtype('<i8')or not x.flags.c_contiguous:
            raise ValueError('packed 27-column int64 array required')
        y=np.zeros((len(x),7),dtype='<i8')
        a,b=x.ctypes.data,y.ctypes.data
        for i in range(len(x)):
            if fn(a+216*i,216,b+56*i,56):raise ArithmeticError('ABI status')
        return y
    return state,apply
if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=HOME)as t:
        state,fn=build(sys.argv[1],t)
        print(json.dumps(state,sort_keys=True,indent=1))

