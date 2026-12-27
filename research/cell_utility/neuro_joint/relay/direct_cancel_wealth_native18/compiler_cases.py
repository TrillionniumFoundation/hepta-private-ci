"""Compare the original branch lists with small constant-argument examples."""
import ctypes as C
import json,os,subprocess
from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory
import hia_residual_probe as compiler
from . import rejected,generate
from ..direct_repeated.study import check


def tiny(n):
    lines = ["hia-asm.v1 hepta.hia.program.v8 hepta_branch_example",
             "fn f0(input:readbuf,output:mutbuf,scratch:mutbuf) -> (u32) effects(read,write,trap) entry(entry)",
             "block entry(input:readbuf,output:mutbuf,scratch:mutbuf)",
             "  len:usize = buffer.len(input)",
             '  zero:usize = const() {"value":0}',
             "  empty:bool = compare.eq(len,zero)"]
    names = [f"a{j}" for j in range(n)]
    for j,k in enumerate(names):
        lines.append(f'  {k}:u64 = const() {{"value":{j+1}}}')
    lines.append("  branch empty sum("+",".join(names)+") other()")
    lines.append("block sum("+",".join(f"p{j}:u64" for j in range(n))+")")
    value = "p0"
    for j in range(1,n):
        lines.append(f"  v{j}:u64 = int.add.wrap({value},p{j})")
        value = "v"+str(j)
    lines.extend(['  answer:u32 = int.cast('+value+') {"mode":"wrap"}',"  ret(answer)",
                  "block other()", '  alt:u32 = const() {"value":0}',"  ret(alt)","end"])
    return ("\n".join(lines)+"\n").encode()


def probe():
    _,compiler_bytes,_ = compiler.pinned_source(*(Path(os.environ[k]).resolve()
                                                 for k in ("CHAIN","TOOL","CCHIA")))
    rows = {"original":rejected.source(),"released":generate.source()}
    for n in (6,15,16,17,19,22):
        rows[str(n)] = tiny(n)
    reports = {}
    for key,data in rows.items():
        entry = dict(bytes=len(data),source=sha256(data).hexdigest())
        with TemporaryDirectory() as tmp:
            try:
                library,info = compiler.build_kernel(data,compiler_bytes,Path(tmp))
                entry["code"] = 0
                if key.isdigit():
                    f = C.CDLL(str(library)).f0
                    f.argtypes = [C.c_void_p,C.c_uint64]*3
                    f.restype = C.c_uint64
                    buffers = [C.create_string_buffer(1) for _ in range(3)]
                    result = f(buffers[0],0,buffers[1],1,buffers[2],1)
                    n = int(key)
                    check(result==n*(n+1)//2 and f(buffers[0],1,buffers[1],1,buffers[2],1)==0,"sum")
                    entry["empty"] = result
            except subprocess.CalledProcessError as exc:
                entry.update(code=exc.returncode,stdout=len(exc.stdout or b""),stderr=len(exc.stderr or b""))
        reports[key] = entry
    return reports


if __name__=="__main__":
    print(json.dumps(probe(),sort_keys=True,separators=(",",":")))
