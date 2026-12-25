"""Actual installed HIA VM + direct x86-64 backend + integer-oracle qualification.

This is a task-owned CLI/API observation, not an MCP issuer/adoption receipt.
"""
import argparse
import ctypes
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import stat
import subprocess
import sys
from time import perf_counter
from prepare import Q, K, EXPORT, reference, valid_wire


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--package",type=Path,required=True)
    parser.add_argument("--prepared",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    package,prepared,out=[p.resolve() for p in (args.package,args.prepared,args.out)]
    if out.exists(): raise FileExistsError("retain prior build/observations")
    if sys.platform!="linux" or platform.machine() not in ("x86_64","AMD64"):
        raise RuntimeError("Linux x86-64 scalar ABI required")
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_CPU,(180,180))
    resource.setrlimit(resource.RLIMIT_AS,(512*1024*1024,512*1024*1024))
    sys.path.insert(0,str(package))
    from hepta.hia_agent_assembly import assemble_program,render_assembly
    from hepta.hia_program_runtime import execute_program
    from hepta.hia_program_native import emit_program_machine,compile_program_machine
    preparation=json.loads((prepared/"PREPARATION.json").read_text())
    for name,expected in preparation["files"].items():
        if digest(prepared/name)!=expected: raise ValueError("prepared bytes changed")
    blob=gzip.decompress((prepared/"WORKLOAD.json.gz").read_bytes())
    if hashlib.sha256(blob).hexdigest()!=preparation["workload_uncompressed_sha256"]:
        raise ValueError("workload identity differs")
    data=json.loads(blob)
    data["cases"].append(dict(category="maximum_sum_stress",
        arguments=[Q]+[Q,Q,0,Q,-Q,Q]*K,expected=0))
    program=assemble_program((prepared/"kernel.hiaasm").read_text())
    if program.as_dict()!=json.loads((prepared/"candidate_program.json").read_text()):
        raise AssertionError("source and explicit Core disagree")
    if assemble_program(render_assembly(program)).canonical_bytes!=program.canonical_bytes:
        raise AssertionError("installed frontend round trip differs")
    fn=program.as_dict()["functions"][0]
    if ([p["type"] for p in fn["params"]]!=["i64"]*61 or fn["returns"]!=["u64"]
            or program.as_dict()["exports"]!=[EXPORT]):
        raise ValueError("unexpected public scalar ABI")
    out.mkdir(parents=True)
    (out/"canonical_program.json").write_bytes(program.canonical_bytes)
    image=emit_program_machine(program)
    (out/"program.o").write_bytes(image.object_bytes)
    commands=[]
    started=perf_counter()
    # The existing parent-death guard imports its installed module in this cwd.
    os.chdir(package)
    build=compile_program_machine(image,program=program,output=out/"program.so",
        kind="shared",linker="/usr/bin/ld",command_log=commands,
        parent_death_guard=True,timeout_seconds=30)
    if (build["core_sha256"]!=program.sha256 or build["object_sha256"]!=digest(out/"program.o")
            or build["artifact_sha256"]!=digest(out/"program.so")):
        raise AssertionError("actual Core/object/shared image links differ")
    if not build["claims"]["direct_machine_code"] or any(build["claims"][name]
            for name in ("llvm_ir_used","llvm_codegen_used","assembler_used","c_codegen_used",
                         "rust_codegen_used","fallback_used")):
        raise AssertionError("unexpected code generation route")
    if build["toolchain"]["mode"]!="gnu-ld" or build["exports"]!=[EXPORT]:
        raise AssertionError("unexpected linker or native export")
    (out/"BUILD_LOCAL_API.json").write_text(json.dumps(
        dict(native_build=build,commands=commands,issuer="task-owned observation; no MCP receipt"),
        indent=2,sort_keys=True)+"\n")
    rows=[]
    flags=os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW
    fd=os.open(out/"program.so",flags)
    with os.fdopen(fd,"rb") as opened:
        if not stat.S_ISREG(os.fstat(opened.fileno()).st_mode):
            raise ValueError("native image is not a regular opened inode")
        if hashlib.sha256(opened.read()).hexdigest()!=build["artifact_sha256"]:
            raise ValueError("opened native image differs")
        library=ctypes.CDLL("/proc/self/fd/"+str(opened.fileno()),mode=os.RTLD_LOCAL|os.RTLD_NOW)
        native=getattr(library,EXPORT)
        native.argtypes=[ctypes.c_int64]*61
        native.restype=ctypes.c_uint64
        for index,case in enumerate(data["cases"]):
            wire=case["arguments"]
            if not valid_wire(wire): raise AssertionError("malformed native argument vector")
            expected=reference(wire)
            if expected!=case["expected"]: raise AssertionError("expected integer oracle differs")
            vm=execute_program(program,EXPORT,wire,max_steps=1024,max_heap_bytes=4096)
            if vm["status"]!="returned" or vm["values"]!=[expected] or vm["program_sha256"]!=program.sha256:
                raise AssertionError("installed VM disagreement at "+str(index))
            actual=int(native(*wire))
            if actual!=expected: raise AssertionError("actual native disagreement at "+str(index))
            if vm["resources"]["peak_bytes"]!=0 or vm["resources"]["live_owners"]!=0:
                raise AssertionError("unexpected VM resources")
            rows.append(dict(index=index,category=case["category"],expected=expected,
                             vm=vm["values"][0],native=actual,vm_steps=vm["steps"]))
            if (index+1)%256==0:
                print(json.dumps(dict(progress_native_calls=index+1)),flush=True)
    codec=[]
    for wire in data["codec_cases"]:
        if valid_wire(wire) or reference(wire)!=0: raise AssertionError("wire codec accepted malformed data")
        try:
            vm=execute_program(program,EXPORT,wire,max_steps=1024,max_heap_bytes=4096)
        except Exception as error:
            codec.append(dict(rejected=True,error_type=type(error).__name__,message=str(error)))
        else:
            if vm.get("status")=="returned": raise AssertionError("installed VM accepted malformed typed arguments")
            codec.append(dict(rejected=True,observation=vm))
    imported={}
    for name,module in sorted(sys.modules.items()):
        path=getattr(module,"__file__",None)
        if name.startswith("hepta") and path and Path(path).is_file():
            p=Path(path).resolve()
            imported[str(p.relative_to(package))]=digest(p)
    trace=json.dumps(rows,sort_keys=True,separators=(",",":")).encode()
    (out/"OBSERVATIONS.json.gz").write_bytes(gzip.compress(trace,mtime=0))
    result=dict(schema="hepta.hcsn.paired-probability-q30.native-qualification.v1",status="passed",
        native_code_executed=True,native_calls=len(rows),installed_vm_cases=len(rows),
        accepted=sum(r["expected"] for r in rows),rejected=sum(1-r["expected"] for r in rows),
        codec_rejections=len(codec),codec_observations=codec,integer_mismatches=0,
        source_vm_native_mismatches=0,max_vm_steps=max(r["vm_steps"] for r in rows),
        public_abi=dict(parameters=["i64"]*61,returns=["u64"],export=EXPORT),
        core_sha256=program.sha256,source_sha256=digest(prepared/"kernel.hiaasm"),
        workload_uncompressed_sha256=preparation["workload_uncompressed_sha256"],
        native_image_sha256=build["artifact_sha256"],object_sha256=build["object_sha256"],
        backend_implementation_sha256=build["implementation_sha256"],
        source_package_commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=package,text=True).strip(),
        loaded_hia_sources_sha256=imported,qualifier_sha256=digest(Path(__file__)),
        reference_sha256=digest(Path(__file__).with_name("prepare.py")),
        native_build_receipt_sha256=digest(out/"BUILD_LOCAL_API.json"),
        observations_sha256=digest(out/"OBSERVATIONS.json.gz"),
        resource_limits=dict(cpu_seconds=180,address_space_bytes=512*1024*1024,core_dumps=False),
        environment=dict(python=sys.version,executable=sys.executable,platform=platform.platform()),
        backend_refinement_proved=False,formal_machine_arithmetic_proof=False,
        production_adoption=False,training=False,qp_solver=False,no_performance_comparison=True,
        wall_seconds=perf_counter()-started)
    if digest(out/"program.so")!=build["artifact_sha256"] or digest(out/"program.o")!=build["object_sha256"]:
        raise AssertionError("native artifacts changed after execution")
    (out/"VALIDATION.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print(json.dumps(dict(status=result["status"],native_calls=len(rows),accepted=result["accepted"],
        rejected=result["rejected"],codec_rejections=len(codec),core_sha256=program.sha256,
        image_sha256=result["native_image_sha256"],seconds=result["wall_seconds"])),flush=True)


if __name__=="__main__":
    main()
