# Copyright 2027 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Bounded source validation/object linkage only. Never loads or calls the ELF."""
import argparse
import hashlib
import importlib.abc
import importlib.util
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import sys
import time
import traceback

COMMIT="f33d8da316de8fdf27b504371f1a5310997ff548"
HERE=Path(__file__).resolve().parent


def digest(raw): return hashlib.sha256(raw).hexdigest()


def describe(path):
    raw=path.read_bytes()
    return dict(bytes=len(raw),sha256=digest(raw))


def durable(path, raw):
    with path.open("xb") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    fd=os.open(str(path.parent),os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)


def main():
    parser=argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--toolchain",type=Path,required=True)
    parser.add_argument("--output-dir",type=Path,required=True)
    args=parser.parse_args()
    tc=args.toolchain.resolve(strict=True)
    out=args.output_dir.absolute()
    out.mkdir(exist_ok=False)
    started=time.monotonic()
    report=dict(schema="hepta.moment-bank-q29.build-preparation.v1",
        status="running",toolchain_commit=COMMIT,toolchain_root=str(tc),
        source_validation_only=True,scientific_execution_admitted=False,
        model_calls=0,reference_calls=0,head_calls=0,native_calls=0,
        target_elf_load_attempts=0,ctypes_dlopen_events=[],compiler_source_reads=[],commands=[])
    def alarm(signum,frame):raise TimeoutError("Build-only wall deadline")
    signal.signal(signal.SIGALRM,alarm);signal.setitimer(signal.ITIMER_REAL,80)
    resource.setrlimit(resource.RLIMIT_CPU,(60,60))
    resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,512*1024**2))
    try:
        selected=[key for key in os.environ if key.startswith("HEPTA_")]
        if selected:raise RuntimeError("Selected Hepta environment requires an explicit new preparation contract")
        report["hepta_environment_selectors_present"]=False
        head=subprocess.check_output(["git","-C",str(tc),"rev-parse","HEAD"],text=True,timeout=5).strip()
        if head!=COMMIT:raise ValueError("Different toolchain commit")
        if subprocess.check_output(["git","-C",str(tc),"status","--porcelain","--untracked-files=no"],timeout=5):
            raise ValueError("Tracked toolchain changes")
        names=subprocess.check_output(["git","-C",str(tc),"ls-files","-z","hepta","docs"],timeout=5).decode().split("\0")
        inventory={name:describe(tc/name) for name in names if name and (tc/name).is_file()}
        report["compiler_tracked_input_inventory"]=inventory
        source=HERE/"moment_bank_q29.core.json"
        for path in sorted(HERE.iterdir()):
            if path.is_file():durable(out/path.name,path.read_bytes())
        report["source_input"]=dict(path=str(source),**describe(source))
        consumed={}
        class SourceOnly(importlib.abc.SourceLoader):
            def __init__(self,fullname,path):self.fullname,self.path=fullname,path
            def get_filename(self,fullname):return str(self.path)
            def get_data(self,path):return Path(path).read_bytes()
            def get_code(self,fullname):
                rel=str(self.path.relative_to(tc))
                raw=self.path.read_bytes()
                if dict(bytes=len(raw),sha256=digest(raw))!=inventory.get(rel):raise ImportError("Unbound or changed compiler source")
                consumed[rel]=inventory[rel]
                return compile(raw,str(self.path),"exec",dont_inherit=True)
        class Finder(importlib.abc.MetaPathFinder):
            def find_spec(self,fullname,path=None,target=None):
                if fullname!="hepta" and not fullname.startswith("hepta."):return None
                stem=tc.joinpath(*fullname.split("."))
                candidate=stem/"__init__.py" if stem.is_dir() else stem.with_suffix(".py")
                if not candidate.is_file() or candidate.is_symlink():raise ImportError("Missing fixed compiler source: "+fullname)
                loader=SourceOnly(fullname,candidate)
                return importlib.util.spec_from_file_location(fullname,candidate,loader=loader,
                    submodule_search_locations=[str(stem)] if stem.is_dir() else None)
        def audit(event,arguments):
            if event=="ctypes.dlopen":
                requested=arguments[0] if arguments else None
                report["ctypes_dlopen_events"].append(dict(requested=requested,allowed=requested is None))
                if requested is not None:
                    report["target_elf_load_attempts"]+=1
                    raise PermissionError("No new ELF library loading in source/build preparation")
        sys.addaudithook(audit)
        sys.dont_write_bytecode=True
        sys.meta_path.insert(0,Finder())
        from hepta.hia_program import verify_program
        from hepta.hia_program_native import emit_program_machine,compile_program_machine
        program=verify_program(source.read_bytes())
        report["core_admission_pass"]=True
        report["canonical_core_sha256"]=program.sha256
        image=emit_program_machine(program,foreign_buffer_exports=(("moment_bank_q29",69473),))
        report["direct_emit_pass"]=True
        durable(out/"moment_bank_q29.o",image.object_bytes)
        durable(out/"moment_bank_q29.canonical.json",program.canonical_bytes)
        report["build"]=compile_program_machine(image,program=program,
            output=out/"moment_bank_q29.so",kind="shared",linker="ld",
            command_log=report["commands"],timeout_seconds=30)
        for name,expected in inventory.items():
            if describe(tc/name)!=expected:raise ValueError("Compiler input changed during preparation")
        report["compiler_source_reads"]=[dict(path=path,**desc) for path,desc in sorted(consumed.items())]
        report["compiler_source_only_loader"]=True
        report["compiler_input_final_identity_pass"]=True
        report["artifact"]=describe(out/"moment_bank_q29.so")
        report["status"]="built_not_executed"
    except BaseException as exc:
        report.update(status="failed",error_type=type(exc).__name__,error=str(exc),traceback=traceback.format_exc())
        raise
    finally:
        report["elapsed_seconds"]=time.monotonic()-started
        durable(out/"BUILD_PREPARATION.json",(json.dumps(report,indent=2,sort_keys=True)+"\n").encode())
        signal.setitimer(signal.ITIMER_REAL,0)
    print(json.dumps(dict(status=report["status"],head_calls=0,native_calls=0,artifact=report["artifact"])))


if __name__=="__main__":main()
