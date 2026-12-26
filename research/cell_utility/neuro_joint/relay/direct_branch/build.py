import ctypes
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

from ..direct_moments.replay import delta,tick
from ..model import check


HERE = Path(__file__).resolve().parent
EXPORTS = (("count_events",4096),)


class Native:
    def __init__(self,path):
        self.lib = ctypes.CDLL(str(path))
        self.f = self.lib.count_events
        self.f.argtypes = [ctypes.c_void_p,ctypes.c_uint64]*3
        self.f.restype = ctypes.c_uint32

    def invoke(self,bits,labels,initial):
        dst = ctypes.create_string_buffer(initial,len(initial))
        status = self.f(bits,len(bits),labels,len(labels),dst,len(dst))
        return status,dst.raw

    def __call__(self,bits,labels):
        size,result = self.invoke(bits,labels,bytes(8))
        check(size==8,"count kernel")
        return result


def build(folder):
    start = tick()
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_agent_contract import installation_manifest
    from hepta.hia_program_native import build_program_machine
    from hia_online.rn64.ldl.check import EXPECTED
    check(installation_manifest()==EXPECTED and sys.byteorder=="little","toolchain")
    src = (HERE/"count.hia").read_text()
    ready = tick()
    program = assemble_program(src)
    assembled = tick()
    h = folder/"count_hia.so"
    result = build_program_machine(program,h,linker="ld",foreign_buffer_exports=EXPORTS)
    generated = tick()
    raw = h.read_bytes()
    check(sha256(raw).hexdigest()==result["artifact_sha256"],"machine")
    hia = dict(core=program.sha256,toolchain=EXPECTED,image=result["artifact_sha256"],bytes=len(raw))
    c = folder/"count_c.so"
    flags = ["-std=c11","-O3","-fPIC","-shared","-Wall","-Wextra","-Werror","-Wl,--build-id=none"]
    compiler = subprocess.check_output(["cc","--version"],text=True).splitlines()[0]
    before_c = tick()
    subprocess.run(["cc",*flags,"count.c","-o",str(c)],cwd=HERE,check=True)
    compiled = tick()
    data = c.read_bytes()
    native = dict(flags=flags,compiler=compiler,bytes=len(data),image=sha256(data).hexdigest())
    kernels = {"hia":Native(h),"c":Native(c)}
    clocks = dict(setup=delta(start,ready),assembly=delta(ready,assembled),hia=delta(assembled,generated),
                  c=delta(before_c,compiled),total=delta(start,tick()))
    return kernels,program,dict(hia=hia,c=native),clocks
