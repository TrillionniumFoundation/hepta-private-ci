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
    machine=compiler.emit_program_machine(program,foreign_buffer_exports=(('evidence_product',1<<20),))
    check(machine.implementation_sha256=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991')
    dll=work/'once.so'
    second=work/'twice.so'
    for path in (dll,second):
        compiler.compile_program_machine(machine,program=program,output=path,linker='ld')
    check(dll.read_bytes()==second.read_bytes())
    frozen=dict(core=program.sha256,object=machine.sha256,compiler=machine.implementation_sha256,
                elf=sha(dll.read_bytes()),bytes=dll.stat().st_size,rebuilt_twice=True)
    return frozen,dll

SRC='a372a20bb9c39fe3baf773075fa1650e81c48c130b57a785b8c50a37eb5970a7'
FROZEN={"core":"f9ce7f77cecaa4d09f7f413e2a260687f274a586f36608bf000fd164f709e7b4","object":"ccc20d72673b22a5e9b7167ba3c92fce7f4d96f5636e3e3f90003b7bda63c2cb","compiler":"9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991","elf":"1b8dcbe024d94068b2c43d125c9cb5beaaa419a95f06652d56ac5056f623e292","bytes":17816,"rebuilt_twice":True}

Q=1<<24
B=1<<60
MULT=((4,1),(1,4),(4,1),(1,4),(11,4),(4,11))
def test(deps,src,work):
    frozen,dll=build(deps,src,Path(work))
    check(frozen==FROZEN)
    run=ctypes.CDLL(str(dll.resolve())).evidence_product
    run.argtypes=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64]
    run.restype=ctypes.c_uint64
    trace=hashlib.sha256()
    calls=bad=signatures=positive=0
    def trial(t,n,x,y):
        nonlocal calls,bad
        state=struct.pack('<6Q',t,n,*divmod(x,B),*divmod(y,B))
        inp=ctypes.create_string_buffer(state)
        out=ctypes.create_string_buffer(b'\xff'*56,56)
        check(run(inp,48,out,56)==0 and inp.raw[:-1]==state)
        result=struct.unpack('<7Q',out.raw)
        a,b=MULT[t] if t<6 else (0,0)
        u,v=x*a,y*b
        valid=(t<6 and n<27 and max(x,y,u,v)<B*B and (x+y==Q if n==0 else x+y>0))
        want=(n+1,*divmod(u,B),*divmod(v,B),int(v>=u),0) if valid else (0,)*6+(1,)
        check(result==want)
        calls+=1
        bad+=result[-1]
        trace.update(state+out.raw)
        return result
    for n in range(1,28):
        for a in range(-n,n+1):
            r=n-abs(a)
            for b in range(-r,r+1,2):
                seq=[int(a<0)+2*(n%2)]*abs(a)+[4+int(b<0)]*abs(b)+[0,1]*((r-abs(b))//2)
                x=y=1
                for token in seq:
                    x*=MULT[token][0]
                    y*=MULT[token][1]
                threshold=-((-Q*x)//(x+y))
                for p in (threshold-1,threshold):
                    token=seq[-1]
                    out=trial(token,n-1,(Q-p)*x//MULT[token][0],p*y//MULT[token][1])
                    check(out[5]==int(p==threshold) and out[6]==0)
                signatures+=1
    x,y=Q-1,1
    for k in range(15):
        out=trial(int(k>0),k,x,y)
        x,y=out[1]*B+out[2],out[3]*B+out[4]
        positive+=out[5]
    for args in [(0,27,1,1),(6,0,Q,0),(1,0,1,1),(2,8,0,0),(4,21,B*B-1,1),(5,25,1,B*B)]:
        trial(*args)
    print(json.dumps(dict(frozen=frozen,source=SRC,calls=calls,bad=bad,signatures=signatures,witness_positive_counts=positive,final_bit=int(y>=x),digest=trace.hexdigest())))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("deps",type=Path)
    with tempfile.TemporaryDirectory()as x:
        test(p.parse_args().deps,Path(__file__).resolve().parent/"evidence_product.hepta",x)
