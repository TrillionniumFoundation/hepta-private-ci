"""Build both frozen temporal kernels and the two new bounded learning entries."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
import traceback

from generate_new import PINS,render
REVISION="ef784f65c50bcc3c72ffffbb715caadcf0f96b44"
B3_SHA="8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a"
DRIVER_SHA="09160d19c49d537af90df8f22e9649699e5b40f8bcade96556c4ed5cc62c800d"
MODULES=("temporal_be_q24","temporal_be_vjp_q16","terminal_loss_adjoint_q16","shared_drive_update_q12")
SOURCES=("build.py","generate_new.py","native_runtime.py","reference.py","controls.py","verify_loop.py",
    "CONTRACT_ZH.md","DESIGN_RATIONALS.json","derive_bounds.py","PREFLIGHT_CORRECTION.json",
    "pinned/ORIGIN.json",*("pinned/"+name for name in PINS))
def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def require(ok,message):
    if not ok:raise ValueError(message)
def write(path,value):
    with Path(path).open("x") as stream:
        json.dump(value,stream,indent=2,sort_keys=True,allow_nan=False);stream.write("\n")
def source_manifest(source):
    return {name:sha(source/name) for name in SOURCES}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler-root",required=True,type=Path)
    parser.add_argument("--bootstrap",required=True,type=Path)
    parser.add_argument("--recovery-receipt",required=True,type=Path)
    parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args();source=Path(__file__).resolve().parent;out=args.output.resolve()
    out.mkdir(parents=True,exist_ok=False);started=time.perf_counter_ns()
    report={"schema":"hepta.native-shared-drive-build.v1","status":"FAIL","modules":{}}
    try:
        frozen=source_manifest(source)
        for name in SOURCES:
            target=out/"source_snapshot"/name;target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(source/name,target)
        recovery=json.loads(args.recovery_receipt.read_text())
        require(recovery["status"]=="PASS" and recovery["compiler_revision"]==REVISION,"fixed compiler recovery")
        compiler_pins=recovery["source_manifest"]
        require(all(sha(args.compiler_root/name)==v for name,v in compiler_pins.items()),"compiler export changed")
        require(sha(args.bootstrap)==B3_SHA and args.bootstrap.stat().st_size==679927,"B3 identity")
        require(sha(args.compiler_root/"tools/qualify_hia_selfhost.py")==DRIVER_SHA,"compiler driver")
        require(all(sha(source/"pinned"/name)==v for name,v in PINS.items()),"frozen dependency")
        write(out/"BUILD_INPUT.json",{"argv":sys.argv,"source_files":frozen,"compiler_revision":REVISION,
            "B3_sha256":B3_SHA,"driver_sha256":DRIVER_SHA,"compiler_source_export":compiler_pins,
            "compiler_recovery_receipt_sha256":sha(args.recovery_receipt),"pre_registered_contract_revision":"94af7e86b3cd86ae6a217aca19eb4645d5b4a128"})
        sys.dont_write_bytecode=True;sys.path.insert(0,str(args.compiler_root.resolve()))
        from hepta.hia_agent_assembly import assemble_program
        from tools.qualify_hia_selfhost import compile_stage,inspect_selfhost_object
        for name in MODULES:
            existing=name in MODULES[:2]
            raw=(source/"pinned"/(name+".hepta")).read_bytes() if existing else render(name).encode()
            (out/(name+".hepta")).write_bytes(raw)
            program=assemble_program(raw).as_dict();entry=program["functions"][0]
            require(program["module"]==name and entry["name"]=="f0","module identity")
            require(entry["returns"]==["u32"] and [p["type"] for p in entry["params"]]==["readbuf","mutbuf","mutbuf"],"ABI")
            prepared=b"hia-asm.v1 hepta.hia.program.v9 selfhost_elf\n"+raw.split(b"\n",1)[1]
            obj,receipt=compile_stage(out,name,args.bootstrap,prepared,output_extension=".o")
            library=out/("lib"+name+".so")
            cmd=["ld","-m","elf_x86_64","-shared","-z","defs","-z","noexecstack","-z","relro","-z","now","--build-id=none",str(obj),"-o",str(library)]
            linked=subprocess.run(cmd,capture_output=True,timeout=30)
            (out/(name+".link.stdout")).write_bytes(linked.stdout);(out/(name+".link.stderr")).write_bytes(linked.stderr)
            require(linked.returncode==0,"native object link")
            report["modules"][name]={"existing_kernel":existing,"source_sha256":hashlib.sha256(raw).hexdigest(),
                "library":library.name,"library_sha256":sha(library),"library_bytes":library.stat().st_size,
                "object":inspect_selfhost_object(obj.read_bytes()),"compiler_receipt":receipt,
                "linker_argv":cmd,"linker_sha256":sha(shutil.which("ld"))}
        require(frozen==source_manifest(source),"learning source changed")
        require(all(sha(args.compiler_root/name)==v for name,v in compiler_pins.items()) and sha(args.bootstrap)==B3_SHA,"compiler changed")
        report.update(status="PASS",source_files=frozen,compiler_revision=REVISION,compiler_sha256=B3_SHA)
    except BaseException:
        report["error"]=traceback.format_exc();raise
    finally:
        report["wall_ns"]=time.perf_counter_ns()-started
        write(out/"BUILD_RESULT.json",report)
        print(json.dumps({k:report[k] for k in ("status","wall_ns","error") if k in report}))
if __name__=="__main__":main()
