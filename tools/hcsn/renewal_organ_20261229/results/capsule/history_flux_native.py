from pathlib import Path
from hashlib import sha256
import tempfile,sys,ctypes as C,os
def check(x,reason="verification"):
    if not x:raise ValueError(reason)
def sha(x):return sha256(x).hexdigest()
HEPTA="67b3280971d29d5f24b6440923c2c04de8d0e6aa9ae277ee71890516642be756"
NATIVE="9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991"
def compile_local(deps,file,out):
    # Copy only the exact Python and ABI data verified before import.
    src=(deps/"hepta").resolve()
    base=out/"hepta"
    files={k.relative_to(src):k.read_bytes()for k in sorted(src.rglob("*"))if k.is_file() and k.suffix in (".py",".json") and not k.is_symlink()}
    h=sha256()
    for rel,b in files.items():h.update(rel.as_posix().encode()+b"\0"+b+b"\0")
    check(len(files)==85 and h.hexdigest()==HEPTA,"Hepta files")
    for rel,b in files.items():
        p=base/rel
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(b)
    text=file.read_bytes()
    check(sha(text)=="9eec241680d9da435e691778f0171509e61d706e11191eae68cb4fb472b664a2")
    sys.path.insert(0,str(out))
    from hepta import hia_agent_assembly as asm,hia_program_native as native
    check(native._implementation_hash()==NATIVE,"compiler implementation")
    obj=asm.assemble_program(text.decode())
    code=native.emit_program_machine(obj,foreign_buffer_exports=(("flux96",8192),))
    so=out/"mul.so"
    native.compile_program_machine(code,program=obj,output=so,linker="ld")
    return obj,code,so

