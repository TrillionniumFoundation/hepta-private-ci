"""Pinned HIA compilation and typed, private test buffers for BFCL."""
import ctypes
from pathlib import Path
import struct
import subprocess
import sys

import numpy as np
from scipy import sparse

from corpus import digest
from hia_source import DIM, MAX_FRAME, Q, generate, tag

COMPILER = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
REVISION = "f33d8da316de8fdf27b504371f1a5310997ff548"


def check(ok, why):
    if not ok:
        raise ValueError(why)


def compile_head(root, compiler, out, lanes, *, generator=generate):
    def git(*cmd):
        return subprocess.check_output(["git", "-C", str(root), *cmd], text=True).strip()
    check(git("rev-parse", "HEAD") == REVISION, "source revision")
    check(not git("status", "--porcelain", "--untracked-files=no"), "source drift")
    sys.path.insert(0, str(root.resolve()))
    from hepta.hia_agent_assembly import assemble_program, render_assembly
    from hepta.object_symbols import inspect_object_symbols
    from hepta.elf_shared_abi import inspect_owned_shared_elf
    import hepta
    check(Path(hepta.__file__).resolve().parent == root.resolve()/"hepta", "package")
    raw = generator(lanes)
    value = assemble_program(raw).as_dict()
    check(value["functions"][0]["name"] == "f0", "entry point")
    value["module"] = "selfhost_elf"
    wire = render_assembly(value).encode()
    check(digest(compiler.read_bytes()) == COMPILER, "compiler identity")
    result = subprocess.run([str(compiler.resolve())], input=wire, env={"PATH": ""},
                            capture_output=True, timeout=30)
    check(result.returncode == 0 and not result.stderr, f"compiler refused: {result.returncode}")
    check(digest(compiler.read_bytes()) == COMPILER, "compiler drift")
    symbols = inspect_object_symbols(result.stdout, "ELF64", 62)
    check(symbols["defined"] == frozenset(["f0"]) and not symbols["undefined"], "symbols")
    obj, target = out/f"head{lanes}.o", out/f"head{lanes}.so"
    check(not target.exists(), "fresh output")
    with obj.open("xb") as f:
        f.write(result.stdout)
    subprocess.run(["ld", "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
                    "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both",
                    str(obj), "-o", str(target)], check=True, timeout=30)
    artifact = target.read_bytes()
    inspect_owned_shared_elf(artifact, ("f0",))
    return Native(target), dict(lanes=lanes, compiler=COMPILER, toolchain=REVISION,
                                source=digest(raw), wire=digest(wire), object=digest(result.stdout),
                                artifact=digest(artifact), bytes=len(artifact))


class Native:
    def __init__(self, path):
        self.lib = ctypes.CDLL(str(path.resolve()))
        self.invoke = self.lib.f0
        self.invoke.argtypes = [ctypes.c_void_p, ctypes.c_uint64]*3
        self.invoke.restype = ctypes.c_uint64

    def call(self, frame, capacity):
        check(len(frame) <= MAX_FRAME and 0 <= capacity <= MAX_FRAME, "host frame")
        source = ctypes.create_string_buffer(frame)
        out = ctypes.create_string_buffer(b"\xa5"*(capacity+8))
        scratch = ctypes.create_string_buffer(1)
        status = self.invoke(source, len(frame), out, capacity, scratch, 0)
        check(out.raw[capacity:capacity+8] == bytes([165])*8, "output guard")
        check(source.raw[:-1] == frame, "input changed")
        return status, out.raw[:capacity]


def quantize(a):
    check(np.isfinite(a).all() and np.max(np.abs(a), initial=0) <= 8, "out of range")
    return np.rint(a*Q).astype(np.int64)


def rows(z):
    x = z.copy().tocsr()
    x.sum_duplicates()
    x.sort_indices()
    x.data = quantize(x.data)
    x.eliminate_zeros()
    check(x.shape[1] == DIM-1 and 0 < x.shape[0] <= 4096 and
          (not x.nnz or np.max(np.abs(x.data)) <= Q), "feature profile")
    return sparse.hstack([x, np.full((x.shape[0], 1), Q, dtype=np.int64)], format="csr")


def body(x):
    entries = np.empty((x.nnz, 2), dtype="<u4")
    entries[:, 0] = x.indices
    entries[:, 1] = x.data+Q
    return entries.tobytes()


def weights(w, lanes):
    check(w.shape == (DIM-1, 78), "fixed BFCL model")
    q = quantize(w)
    q = np.pad(q, ((0, 1), (0, (-q.shape[1]) % lanes)))
    return q, [(q[:, i:i+lanes]+8*Q).astype("<u4").tobytes()
               for i in range(0, q.shape[1], lanes)]


def frames(x, lanes, chunks):
    suffix = body(x)
    h = struct.pack("<4sIII", tag(lanes), x.shape[0], x.nnz, DIM)
    return [h+part+suffix for part in chunks]


def integer(x, q):
    a = x @ q
    return np.sign(a)*(np.abs(a)//Q)


def execute(kernel, inputs, count, lanes):
    width = count*lanes*8
    blocks = []
    for frame in inputs:
        code, out = kernel.call(frame, width)
        check(code == 0, f"native status {code}")
        blocks.append(np.frombuffer(out, dtype="<i8").reshape(count, lanes))
    return np.hstack(blocks)
