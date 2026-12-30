"""Check a directly compiled budget gate. All inputs and outputs are data-only."""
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
    machine=compiler.emit_program_machine(program,foreign_buffer_exports=(('decision_metered',1<<20),))
    check(machine.implementation_sha256=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991')
    dll=work/'once.so'
    second=work/'twice.so'
    for path in (dll,second):
        compiler.compile_program_machine(machine,program=program,output=path,linker='ld')
    check(dll.read_bytes()==second.read_bytes())
    frozen=dict(core=program.sha256,object=machine.sha256,compiler=machine.implementation_sha256,
                elf=sha(dll.read_bytes()),bytes=dll.stat().st_size,rebuilt_twice=True)
    return frozen,dll

SRC='24bee3b2f190a4ddb35d573357da3e76780bd5d4cb4147ae173766f2cd002580'
FROZEN={"core":"223cb476762762ba1b810129affeab9281052413e584f04f22b01e978e0acdcd","object":"2338830d3f8052ab25220dc19e9df9f8ff001ebef92b75df6ea78d8088e2b783","compiler":"9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991","elf":"5700866601c84ef919361bb0a7ea8970d2964240c7aae1073e57e7330235fd59","bytes":13720,"rebuilt_twice":True}
def probe(steps,g,q,b):
    if g not in (1,2,3) or q>16777216:return 2,0,1
    unit=1<<34
    target=steps[int(g==2)]
    row=next(r for r in reversed(target) if int(r['cost_q90'])<=b*unit)
    a,j=next((a,j) for lo,hi,j,a in row['segments']if lo<=q<=hi)
    return a,j,0
def run(deps,src,steps,root):
    with tempfile.TemporaryDirectory(dir=root)as work:
        frozen,dll=build(deps,src,Path(work))
        if FROZEN is None:
            print(json.dumps(frozen))
            return
        check(frozen==FROZEN)
        fn=ctypes.CDLL(str(dll.resolve())).decision_metered
        fn.argtypes=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64]
        fn.restype=ctypes.c_uint64
        mx=(1<<64)-1
        points=[{0,1,2,3,4,mx},{0,16777216,16777217,mx},{0,mx}]
        for group in steps:
            for row in group:
                b,r=divmod(int(row['cost_q90']),1<<34)
                check(r==0 and b<=mx)
                points[2].update((max(0,b-1),b,min(mx,b+1)))
                for lo,hi,j,a in row['segments']:
                    points[1].update((max(0,lo-1),lo,hi,hi+1,(lo+hi)//2))
        digest=hashlib.sha256()
        calls=err=0
        for g in sorted(points[0]):
            for q in sorted(points[1]):
                for b in sorted(points[2]):
                    raw=struct.pack('<QQQ',g,q,b)
                    inp=ctypes.create_string_buffer(raw)
                    out=ctypes.create_string_buffer(b'\xff'*24,24)
                    check(fn(inp,24,out,24)==0 and inp.raw[:-1]==raw)
                    got=struct.unpack('<QQQ',out.raw)
                    check(got==probe(steps,g,q,b))
                    digest.update(raw+out.raw)
                    calls+=1
                    err+=got[2]
        print(json.dumps(dict(frozen=frozen,source=SRC,grid=list(map(len,points)),calls=calls,rejections=err,sha256=digest.hexdigest())))

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("deps",type=Path)
    args=parser.parse_args()
    here=Path(__file__).resolve().parent
    spec=json.loads((here/"history_cell.json").read_text("utf-8"))
    steps=[z["steps"] for z in spec["audit"]["policy"]["results"][:2]]
    with tempfile.TemporaryDirectory()as root:
        run(args.deps,here/"metered_policy.hepta",steps,Path(root))
