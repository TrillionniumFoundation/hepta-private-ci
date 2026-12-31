"""Assemble the signed observation kernel with the existing HIA v9 backend."""
from contextlib import contextmanager
from pathlib import Path
import ctypes as ct
import os
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from premise import D, E, WORK, SCRATCH, WIDTH, LIMBS, check, sha, pinned, np, validate
from kernel import program, OUT_WORDS


@contextmanager
def build(payload, bits=None):
    validate(payload)
    if bits is None:
        source, width = program(), OUT_WORDS
    else:
        from projection import program as approximate, OUT_WORDS as width
        source = approximate(bits)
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
            obj = backend.emit_program_machine(ir, foreign_buffer_exports=(("observe",4096),))
            libpath = Path(tmp)/"kernel.so"
            backend.compile_program_machine(obj, program=ir, output=libpath, linker="ld")
            library = ct.CDLL(str(libpath))
            fn = library.observe
            fn.argtypes = [ct.c_void_p,ct.c_size_t]*3
            fn.restype = ct.c_uint64
            receipt = dict(source=sha(source.encode()), ir=ir.sha256, obj=sha(obj.object_bytes),
                           elf=sha(libpath.read_bytes()), object_bytes=len(obj.object_bytes))
            live = True
            def run(x):
                check(live, "closed")
                check(type(x) is np.ndarray and x.dtype==np.int8 and x.ndim==2)
                check(0<len(x)<=32768 and 1<=x.shape[1]<=128)
                v = x.copy(order="C")
                check(np.all(np.abs(v)==1))
                stream = (v>0).astype("<u8")
                n = stream.shape[1]*8
                out = np.empty((len(x),width),"<u8")
                src,dst = stream.ctypes.data, out.ctypes.data
                for i in range(len(x)):
                    check(fn(payload,len(payload),src+n*i,n,dst+width*8*i,width*8)==0, "native")
                return out
            try:
                yield run, receipt
            finally:
                live = False
    finally:
        tempfile.tempdir = temp
        if previous is None:
            os.environ.pop("TMPDIR",None)
        else:
            os.environ["TMPDIR"] = previous
