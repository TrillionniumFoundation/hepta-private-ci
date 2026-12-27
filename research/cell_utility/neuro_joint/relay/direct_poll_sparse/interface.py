import ctypes as ct
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import subprocess,sys
from ..direct_repeated.study import check
from ..direct_poll_native.interface import build as original


HERE = Path(__file__).resolve().parent
FLAGS = ("-std=c11","-O3","-Wall","-Wextra","-Werror","-fPIC","-shared","-Wl,--build-id=none")
ABI = (ct.c_void_p,ct.c_size_t)*2
EXPECTED = dict(worker_sha256="8d08464e31ba29727d43aa6bff24d29facb17417bc112ce144abb7a051b5b93c",
                backend_sha256="ce622f4e903a9ec410c30d0dd49ff2c32dfc12226b6327c049afe4db60a41a80",
                catalog_sha256="5ad3e44808397b4f9994c54d44a988d376bb2a6b2aef3a83f3e36f3774268319")


def stamp():
    return perf_counter_ns(),process_time_ns()


def elapsed(t):
    return [now-before for now,before in zip(stamp(),t,strict=True)]


def build(folder):
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_agent_contract import installation_manifest
    from hepta.hia_program_native import build_program_machine
    check(sys.byteorder=="little" and installation_manifest()==EXPECTED,"pinned compiler")
    times,ops = {},{}
    metadata = dict(identity=EXPECTED,flags=FLAGS,cc=subprocess.check_output(
        ["cc","--version"],text=True).splitlines()[0],python=sys.version.split()[0])
    t = stamp()
    subprocess.run(["cc",*FLAGS,"next.c","-o",str(folder/"c.so")],cwd=HERE,check=True)
    times["cc"] = elapsed(t)
    t = stamp()
    program = assemble_program((HERE/"next.hepta").read_text())
    times["assemble"] = elapsed(t)
    metadata["program"] = program.sha256
    t = stamp()
    info = build_program_machine(program,folder/"hia.so",linker="ld",foreign_buffer_exports=(("choose",1<<20),))
    times["native"] = elapsed(t)
    for name in ("c","hia"):
        path = folder/(name+".so")
        binary = path.read_bytes()
        metadata[name] = dict(size=len(binary),sha256=sha256(binary).hexdigest())
        t = stamp()
        lib = ct.CDLL(str(path))
        ops["fast_"+name] = lib.choose
        times["load_"+name] = elapsed(t)
    check(metadata["hia"]["sha256"]==info["artifact_sha256"],"artifact")
    for name,routine in ops.items():
        routine.argtypes = ABI if name!="drive" else (ct.c_void_p,)+ABI+(ct.c_size_t,)*2
        routine.restype = ct.c_uint64
    return ops,metadata,times


def both(folder,reverse=False):
    routines,details,clock = {},{},{}
    versions = [("base",original),("changed",build)]
    for key,fn in (versions[::-1] if reverse else versions):
        d = folder/key
        d.mkdir()
        ops,details[key],clock[key] = fn(d)
        routines.update(ops)
    return routines,details,clock
