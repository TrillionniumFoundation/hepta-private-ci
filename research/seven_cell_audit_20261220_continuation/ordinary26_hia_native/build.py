"""Compile the exact existing product dot kernel through fixed native B3."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
import traceback

REVISION="ef784f65c50bcc3c72ffffbb715caadcf0f96b44"
B3_SHA="8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a"
DRIVER_SHA="09160d19c49d537af90df8f22e9649699e5b40f8bcade96556c4ed5cc62c800d"
KERNEL_SHA="1a23bff0c3f29894794950cae4b3f4bd0257ac400059103c90cd079b9e33430d"
SOURCES=("CONTRACT.md","build.py","native_runtime.py","quantization.py","verify_native.py","study_inputs.py","memory_cell_q12_dot.hepta")
def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def require(ok,message):
    if not ok:raise ValueError(message)
def write(path,value):
    with Path(path).open("x") as stream:
        json.dump(value,stream,indent=2,sort_keys=True,allow_nan=False);stream.write("\n")
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--compiler-root",required=True,type=Path)
    parser.add_argument("--bootstrap",required=True,type=Path)
    parser.add_argument("--recovery-receipt",required=True,type=Path)
    parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args()
    source=Path(__file__).resolve().parent;out=args.output.resolve()
    out.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter_ns()
    report={"schema":"hepta.ordinary26-native-build.v1","status":"FAIL"}
    try:
        frozen={n:sha(source/n) for n in SOURCES}
        snapshot=out/"source_snapshot";snapshot.mkdir()
        for n in SOURCES:shutil.copyfile(source/n,snapshot/n)
        recovery=json.loads(args.recovery_receipt.read_text())
        require(recovery["status"]=="PASS" and recovery["compiler_revision"]==REVISION,"compiler recovery")
        pins=recovery["source_manifest"]
        require(all(sha(args.compiler_root/n)==v for n,v in pins.items()),"compiler export changed")
        require(sha(args.bootstrap)==B3_SHA and args.bootstrap.stat().st_size==679927,"B3 identity")
        require(sha(args.compiler_root/"tools/qualify_hia_selfhost.py")==DRIVER_SHA,"compiler driver")
        require(sha(source/"memory_cell_q12_dot.hepta")==KERNEL_SHA,"product kernel changed")
        write(out/"BUILD_INPUT.json",{"source_files":frozen,"compiler_revision":REVISION,
            "compiler_source_export_manifest":pins,"recovery_receipt_sha256":sha(args.recovery_receipt),
            "B3_sha256":B3_SHA,"driver_sha256":DRIVER_SHA,"kernel_sha256":KERNEL_SHA,"argv":sys.argv})
        sys.dont_write_bytecode=True;sys.path.insert(0,str(args.compiler_root.resolve()))
        from hepta.hia_agent_assembly import assemble_program
        from tools.qualify_hia_selfhost import compile_stage,inspect_selfhost_object
        raw=(source/"memory_cell_q12_dot.hepta").read_bytes()
        program=assemble_program(raw).as_dict();entry=program["functions"][0]
        require(program["module"]=="memory_cell_q12_dot" and entry["name"]=="f0","product entry")
        require(entry["returns"]==["u32"] and [p["type"] for p in entry["params"]]==["readbuf","mutbuf","mutbuf"],"product ABI")
        prepared=b"hia-asm.v1 hepta.hia.program.v9 selfhost_elf\n"+raw.split(b"\n",1)[1]
        obj,receipt=compile_stage(out,"memory_cell_q12_dot",args.bootstrap,prepared,output_extension=".o")
        library=out/"libordinary26_existing_dot.so"
        cmd=["ld","-m","elf_x86_64","-shared","-z","defs","-z","noexecstack","-z","relro","-z","now","--build-id=none",str(obj),"-o",str(library)]
        linked=subprocess.run(cmd,capture_output=True,timeout=30)
        (out/"link.stdout").write_bytes(linked.stdout);(out/"link.stderr").write_bytes(linked.stderr)
        require(linked.returncode==0,"native object link")
        require(frozen=={n:sha(source/n) for n in SOURCES},"source changed")
        require(all(sha(args.compiler_root/n)==v for n,v in pins.items()) and sha(args.bootstrap)==B3_SHA,"compiler changed")
        report.update(status="PASS",source_files=frozen,compiler_revision=REVISION,
            compiler_sha256=B3_SHA,kernel_sha256=KERNEL_SHA,library=library.name,
            library_sha256=sha(library),library_bytes=library.stat().st_size,
            compiler_receipt=receipt,object=inspect_selfhost_object(obj.read_bytes()),
            linker_command=cmd,linker_sha256=sha(shutil.which("ld")),
            compiler_recovery_receipt_sha256=sha(args.recovery_receipt))
    except BaseException:
        report["error"]=traceback.format_exc();raise
    finally:
        report["wall_ns"]=time.perf_counter_ns()-started
        write(out/"BUILD_RESULT.json",report)
        print(json.dumps({k:report[k] for k in ("status","wall_ns","error") if k in report}))
if __name__=="__main__":main()
