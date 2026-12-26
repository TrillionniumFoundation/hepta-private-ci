"""Load the joint allocation and causal execution libraries from a pinned build."""

import argparse
import ctypes
import json
import os
import struct
import sys
from pathlib import Path

import executable as ex
import rederive

HERE = Path(__file__).resolve().parent
LOCK = HERE / "build_joint_v1.json"


def images():
    record = json.loads(LOCK.read_text())
    if record["compiler"] != ex.PIN:
        raise ValueError("compiler")
    return record["entries"]


def build(dest, compiler):
    manifest = json.loads(rederive.INPUTS.read_text())
    if manifest["commit"] != ex.PIN:
        raise ValueError("compiler pin")
    rederive.verify(compiler, manifest["files"])
    sys.path.insert(0, str(compiler.resolve()))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import compile_program_machine, emit_program_machine

    dest.mkdir(mode=0o700)
    summary = {}
    for name, item in images().items():
        source = HERE / (name + ".hia")
        obj = assemble_program(source.read_bytes())
        exports = ((name, 664),) if name == "reserve" else ()
        image = emit_program_machine(obj, foreign_buffer_exports=exports)
        if (
            image.sha256 != item["object"] or len(image.text_bytes) != item["bytes"]
            or image.exports != (name,)
        ):
            raise ValueError("wrong target")
        output = dest / (name + ".so")
        result = compile_program_machine(image, program=obj, output=output, linker="ld")
        if not result["ok"] or ex.sha(output) != item["library"]:
            raise ValueError("different linkage")
        summary[name] = {
            "source": ex.sha(source), "machine_text": result["machine_text_sha256"],
            "library": ex.sha(output), "size": output.stat().st_size,
            "linker": result["toolchain"]["version"],
        }
    root = compiler.resolve()
    for name, module in tuple(sys.modules.items()):
        if name == "hepta" or name.startswith("hepta."):
            rel = str(Path(module.__file__).resolve(strict=True).relative_to(root))
            if rel not in manifest["files"]:
                raise ValueError("unlisted source")
    rederive.verify(compiler, manifest["files"])
    return summary


def pack(table):
    if len(table) != 4 or any(len(row) != 83 for row in table):
        raise ValueError("layout")
    integers = [x for row in table for x in row]
    if any(type(x) is not int or x not in range(65536) for x in integers):
        raise ValueError("counter")
    return struct.pack("<332H", *integers)


class Native:
    def __init__(self, folder):
        for name, locked in images().items():
            lib = folder / (name + ".so")
            if ex.sha(lib) != locked["library"]:
                raise ValueError("library")
            entry = getattr(ctypes.CDLL(str(lib.resolve())), name)
            if name == "reserve":
                entry.argtypes = [
                    ctypes.c_char_p, ctypes.c_uint64, ctypes.c_uint32,
                    ctypes.c_uint32, ctypes.c_uint64,
                ]
                entry.restype = ctypes.c_uint64
                self.pick = entry
            else:
                entry.argtypes = [ctypes.c_uint32] * 4
                entry.restype = ctypes.c_uint32
                self.branch = entry

    def admit(self, raw, root, rank, counts):
        ex.valid(root, rank)
        if type(raw) is not bytes or len(raw) != 664:
            raise ValueError("reservation bytes")
        return self.pick(raw, 664, root, rank, ex.pack(counts))

    def step(self, j, held, first, second):
        ex.valid(j, held, first, second)
        return self.branch(j, held, first, second)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("dest", type=Path)
    p.add_argument("compiler", type=Path)
    os.umask(0o077)
    print(json.dumps(build(**vars(p.parse_args())), indent=2))