import re,struct,json
from fractions import Fraction as F
import argparse,subprocess
ap=argparse.ArgumentParser()
ap.add_argument("deps",type=Path)
ap.add_argument("portable",type=Path)
args=ap.parse_args()
root=Path(__file__).resolve().parent
raw=(root/"history_flux_q24.hpp").read_bytes()
check(sha(raw)=="d3b897e43e8401baf914b1b9d68a164270c672ef9063a7c2b2951e7a7c437e08")
rows=[[int(v)for v in re.findall(rb"(-?[0-9]+)LL",line)]for line in raw.splitlines()if b"LL"in line]
check(len(rows)==96 and all(len(r)==6 for r in rows))
blob=b"".join(struct.pack("<6Q",-r[0],*r[1:])for r in rows)
Q=1<<24
B=1<<59
def ref(rows,u):
    if abs(u)>Q*10000:return [0]*7
    logits=[row[0]*(1<<35)-row[1]*u for row in rows]
    top=max(logits)
    total=0
    S=0
    m=[0]*3
    p=[0]*3
    for x,row in zip(logits,rows):
        d=top-x
        if d>=64*Q*B:continue
        z=d//(64*Q)
        t=v=B
        for j in range(1,21):
            t=t*z//(B*j)
            v+=(-1 if j&1 else 1)*t
        check(0<=v<=B)
        for j in range(6):v=v*v//B
        w=v*row[2]//B
        total+=w
        S+=w*row[1]
        for j in range(3):
            m[j]+=w*row[j+3]
            p[j]+=w*(row[j+3]*row[1]//B)
    check(0<total<235*B and max([S]+m+p)<2**127)
    r=[x//total for x in m]
    z=S//total
    g=[x*z//B-y//total for x,y in zip(r,p)]
    return [1]+[round(F(k*Q,B))for k in r+g]
def grid():
    from random import Random
    rng=Random(257096)
    inner=[0,Q,-Q,-150*Q-Q//2,64*Q,-64*Q,10000*Q,-10000*Q]
    for n in range(1025):
        inner.append(-10000*Q+(20000*Q*n)//1024)
    for _ in range(768):
        inner.append(rng.randrange(-10000*Q,10000*Q+1))
    for _ in range(256):
        inner.append(rng.randrange(-400*Q,400*Q+1))
    edges=[-(1<<63),(1<<63)-1,-10000*Q-1,10000*Q+1]
    return sorted(set(inner+edges))

with tempfile.TemporaryDirectory(dir=".")as folder:
    obj,code,so=compile_local(args.deps,root/"history_flux_native.hepta",Path(folder).resolve())
    check(sha(so.read_bytes())=="fa54d23c1c97034ec4b5037e76c7e767e2d46e24f4a7845096c7fac687a969e0")
    func=C.CDLL(str(so.resolve())).flux96
    func.argtypes=[C.c_void_p,C.c_size_t]*2;func.restype=C.c_uint64
    check(obj.sha256=="deb1e7618a26335c60642f6840400d444134ab7d69ea44c4c0f4aa1b9fb6ea63")
    check(code.sha256=="2d7afa3690510331fd21434752cf0686830fc8d19ec516b2338c2cdf03f28453")
    check(code.exports==("flux96",)and code.implementation_sha256==NATIVE)
    previous=(root/"history_flux_q24.json").read_bytes()
    check(sha(previous)=="afb8cbaed7179929ccaac7c12aa6f0fde182ccf0354f9cc6b32fe929c3dfa72d")
    body=(root/"history_flux_u64.cpp").read_bytes()
    check(sha(body)=="da84009878dd322a324158ae95f741330ed1b8f17ec56ec4f2afd5f606dda1db")
    xs=grid()
    p=subprocess.run([str(args.portable.resolve())],capture_output=True,timeout=60,check=True,
        input=("".join(str(v)+"\n"for v in xs)).encode())
    check(sha(p.stdout)==json.loads(previous)["response_sha256"])
    accumulated=[]
    valid=0
    for u,row in zip(xs,p.stdout.splitlines(),strict=True):
        src=struct.pack("<q",u)+blob
        out=C.create_string_buffer(48)
        rc=func(src,len(src),out,48)
        check(rc in (0,1))
        got=[int(rc==0),*struct.unpack("<6q",out.raw)]
        check(got==ref(rows,u)==list(map(int,row.split())),"result differs")
        valid+=got[0]
        accumulated.append(" ".join(map(str,got))+"\n")
    check(sha("".join(accumulated).encode())==sha(p.stdout))
    # Deliberate invalid numerical examples, limited to our in-memory arrays.
    rejects=0
    def reject(data,n):
        global rejects
        out=C.create_string_buffer(b"-"*n,n)
        check(func(data,len(data),out,n)==1 and out.raw==b"-"*n)
        rejects+=1
    good=struct.pack("<q",0)+blob
    for v in (good[:-8],good+b"\0"*8):reject(v,48)
    for n in (40,56):reject(good,n)
    for i in (0,95):
        for j,z in ((0,150*(1<<48)+1),(1,B+1),(2,B//4-1),(2,11*B+1),(3,B+1),(4,B+1),(5,B+1)):
            a=bytearray(good)
            struct.pack_into("<Q",a,8+i*48+j*8,z)
            reject(bytes(a),48)
    high=bytearray(good)
    for i in range(96):struct.pack_into("<Q",high,8+i*48+16,11*B)
    reject(bytes(high),48)
    result=dict(checked_python_and_abi_files=len(list((Path(folder)/"hepta").rglob("*.py")))+4,
                compiler_files_sha256=HEPTA,implementation=NATIVE,source_sha256=sha((root/"history_flux_native.hepta").read_bytes()),
                source_lines=len((root/"history_flux_native.hepta").read_bytes().splitlines()),
                checked_core=obj.sha256,machine_code=code.sha256,elf_sha256=sha(so.read_bytes()),portable_cpp=sha(body),
                coefficient_table_sha256=sha(blob),source_header_sha256=sha(raw),response_sha256=sha(p.stdout),
                integer_points=valid,scalar_outputs=6*valid,domain_rejections=len(xs)-valid,
                shape_and_boundary_rejections=rejects,external_actions=0)
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
