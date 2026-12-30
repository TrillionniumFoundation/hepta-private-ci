"""Check the generated evidence readout. All inputs and outputs are data-only."""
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
    machine=compiler.emit_program_machine(program,foreign_buffer_exports=(('observe20',1<<20),))
    check(machine.implementation_sha256=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991')
    dll=work/'once.so'
    second=work/'twice.so'
    for path in (dll,second):
        compiler.compile_program_machine(machine,program=program,output=path,linker='ld')
    check(dll.read_bytes()==second.read_bytes())
    frozen=dict(core=program.sha256,object=machine.sha256,compiler=machine.implementation_sha256,
                elf=sha(dll.read_bytes()),bytes=dll.stat().st_size,rebuilt_twice=True)
    return frozen,dll

SRC='94945339e5f052965b6302b1e6cc262d00e1ec68b7b8971eb1b520bc214c49e3'
FROZEN={"core":"61826f72a32fee0cbc3cfbd202541fccf7b426aa1b4751ffb5a22da21b9dd1c6","object":"ba1807472aa147b69127d2506fd4cbae440ce6e7af48df684263756de2806ec2","compiler":"9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991","elf":"5eff4396a58ea757d703c0b11061b4b7ed7976f6a523470602af5c245aed30ab","bytes":26008,"rebuilt_twice":True}


Q=1<<24
A=((16,4),(4,16),(12,3),(3,12),(11,4),(4,11))
def reference(t,masses):
    reject=(0,)*20+(1,)
    if t>7 or sum(masses)!=Q:return reject
    if t==7:return tuple(masses)+(0,)
    weights=[x*(int(t==6) if i>=16 else (A[t][i%2] if t<6 else 0))for i,x in enumerate(masses)]
    total=sum(weights)
    if total==0:return reject
    running=0
    code=[0]
    order=[2*(k%10)+int(k<10)for k in range(20)]
    for j in order:
        running+=weights[j]
        a,b=divmod(Q*running,total)
        code.append(a+int(2*b>=total))
    arr=[0]*20
    for k,j in enumerate(order):arr[j]=code[k+1]-code[k]
    result=tuple(arr)
    check(2*abs(total*sum(result[1::2])-Q*sum(weights[1::2]))<=total)
    check(sum(result)==Q and min(result)>=0)
    check(all(abs(y*total-x*Q)<=total and (x!=0 or y==0)for x,y in zip(weights,result)))
    return result+(0,)
def cases():
    for i in range(20):
        p=[0]*20;p[i]=Q
        yield p
    for i in range(20):
        for j in range(i):
            for k in (1,Q//2,Q-1):
                p=[0]*20;p[i]=k;p[j]=Q-k
                yield p
    seed=13201603
    for _ in range(2048):
        cuts=[0,Q]
        for j in range(19):
            seed=(1664525*seed+1013904223)%(1<<32)
            cuts.append(seed>>8)
        cuts.sort()
        yield [y-x for x,y in zip(cuts,cuts[1:])]
def test(deps,src,work):
    frozen,dll=build(deps,src,Path(work))
    check(frozen==FROZEN)
    observe=ctypes.CDLL(str(dll.resolve())).observe20
    observe.argtypes=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64]
    observe.restype=ctypes.c_uint64
    trace=hashlib.sha256()
    calls=bad=0
    def once(t,row):
        nonlocal calls,bad
        raw=struct.pack('<21Q',t,*row)
        inp=ctypes.create_string_buffer(raw)
        out=ctypes.create_string_buffer(b'\xff'*168,168)
        check(observe(inp,168,out,168)==0 and inp.raw[:-1]==raw)
        actual=struct.unpack('<21Q',out.raw)
        check(actual==reference(t,row))
        calls+=1;bad+=actual[-1]
        trace.update(raw+out.raw)
    for p in cases():
        for t in range(8):once(t,p)
    for token,a in ((8,Q),(6,0),(7,0),(0,Q+1),(0,Q-1)):once(token,[a]+[0]*19)
    print(json.dumps(dict(frozen=frozen,source=SRC,calls=calls,rejected=bad,digest=trace.hexdigest())))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("deps",type=Path)
    with tempfile.TemporaryDirectory()as x:
        test(p.parse_args().deps,Path(__file__).resolve().parent/"observe20.hepta",x)
