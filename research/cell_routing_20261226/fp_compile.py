"""Build an experimental standalone HIA fp64.* program and a numeric probe.

Only the 51 named operations in a source-pinned entry are specialised.
The HIA compiler emits the entire object, including all four arithmetic rules.
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

from fp_bootstrap import (COMPILER,FAMILY,OPS,REV,check,compile_bytes,digest,pinned)
from signed_build import PIN,assemble

ROOT = Path(__file__).resolve().parent
ENTRY = "e0d94026f42a5ceabafaaea22776d1806b13d908c36ff4ef34a68969ecd1ebbd"
SUM = "b7869848cc571c0c2ff7c11417b780c5f2902133b2de153883d17181fe69ab86"
MAP = {"signed_sum":"fp64.add","fp64_mul":"fp64.mul","fp64_div":"fp64.div"}


def replaced(text):
    frequency = Counter()
    def op(m):
        a,b,fn = m.groups()
        frequency[fn] += 1
        return MAP[fn]+"("+a+","+b+")"
    text = re.sub(r'call\((\w+),(\w+)\) \{"function":"(signed_sum|fp64_mul|fp64_div)"\}',
                  op,text)
    check(frequency=={"signed_sum":27,"fp64_mul":17,"fp64_div":7},"specializations")
    return text


def arithmetic():
    src = """hia-asm.v1 hepta.hia.program.v8 selfhost_elf
fn f0(v0:readbuf,v1:mutbuf,v2:mutbuf) -> (u32) effects(read,write,trap) entry(b0)
block b0(v0:readbuf,v1:mutbuf,v2:mutbuf)
  v3:u64 = const() {"value":0}
  v4:u64 = const() {"value":8}
  v5:u64 = call(v0,v3) {"function":"fp64_read"}
  v6:u64 = call(v0,v4) {"function":"fp64_read"}
"""
    for i,k in enumerate(OPS):
        x = 7+i*3
        src += f'  v{x}:u64 = {k}(v5,v6)\n'
        src += f'  v{x+1}:u64 = const() {{"value":{8*i}}}\n'
        src += f'  v{x+2}:u64 = call(v1,v{x+1},v{x}) {{"function":"fp64_put"}}\n'
    return src+'  v19:u32 = const() {"value":0}\n  ret(v19)\nend\n'


def entries(source):
    from hepta.hia_agent_assembly import assemble_program
    check(digest(source)==PIN and digest(ROOT/"sequence.hepta")==ENTRY and
          digest(ROOT/"signed_sum.hepta")==SUM,"program pin")
    full = assemble(source,"sequence.hepta")
    checked = assemble_program(full)
    check(checked.as_dict()["schema"]=="hepta.hia.program.v8","reference")
    raw = (ROOT/"sequence.hepta").read_text()
    block = source.read_text()
    io = block[block.index("fn fp64_read("):block.index("fn fp64_valid(")]
    check(len(re.findall("^fn ",io,flags=re.M))==2,"helpers")
    seq = (FAMILY+b"selfhost_elf\n"+replaced(raw.split("\n",1)[1]).encode()+io.encode())
    return {"sequence":seq,"arithmetic":(arithmetic()+io).encode()},checked.sha256


def emit(exe,source,out):
    from hepta.object_symbols import inspect_object_symbols
    from hepta.elf_shared_abi import inspect_owned_shared_elf
    out.mkdir(mode=0o700)
    (out/"input.hepta").write_bytes(source)
    result = compile_bytes(exe,source)
    print(out.name,result.returncode,len(result.stdout),result.stderr[:150],flush=True)
    check(not result.returncode and not result.stderr and result.stdout,"compile")
    symbols = inspect_object_symbols(result.stdout,"ELF64",62)
    check(symbols["defined"]==frozenset({"f0"}) and not symbols["undefined"],"symbols")
    obj = out/"cell.o"
    obj.write_bytes(result.stdout)
    linker = Path(shutil.which("ld")).resolve()
    lib = out/"kernel.so"
    subprocess.run([linker,"-m","elf_x86_64","-shared","-z","defs","-z","noexecstack",
                    "-z","relro","-z","now","--build-id=none","--hash-style=both",
                    obj,"-lc","-o",lib],check=True)
    inspect_owned_shared_elf(lib.read_bytes(),("f0",))
    assembly = subprocess.check_output(["objdump","-d",obj],text=True)
    names = re.findall(r"\b(addsd|subsd|mulsd|divsd)\b",assembly)
    count = Counter(names)
    for name,opcode in zip(OPS,("addsd","subsd","mulsd","divsd"),strict=True):
        check(count[opcode]==source.count(name.encode()+b"("),"operation count")
    return dict(source=digest(out/"input.hepta"),object=digest(obj),image=digest(lib),
                size=lib.stat().st_size,linker=digest(linker),instructions=count)


def run(tool,seed,source,build,out):
    pinned(tool,seed)
    boot = json.loads((build/"receipt.json").read_bytes())
    exe = build/"compiler2"
    check(boot["tool"]==REV and boot["seed"]==COMPILER and boot["images"]==[digest(exe)]*3 and
          boot["extension"]==digest(ROOT/"fp_bootstrap.py") and boot["ops"]==list(OPS),"compiler")
    check(boot["source"]==digest(build/"compiler.hepta"),"compiler source")
    sys.path.insert(0,str(tool))
    programs,raw = entries(source)
    out.mkdir(mode=0o700)
    results = {}
    for k,v in programs.items():
        rejected = compile_bytes(seed,v)
        check(rejected.returncode and not rejected.stdout,"stock accepted extension")
        a,b = [emit(exe,v,out/(k+str(i))) for i in range(2)]
        check(a==b,"repeat build")
        results[k] = a
    tests = []
    v = programs["arithmetic"]
    for wrong in (b"fp64.add(v5)",b"fp64.add(v5,v6,v5)",b"fp64.add(v0,v6)",
                  b"fp64.add(v5,v1)",b"fp64.other(v5,v6)"):
        change = v.replace(b"fp64.add(v5,v6)",wrong)
        r = compile_bytes(exe,change)
        check(change!=v and r.returncode!=0 and not r.stdout,"invalid operation")
        tests.append(r.returncode)
    pinned(tool,seed)
    result = dict(compiler=boot,builder=digest(Path(__file__)),inputs=[ENTRY,SUM,PIN],
                  stock_reference=raw,programs=results,invalid=tests,
                  machine_emitter="native HIA",experimental=True,active=False)
    (out/"images.json").write_text(json.dumps(result,sort_keys=True)+"\n")
    print(json.dumps(result,sort_keys=True))


if __name__=="__main__":
    run(*(Path(p).resolve() for p in sys.argv[1:]))
