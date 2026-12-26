import ctypes as ct
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import check

HERE = Path(__file__).resolve().parent
EXPORTS = (("decide", 1 << 20), ("batch", 1 << 20))
ABI = (ct.c_void_p, ct.c_uint64)*2
FLAGS = ["-std=c11", "-O3", "-fPIC", "-shared", "-Wall", "-Wextra", "-Werror", "-Wl,--build-id=none"]


def build(folder):
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_agent_contract import installation_manifest
    from hepta.hia_program_native import build_program_machine
    from hia_online.rn64.ldl.check import EXPECTED

    check(sys.byteorder == "little" and installation_manifest() == EXPECTED, "pinned compiler")
    compiler = subprocess.check_output(["cc", "--version"], text=True).splitlines()[0]
    records = dict(toolchain=EXPECTED, cc=compiler, flags=FLAGS)
    times, calls = {}, {}
    c, hia = folder/"c.so", folder/"hia.so"
    t = tick()
    subprocess.run(["cc", *FLAGS, "batch.c", "-o", str(c)], cwd=HERE, check=True)
    times["cc"] = elapsed(t)
    t = tick()
    program = assemble_program((HERE/"../direct_flight_closed/share.hia").read_text()+
                               (HERE/"batch.hia").read_text())
    times["assemble"] = elapsed(t)
    t = tick()
    built = build_program_machine(program, hia, linker="ld", foreign_buffer_exports=EXPORTS)
    times["native"] = elapsed(t)
    records["core"] = program.sha256
    for k, path in (("c", c), ("hia", hia)):
        t = tick()
        raw = path.read_bytes()
        records[k] = dict(sha256=sha256(raw).hexdigest(), size=len(raw))
        lib = ct.CDLL(str(path))
        for label in ("decide", "batch"):
            fn = getattr(lib, label)
            fn.argtypes, fn.restype = ABI, ct.c_uint64
            calls[k if label == "decide" else k+"_batch"] = fn
        if k == "c":
            calls["drive"] = lib.drive
            calls["drive"].argtypes = (ct.c_void_p,)+ABI+(ct.c_uint64,)*2
            calls["drive"].restype = ct.c_uint64
        times["load_"+k] = elapsed(t)
    check(records["hia"]["sha256"] == built["artifact_sha256"], "HIA image")
    return program, calls, records, times
