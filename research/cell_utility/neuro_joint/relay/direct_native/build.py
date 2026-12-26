"""Assemble HIA byte operations and compile native images in a caller-owned temporary directory."""
import ctypes
from hashlib import sha256
from pathlib import Path
import subprocess
from time import perf_counter_ns

from ..model import check


HERE = Path(__file__).resolve().parent
EXPORTS = (("sparse",1<<20),)
ABI = (ctypes.c_void_p,ctypes.c_uint64)*4


def read(n):
    lines = [f"fn read{n}(b:readbuf,i:usize) -> (u64) effects(read,trap) entry(entry)",
             "block entry(b:readbuf,i:usize)","  zero:u64 = const() {\"value\":0}"]
    last = "zero"
    for j in range(n):
        lines += [f'  k{j}:usize = const() {{"value":{j}}}',
                  f'  p{j}:usize = int.add.wrap(i,k{j})',
                  f'  v{j}:u8 = buffer.load(b,p{j})',
                  f'  a{j}:u64 = int.cast(v{j}) {{"mode":"wrap"}}',
                  f'  d{j}:u64 = const() {{"value":{8*j}}}',
                  f'  y{j}:u64 = int.shl.checked(a{j},d{j})',
                  f'  z{j}:u64 = bit.or({last},y{j})']
        last = f"z{j}"
    return "\n".join(lines+[f"  ret({last})","end",""])


def write():
    lines = ["fn write8(b:mutbuf,i:usize,z:u64) -> (u32) effects(write,trap) entry(entry)",
             "block entry(b:mutbuf,i:usize,z:u64)"]
    for j in range(8):
        lines += [f'  k{j}:usize = const() {{"value":{j}}}',
                  f'  p{j}:usize = int.add.wrap(i,k{j})',
                  f'  d{j}:u64 = const() {{"value":{8*j}}}',
                  f'  y{j}:u64 = int.shr.checked(z,d{j})',
                  f'  a{j}:u8 = int.cast(y{j}) {{"mode":"wrap"}}',
                  f'  _ = buffer.store(b,p{j},a{j})']
    return "\n".join(lines+['  done:u32 = const() {"value":0}',"  ret(done)","end",""])


def source():
    return "\n".join(["hia-asm.v1 hepta.hia.program.v8 sparse_gradient_128_v1",read(2),read(4),read(8),write(),(HERE/"sparse.hia").read_text()])


def assemble(path):
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import build_program_machine
    from hepta.hia_agent_contract import installation_manifest
    from hia_online.rn64.ldl.check import EXPECTED
    check(installation_manifest()==EXPECTED,"toolchain")
    start = perf_counter_ns()
    code = source()
    program = assemble_program(code)
    middle = perf_counter_ns()
    built = build_program_machine(program,path,linker="ld",foreign_buffer_exports=EXPORTS)
    end = perf_counter_ns()
    raw = path.read_bytes()
    check(sha256(raw).hexdigest()==built["artifact_sha256"],"machine")
    info = dict(toolchain=EXPECTED,source=sha256(code.encode()).hexdigest(),
                core=program.sha256,image=built["artifact_sha256"],size=len(raw))
    return program,info,dict(assembly=middle-start,machine=end-middle)


def compile_c(path):
    flags = ["-std=c11","-O3","-fPIC","-shared","-Wall","-Wextra","-Werror","-Wl,--build-id=none"]
    compiler = subprocess.check_output(["cc","--version"],text=True).splitlines()[0]
    start = perf_counter_ns()
    subprocess.run(["cc",*flags,"sparse.c","-o",str(path)],cwd=HERE,check=True)
    elapsed = perf_counter_ns()-start
    raw = path.read_bytes()
    return dict(compiler=compiler,flags=flags,image=sha256(raw).hexdigest(),size=len(raw)),elapsed


def entry(path):
    lib = ctypes.CDLL(str(path))
    call = lib.sparse
    call.argtypes = ABI
    call.restype = ctypes.c_uint64
    return call
