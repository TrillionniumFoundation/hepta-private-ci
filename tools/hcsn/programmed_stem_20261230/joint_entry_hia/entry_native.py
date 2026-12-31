"""Compile checked entry_transfer with the pinned HIA v9 backend."""
from contextlib import contextmanager
from pathlib import Path
import ctypes as ct
import os
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from entry_runtime import D, E, WORK, SCRATCH, check, sha, pinned, np
from entry_emit import program


@contextmanager
def build():
    source = program()
    if (D/"entry_transfer.hia").exists():
        check((D/"entry_transfer.hia").read_text()==source)
    SCRATCH.mkdir(exist_ok=True)
    previous, temp = os.environ.get("TMPDIR"), tempfile.tempdir
    try:
        with tempfile.TemporaryDirectory(dir=SCRATCH) as tmp:
            os.environ["TMPDIR"] = tempfile.tempdir = tmp
            pinned(E/"action_native/probe.py", "368e7154d0f027e7a6f65e5b1a042e5633f3322041801e33ac588ef3777a3c1a")
            pinned(E/"action_native/DEPENDENCIES.json", "d6ecf468c04549bd84317aa3c4704c6e490c1145746e41d26b6f6460e59ad7ad")
            sys.path.insert(0,str(E/"action_native"))
            from probe import prepare
            _, backend = prepare((WORK/"deps").resolve())
            from hepta import hia_agent_assembly as asm
            ir = asm.assemble_program(source)
            obj = backend.emit_program_machine(ir, foreign_buffer_exports=(("advance",65536),("enter",65536)))
            libpath = Path(tmp)/"kernel.so"
            backend.compile_program_machine(obj, program=ir, output=libpath, linker="ld")
            library = ct.CDLL(str(libpath))
            fn = library.advance
            fn.argtypes = [ct.c_void_p,ct.c_size_t]*3
            fn.restype = ct.c_uint64
            receipt = dict(source=sha(source.encode()), ir=ir.sha256, obj=sha(obj.object_bytes),
                           elf=sha(libpath.read_bytes()), object_bytes=len(obj.object_bytes))
            direct = library.enter
            direct.argtypes = fn.argtypes
            direct.restype = fn.restype
            yield fn, direct, receipt
    finally:
        tempfile.tempdir = temp
        if previous is None:
            os.environ.pop("TMPDIR",None)
        else:
            os.environ["TMPDIR"] = previous
