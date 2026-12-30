"""Check the compiled retained-state readout. All inputs and outputs are data-only."""
import argparse,ctypes,hashlib,json,struct,sys,tempfile
from pathlib import Path
def sha(raw):return hashlib.sha256(raw).hexdigest()
def check(cond):
    if not cond:raise ValueError("verification")
def build(deps,src,work):
    check(sha(src.read_bytes())==SRC)
    sys.path.insert(0,str(deps.resolve()))
    from hepta import hia_agent_assembly as assembler
    from hepta import hia_program_native as compiler
    program=assembler.assemble_program(src.read_text('ascii'))
    machine=compiler.emit_program_machine(program,foreign_buffer_exports=(('retained_update',1<<20),))
    check(machine.implementation_sha256=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991')
    dll=work/'once.so'
    second=work/'twice.so'
    for path in (dll,second):
        compiler.compile_program_machine(machine,program=program,output=path,linker='ld')
    check(dll.read_bytes()==second.read_bytes())
    frozen=dict(core=program.sha256,object=machine.sha256,compiler=machine.implementation_sha256,
                elf=sha(dll.read_bytes()),bytes=dll.stat().st_size,rebuilt_twice=True)
    return frozen,dll

SRC='2a340a2a68cb74910da0eb9e4291c9b0d41f4b06f1f46667e41edf0183e51b5c'
FROZEN={"core":"6ccfd487462832b017ab536a63a1c46c46a8b7bf95e5fb1fab2433bc3220e3b4","object":"687577d7ac1d11a36f495c960981dbd141773fe0c442302461a7416fa6560457","compiler":"9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991","elf":"eded635864e44f6ba687d343fbdc0b4ff139baafb65d168a33bc5edd59e4db46","bytes":13720,"rebuilt_twice":True}

Q=1<<24
def expected(f,x,y,a):
    if f>1 or max(x,y)>8*Q or a>Q:return 0,0,1
    if f:return x,0,0
    return y,(350*a+Q+200)//400,0

def test(deps,source,samples,tmp):
    with tempfile.TemporaryDirectory(dir=tmp)as work:
        frozen,dll=build(deps,source,Path(work))
        check(frozen==FROZEN)
        run=ctypes.CDLL(str(dll.resolve())).retained_update
        run.argtypes=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64]
        run.restype=ctypes.c_uint64
        trace=hashlib.sha256()
        calls=err=0
        def trial(inputs):
            nonlocal calls,err
            raw=struct.pack('<4Q',*inputs)
            inp=ctypes.create_string_buffer(raw)
            out=ctypes.create_string_buffer(b'\xff'*24,24)
            check(run(inp,32,out,24)==0 and inp.raw[:-1]==raw)
            result=struct.unpack('<3Q',out.raw)
            check(result==expected(*inputs))
            calls+=1
            err+=result[2]
            trace.update(raw+out.raw)
            return result
        outcomes=[]
        for z,t,a in samples:
            loss=0.
            check(len(z)==len(t)==len(a)==8)
            for k,u in enumerate(z):
                y,v,_=trial((1,round((u+1)*Q),8*Q,Q))
                for i in range(16):
                    y,v,_=trial((0,(i*104729+19*k)%(8*Q),y,v))
                check(v==295928)
                loss+=((y/Q-1-t[k])**2+.25*(v/Q-a[k])**2)/8
            outcomes.append(loss)
        mx=(1<<64)-1
        for f in (0,1,2,mx):
            for x in (0,1,Q,8*Q,8*Q+1,mx):
                for y in (0,1,Q,8*Q,8*Q+1,mx):
                    for a in (0,1,295928,Q,Q+1,mx):trial((f,x,y,a))
        for a in range(0,Q+1,1024):trial((0,a,8*Q-a,a))
        print(json.dumps(dict(frozen=frozen,source=SRC,q24=outcomes,trace=trace.hexdigest(),calls=calls,errors_expected=err)))


def inputs(cache):
    files=[["R16079","fdcf6af7418991642ae533b521c80d27526f2362",10420,"74e8a4cae1734762579a65608b8350ba8545bb1be79df2de657eaf2e4b65b079"],["R16118","5ef1a938556ef17577e64382c2d8994989eda827",9883,"3a116df6012930de71c44747838d7ab077e4e6bc41c30f493cce523846658793"],["R16774","eaaee16af2febb3049b59734720f8930c9700eb9",17425,"a71e0504039f65fde804b31bd015475ce78f67e409073a5a6e9bd86c58e8d6db"]]
    records=[]
    for i,b,n,h in files:
        raw=(cache/b).read_bytes()
        check(len(raw)==n and sha(raw)==h)
        data=json.loads(raw)
        if i=="R16774":
            records.append([[r[2]for r in data["initial_state"]],data["target_z2"],data["target_a2"]])
        else:
            spec=data["training"]
            suffix="z"if i=="R16079"else"x"
            records.append([spec["initial_"+suffix],spec["target_"+suffix],spec["target_adaptation"]])
    return records
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("cache",type=Path)
    p.add_argument("deps",type=Path)
    opt=p.parse_args()
    with tempfile.TemporaryDirectory()as tmp:
        test(opt.deps,Path(__file__).resolve().parent/"retained.hepta",inputs(opt.cache),Path(tmp))
