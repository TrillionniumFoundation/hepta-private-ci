"""HIA gate for two, three, or four half-units per paired request."""

import argparse
import ctypes as c
import json
import os
from pathlib import Path
import sys

import executable as ex
import native_heads
import rederive

HERE=Path(__file__).resolve().parent
SOURCE=HERE/"capacity_pick.hia"
LOCK=HERE/"build_v1.json"


def build(folder,compiler):
    manifest=json.loads(rederive.INPUTS.read_text())
    if manifest["commit"]!=ex.PIN:
        raise ValueError("compiler")
    rederive.verify(compiler,manifest["files"])
    sys.path.insert(0,str(compiler.resolve()))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import compile_program_machine,emit_program_machine
    program=assemble_program(SOURCE.read_bytes())
    image=emit_program_machine(program,foreign_buffer_exports=(("capacity_pick",664),))
    if image.exports!=("capacity_pick",):
        raise ValueError("export")
    folder.mkdir(mode=0o700)
    library=folder/"capacity_pick.so"
    result=compile_program_machine(image,program=program,output=library,linker="ld")
    if not result["ok"]:
        raise RuntimeError("linkage")
    for name,module in tuple(sys.modules.items()):
        if name=="hepta" or name.startswith("hepta."):
            rel=str(Path(module.__file__).resolve(strict=True).relative_to(compiler.resolve()))
            if rel not in manifest["files"]:
                raise ValueError("unexpected module")
    rederive.verify(compiler,manifest["files"])
    locked=dict(
        compiler=ex.PIN,source=ex.sha(SOURCE),object=image.sha256,
        text=result["machine_text_sha256"],bytes=len(image.text_bytes),
        linker=result["toolchain"]["version"],library=ex.sha(library),
        size=library.stat().st_size,steps=ex.sha(native_heads.LOCK),
    )
    if LOCK.exists() and locked!=json.loads(LOCK.read_text()):
        raise ValueError("nonidentical program")
    return locked


class Gate:
    def __init__(self,folder,half_units,locked=None):
        if locked is None:
            locked=json.loads(LOCK.read_text())
        path=folder/"capacity_pick.so"
        if (
            locked["compiler"]!=ex.PIN or locked["source"]!=ex.sha(SOURCE)
            or locked["library"]!=ex.sha(path) or locked["steps"]!=ex.sha(native_heads.LOCK)
        ):
            raise ValueError("library pin")
        ex.valid(half_units)
        self.half=half_units
        self.pick=c.CDLL(str(path.resolve())).capacity_pick
        self.pick.argtypes=[c.c_char_p,c.c_uint64,c.c_uint32,c.c_uint32,c.c_uint64,c.c_uint32]
        self.pick.restype=c.c_uint64

    def admit(self,raw,root,rank,counts):
        ex.valid(root,rank)
        if type(raw) is not bytes or len(raw)!=664:
            raise ValueError("reservation bytes")
        return self.pick(raw,664,root,rank,ex.pack(counts),self.half)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("folder",type=Path)
    p.add_argument("compiler",type=Path)
    os.umask(0o077)
    print(json.dumps(build(**vars(p.parse_args())),sort_keys=True))
