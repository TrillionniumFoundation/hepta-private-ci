"""Rebuild the two-bit dispatch program using a pinned HIA assembler."""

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
SOURCE=HERE/"choose.hia"
LOCK=HERE/"build_choose_v1.json"


def build(folder,compiler):
    manifest=json.loads(rederive.INPUTS.read_text())
    if manifest["commit"]!=ex.PIN:
        raise ValueError("compiler")
    rederive.verify(compiler,manifest["files"])
    sys.path.insert(0,str(compiler.resolve()))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import compile_program_machine,emit_program_machine
    program=assemble_program(SOURCE.read_bytes())
    image=emit_program_machine(program)
    if image.exports!=("choose",):
        raise ValueError("export")
    folder.mkdir(mode=0o700,parents=True)
    library=folder/"choose.so"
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


class Dispatch:
    def __init__(self,path,record=None):
        record=json.loads(LOCK.read_text()) if record is None else record
        if (
            record["compiler"]!=ex.PIN or record["source"]!=ex.sha(SOURCE)
            or record["library"]!=ex.sha(path/"choose.so")
        ):
            raise ValueError("unexpected program")
        self.step=c.CDLL(str((path/"choose.so").resolve())).choose
        self.step.argtypes=[c.c_uint32]*4
        self.step.restype=c.c_uint32


def encode(rule):
    if not rule[0] and len(rule)==2:
        x=[i for i in range(16) if i.bit_count()<=2].index(rule[1])
        return x,rule[1].bit_count()
    if rule[0] not in (1,2) or len(rule)!=5:
        raise ValueError("tree")
    choices=[0,1,2,4,8,16]
    index=sum(choices.index(m)<<(3*j) for j,m in enumerate(rule[1:]))
    return 11+(rule[0]-1)*4096+index,1+int(bool(index))


def reference(rule,f,t):
    if not rule[0]:
        return 65535 if f or t else 256*rule[1].bit_count()+rule[1]*16
    if f<2:
        return 65535 if t else 256+(rule[0] if f==0 else 0)
    m=rule[f-1]
    if m==16:
        return 512+(12 if t==2 else 4*rule[0]+(3-rule[0] if t==0 else 0))
    return 65535 if t else 256*(1+int(m!=0))+4*rule[0]+16*m


def check(dest,record):
    import check_prices
    gate=Dispatch(dest,record)
    catalog={encode(k):k for k in check_prices.programs("J2")}
    if len(catalog)!=2603:
        raise ValueError("decision code")
    accepted=denied=0
    for i in range(8204):
        for fee in range(3):
            r=catalog.get((i,fee))
            for f in range(6):
                for t in range(3):
                    expected=65535 if r is None else reference(r,f,t)
                    actual=gate.step(i,fee,f,t)
                    if actual!=expected:
                        raise ArithmeticError((i,fee,f,t,r,expected,actual))
                    accepted+=int(actual!=65535)
                    denied+=int(actual==65535)
    return dict(accepted=accepted,denied=denied,trees=len(catalog),cases=accepted+denied)


if __name__=="__main__":
    from holdout import save
    p=argparse.ArgumentParser()
    p.add_argument("folder",type=Path)
    p.add_argument("compiler",type=Path)
    os.umask(0o077)
    args=p.parse_args()
    out=build(args.folder,args.compiler)
    note=check(args.folder,out)
    print(save(args.folder/"build_choose.json",out),save(args.folder/"cases.json",note),flush=True)
