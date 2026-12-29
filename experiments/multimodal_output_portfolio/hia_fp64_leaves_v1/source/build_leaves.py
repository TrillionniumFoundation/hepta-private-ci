"""One fresh helper build and three original assemble/emit/compile calls."""
import os, sys, time
from pathlib import Path
from fixed_cases import EXPORTS, SHAPES

IMPLEMENTATION="1bce6bd84adb214e8b26a4a0ca0cb842f9c174eaff04faf0b016634162bd4275"

class ApiCounts:
    def __init__(self,compiler):
        self.compiler=str(Path(compiler).resolve())
        self.counts={"assemble_program":0,"verify_program":0,
                     "emit_program_machine":0,"compile_program_machine":0}
        self.events=0
        self.work={"helper_build_attempts":0,"helper_build_returns":0,
                   "linked_leaves":0,"logged_tool_commands":0}
    def trace(self,frame,event,arg):
        if event=="call":
            name=frame.f_code.co_name
            if name in self.counts and frame.f_code.co_filename.startswith(self.compiler+os.sep):
                self.counts[name]+=1
                self.events+=1
                if self.events>23:raise ValueError("compiler API count exceeded")

def artifact(e,path):
    _,row=e.read(path,maximum=1024*1024)
    if any(x["path"]==row["path"] for x in e.outputs):
        raise ValueError("duplicate output identity")
    e.outputs.append(row)
    return row

def helper(e,root,preflight,native,counts):
    from hepta.elf_shared_abi import inspect_owned_shared_elf
    gcc=preflight["tools"]["gcc"]["path"]
    output=Path(root)/"MXCSR.so"
    if output.exists() or output.is_symlink():raise ValueError("fresh shim output")
    argv=[gcc,"-v","-std=c11","-O2","-fPIC","-shared","-nostdlib",
          "-nostartfiles","-nodefaultlibs","-fno-stack-protector","-fno-lto",
          "-fno-fast-math","-ffp-contract=off","-Wl,-z,defs","-Wl,-z,noexecstack",
          "-Wl,-z,relro","-Wl,-z,now","-Wl,--build-id=none","-Wl,--hash-style=both",
          str(Path(root)/"source/mxcsr.c"),"-o",str(output)]
    log=[]
    e.event("helper_build_intent",{"argv":argv,"maximum_seconds":60})
    try:
        counts.work["helper_build_attempts"]+=1
        result=native._run_logged(argv,command_log=log,parent_death_guard=True,
                                 timeout=min(60,e.deadline-time.monotonic()),
                                 stdout_limit=65536,stderr_limit=1048576)
        counts.work["helper_build_returns"]+=1
        if result.returncode:raise ValueError("MXCSR helper compiler failed")
        raw,row=e.read(output,maximum=1024*1024)
        inventory=inspect_owned_shared_elf(raw,("q_mxcsr_get","q_mxcsr_mask","q_mxcsr_set"))
        if inventory["unresolved_imports"]:raise ValueError("shim must have no imports")
        e.outputs.append(row)
        e.json("MXCSR_ABI.json",inventory)
        return row
    except BaseException as error:
        e.fail("helper-build",error)
        e.finalization()
        raise
    finally:
        counts.work["logged_tool_commands"]+=len(log)
        e.cleanup("helper-command-retention",lambda:e.json("MXCSR_COMMANDS.json",log))

def leaves(e,root,preflight,counts):
    from hepta.hia_agent_assembly import assemble_program, HIAAssemblyRejected
    from hepta import hia_program_native as native
    root=Path(root)
    images={};receipts=[]
    negative,_=e.read(root/"candidate/ndu_hia_h_residual_words_v1.hepta",maximum=16384)
    negative=negative.decode("utf-8")
    if negative.count("hepta.hia.program.fp64_words_research.v1")!=1:
        raise ValueError("single explicit research schema")
    negative=negative.replace("hepta.hia.program.fp64_words_research.v1","hepta.hia.program.v9",1)
    e.put("P01_v9_negative.hepta",negative)
    e.event("profile_negative_intent",{"schema":"hepta.hia.program.v9","input":"P01_v9_negative.hepta"})
    try:
        assemble_program(negative)
    except HIAAssemblyRejected as error:
        if error.code!="E_HIA_OPCODE" or "f64.bits." not in str(error):raise
        e.json("P01_RESULT.json",{"passed":True,"code":error.code,"error":str(error),
                "scope":"private snapshot v9 rejection; no new official catalog/refinement invocation"})
    else:
        raise AssertionError("v9 unexpectedly accepted research float")
    images["MXCSR.so"]=helper(e,root,preflight,native,counts)
    if e.first_error is not None:raise ValueError("helper cleanup failed")
    for kind,name in EXPORTS.items():
        log=[]
        e.event("leaf_build_intent",{"kernel":kind,"export":name,"source":name+".hepta"})
        try:
            raw,_=e.read(root/"candidate"/(name+".hepta"),maximum=16384)
            verified=assemble_program(raw)
            e.put(kind+".core.json",verified.canonical_bytes)
            image=native.emit_program_machine(verified,target="x86_64-unknown-linux-gnu",
                          foreign_buffer_exports=((name,max(SHAPES[kind])),))
            if image.implementation_sha256!=IMPLEMENTATION:
                raise ValueError("complete research implementation identity changed")
            e.put(kind+".o",image.object_bytes)
            e.put(kind+".text.bin",image.text_bytes)
            receipt=native.compile_program_machine(
                image,program=verified,output=root/(kind+".so"),kind="shared",
                linker=preflight["tools"]["ld"]["path"],command_log=log,
                parent_death_guard=True,timeout_seconds=min(80,e.deadline-time.monotonic()))
            pin=artifact(e,root/(kind+".so"))
            if (pin["sha256"]!=receipt["artifact_sha256"] or pin["bytes"]!=receipt["artifact_bytes"]
                    or receipt["implementation_sha256"]!=IMPLEMENTATION
                    or receipt["toolchain"]["path"]!=preflight["tools"]["ld"]["path"]
                    or receipt["toolchain"]["sha256"]!=preflight["tools"]["ld"]["sha256"]
                    or receipt["toolchain"]["mode"]!="gnu-ld"
                    or receipt["exports"]!=[name]
                    or receipt["claims"]["native_execution_qualified"] is not False):
                raise ValueError("native build receipt/source/tool join")
            e.json(kind+".BUILD.json",receipt)
            images[kind+".so"]=pin
            receipts.append(receipt)
            counts.work["linked_leaves"]+=1
        except BaseException as error:
            e.fail("build:"+kind,error)
            e.finalization()
            raise
        finally:
            counts.work["logged_tool_commands"]+=len(log)
            e.cleanup("command-retention:"+kind,
                      lambda kind=kind,log=log:e.json(kind+".COMMANDS.json",log))
        if e.first_error is not None:raise ValueError("build cleanup failed")
    if counts.counts!={"assemble_program":4,"verify_program":10,
                       "emit_program_machine":6,"compile_program_machine":3}:
        raise ValueError("actual compiler-call inventory differs")
    if counts.work!={"helper_build_attempts":1,"helper_build_returns":1,
                     "linked_leaves":3,"logged_tool_commands":7}:
        raise ValueError("actual build/command inventory differs")
    return images,receipts
