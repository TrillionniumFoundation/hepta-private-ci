"""Same verified HIA assembler and native object emitter as the frozen reader."""
from pathlib import Path
from contextlib import contextmanager
import ctypes as ct
import sys
import os
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from transition import ROOT, OLD, SCRATCH, ref, np, expand, check, emit, sha
from compute import Native as Baseline
from measure import decide
from proof import budget


@contextmanager
def workspace():
    SCRATCH.mkdir(exist_ok=True)
    old_temp, old_env = tempfile.tempdir, os.environ.get("TMPDIR")
    try:
        with tempfile.TemporaryDirectory(dir=SCRATCH) as path:
            os.environ["TMPDIR"] = tempfile.tempdir = path
            sys.path.insert(0, str(ROOT.parent / "action_native"))
            from probe import prepare
            _, machine = prepare((ref.W / "deps").resolve())
            from hepta import hia_agent_assembly
            yield (Path(path), hia_agent_assembly, machine)
    finally:
        tempfile.tempdir = old_temp
        if old_env is None:
            os.environ.pop("TMPDIR", None)
        else:
            os.environ["TMPDIR"] = old_env


class Kernel:
    def __init__(self, context, packet, unroll=8):
        path, asm, machine = context
        self.data = expand(packet)
        start = time.perf_counter_ns()
        source = emit(unroll) if unroll else """hia-asm.v2 hepta.hia.program.v9 overhead

fn bank(w:readbuf,u:readbuf,d:mutbuf) -> (u32) effects(read,write,trap) entry(init)
block init(*)
  v:u32 = const 0
  ret(v)
end
"""
        ir = asm.assemble_program(source)
        middle = time.perf_counter_ns()
        obj = machine.emit_program_machine(ir, foreign_buffer_exports=(("bank", 4096),))
        dest = path / ("step" + str(unroll) + ".so")
        machine.compile_program_machine(obj, program=ir, output=dest, linker="ld")
        self.lib = ct.CDLL(str(dest))
        self.entry = self.lib.bank
        self.entry.argtypes = [ct.c_void_p, ct.c_size_t]*3
        self.entry.restype = ct.c_uint64
        end = time.perf_counter_ns()
        self.setup_ns = dict(assemble=middle-start, emit_link_load=end-middle)
        self.receipt = dict(source=sha(source.encode()), ir=ir.sha256, obj=sha(obj.object_bytes),
                            object_bytes=len(obj.object_bytes), elf=sha(dest.read_bytes()))

    def run(self, packed):
        check(packed.dtype == np.dtype("<u8") and packed.flags.c_contiguous and
              packed.ndim == 2 and packed.shape[1] in (70, 102, 134))
        width = packed.shape[1]*8
        out = np.zeros((len(packed), 52), "<u8")
        source, target = packed.ctypes.data, out.ctypes.data
        call = self.entry
        for i in range(len(packed)):
            check(call(self.data, 768, source+i*width, width, target+i*416, 416) == 0)
        return out
