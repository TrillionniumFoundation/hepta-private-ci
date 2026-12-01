#!/usr/bin/env python3
"""DRAFT ordinary public Hepta33 qualification: one build, two fixed complete cases.

This new source does not execute on import. All source/fixture/reference bindings
must be frozen and reviewed before its unique official branch may run it. No
private input, provider, compiler installation, old control or retry is allowed.
"""
import time
WALL_STARTED = time.monotonic()
import base64
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path, PurePosixPath
import platform
import resource
import stat
import sys
import traceback
import zipfile

REPOSITORY = "TrillionniumFoundation/hepta-private-ci"
MODULE = "qualification/wsp_hepta33_integrated_public_20261201"
IDENTITY = "wsp-hepta33-six-tick-integrated-public-20261201-4cbd-v1"
EXECUTION_REF = "refs/heads/research/wsp-hepta33-integrated-public-once-20261201-4cbd"
FROZEN = "FROZEN_FOR_ONE_PUBLIC_RUN"
BRIDGE = "qualification/wsp_homogeneous_hepta33_bridge_20261201"
CASES = ("grid_complete_33", "nongrid_weighted_alias_complete")
INPUT_FILES = ("CAPSULE.bin", "ROOT_WORDS.bin", "MODEL_DEFINITION.json",
               "PUBLIC_DEFINITION.json", "INITIAL_CONTROLLER.json", "INPUT_MANIFEST.json")
REFERENCE_FILES = ("REFERENCE_RESULT.json", "REFERENCE_JOURNAL.jsonl",
                   "REFERENCE_PREFIX.json", "WIRE_COMPARE.json")
TOOLCHAIN = "1.100.0"
PYTHON = "/usr/bin/python3.12"
RUSTC = "/home/runner/.rustup/toolchains/stable-x86_64-unknown-linux-gnu/bin/rustc"
RUSTC_PIN = {"bytes":647568,"sha256":"5073422953727c9427a76b7fce03aa9404da46315e5a1e4965389512a41e8db0"}
VERSION_PIN = {"bytes":198,"sha256":"be69adad9137eaa0bdac1dd07e2fe286b1831fc8bad193ea27806ca0c7c8e7c6"}
CPU, WALL = 300, 600
AS = 1 << 30
MAX_ARCHIVE = 896 << 20
RETAINED_FILES = 864 << 20
ARCHIVE_RESERVE_CPU, ARCHIVE_RESERVE_WALL = 20, 40
MINIMUM_FREE = 2 << 30
SOURCE_TOTAL = 8 << 20
MAX_FILES = 8192
CHUNK = 1 << 20
PHASE_LIMITS = {
    "rustc_version": (5,10,1<<20),
    "prepare_inputs": (5,15,1<<20),
    "build": (90,180,16<<20),
    "native_case": (80,160,64<<20),
    "reference_case": (50,100,32<<20),
}
COMPILE_FLAGS = ["--edition=2021","--target=x86_64-unknown-linux-gnu",
                 "-Copt-level=3","-Ccodegen-units=1","-Clto=off",
                 "-Cdebug-assertions=off","-Coverflow-checks=off",
                 "-Cdebuginfo=0","-Cpanic=unwind","--emit=link"]


def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()


def fsync_dir(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)


def write(path,raw):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as stream:
        if stream.write(raw)!=len(raw):raise OSError("short create-only write")
        stream.flush();os.fsync(stream.fileno())
    fsync_dir(path.parent)
    return pin(raw)


def safe_relative(name):
    if type(name) is not str or not name or len(name)>512 or "\\" in name:
        raise ValueError("bounded relative POSIX path")
    p=PurePosixPath(name)
    if p.is_absolute() or p.as_posix()!=name or any(x in ("",".","..") for x in p.parts):
        raise ValueError("canonical relative path")
    return p


def read_regular(path,cap):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or not 0<=before.st_size<=cap:
            raise ValueError("bounded regular one-link file")
        with os.fdopen(fd,"rb",closefd=False) as stream:raw=stream.read(cap+1)
        after=os.fstat(fd)
        if len(raw)!=before.st_size or any(getattr(before,k)!=getattr(after,k) for k in
                ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")):
            raise ValueError("closed file changed")
        return raw
    finally:os.close(fd)


def required_fields(value,expected):
    if type(expected) is not dict or not expected:
        raise ValueError("frozen nonempty returned-field contract")
    for dotted,wanted in expected.items():
        observed=value
        for key in dotted.split("."):
            if type(observed) is not dict or key not in observed:
                raise ValueError("missing returned field: "+dotted)
            observed=observed[key]
        if type(observed) is not type(wanted) or observed!=wanted:
            raise ValueError("returned field differs: "+dotted)


def main():
    os.umask(0o077)
    if (len(sys.argv)!=4 or not sys.dont_write_bytecode or
        not sys.flags.isolated or not sys.flags.no_site):
        raise ValueError("Python -I -B -S protocol SHA absolute fresh output")
    protocol_path,protocol_sha,output_path=sys.argv[1:]
    protocol_raw=read_regular(Path(protocol_path),1<<20)
    if pin(protocol_raw)["sha256"]!=protocol_sha or len(protocol_sha)!=64:
        raise ValueError("whole protocol")
    p=json.loads(protocol_raw)
    if (p.get("schema")!="hepta33-integrated-public-owner-protocol-v1" or
        p.get("status")!=FROZEN or p.get("request_id")!=IDENTITY or
        p.get("execution_ref")!=EXECUTION_REF or
        p.get("source_bindings_complete") is not True or
        p.get("artifact_capacity_proof_reviewed") is not True):
        raise ValueError("DRAFT/incomplete bindings refuse all commands")
    expected_limits={"controlled_CPU_seconds":CPU,"controlled_wall_seconds":WALL,
        "single_process_address_space_bytes":AS,"artifact_bytes":MAX_ARCHIVE,
        "retained_files_bytes":RETAINED_FILES,
        "archive_reserved_CPU_seconds":ARCHIVE_RESERVE_CPU,
        "archive_reserved_wall_seconds":ARCHIVE_RESERVE_WALL,
        "minimum_free_bytes":MINIMUM_FREE}
    expected_phases={k:{"CPU":v[0],"wall":v[1],"FSIZE":v[2]} for k,v in PHASE_LIMITS.items()}
    if (p.get("limits")!=expected_limits or p.get("phase_limits")!=expected_phases or
        p.get("cases")!=list(CASES) or p.get("compile_flags")!=COMPILE_FLAGS):
        raise ValueError("fixed case order, one build and resource limits")
    if p.get("rustc")!={"path":RUSTC,"driver":RUSTC_PIN,"version_stdout":VERSION_PIN,
                        "release":TOOLCHAIN,"install":False,"fallback":False}:
        raise ValueError("literal existing compiler contract")
    original_sources=p.get("execution_source_files")
    if (type(original_sources) is not dict or not 5<=len(original_sources)<=128 or
        MODULE+"/run_official.py" not in original_sources or
        MODULE+"/command_process.py" not in original_sources):
        raise ValueError("complete pinned public source closure")
    bridge_sources=p.get("source_files")
    if type(bridge_sources) is not dict or not bridge_sources:
        raise ValueError("fixed bridge-relative producer source closure")
    expected_bridge={}
    for relative,expected in original_sources.items():
        if relative.startswith(BRIDGE+"/"):
            expected_bridge[relative[len(BRIDGE)+1:]]=expected
    if bridge_sources!=expected_bridge:
        raise ValueError("producer source map must be the exact bridge subset")
    for relative in bridge_sources:
        safe_relative(relative)
    if p.get("python_phase_limits")!={"prepare":{"cpu_seconds":5,"wall_seconds":15},
            "reference":{"cpu_seconds":50,"wall_seconds":100}}:
        raise ValueError("fixed producer phase limits within cumulative owner cap")
    bindings=p.get("bindings")
    if type(bindings) is not dict or set(bindings)!={"prepare_script","native_main","reference_script"}:
        raise ValueError("three fixed entry bindings")
    for role,name in bindings.items():
        safe_relative(name)
        if name not in original_sources or not name.endswith(".rs" if role=="native_main" else ".py"):
            raise ValueError("entry must belong to frozen source closure")
    for role in ("preparation","native","reference","wire"):
        if not p.get("returned_fields",{}).get(role):
            raise ValueError("all returned-field contracts fixed before dispatch")
    official={k:os.environ.get(k) for k in ("GITHUB_ACTIONS","GITHUB_REPOSITORY","GITHUB_SHA",
        "GITHUB_RUN_ID","GITHUB_RUN_NUMBER","GITHUB_RUN_ATTEMPT","GITHUB_JOB","GITHUB_REF")}
    if (official["GITHUB_ACTIONS"]!="true" or official["GITHUB_REPOSITORY"]!=REPOSITORY or
        official["GITHUB_RUN_NUMBER"]!="1" or official["GITHUB_RUN_ATTEMPT"]!="1" or
        official["GITHUB_REF"]!=EXECUTION_REF):
        raise ValueError("one official repository/branch/run1/attempt1")
    if (platform.system()!="Linux" or platform.machine()!="x86_64" or
        platform.python_implementation()!="CPython" or sys.version_info[:2]!=(3,12) or
        sys.executable!=PYTHON):
        raise ValueError("predeclared Linux x86_64 system CPython3.12")
    out=Path(output_path)
    if not out.is_absolute() or out.is_symlink():
        raise ValueError("absolute create-only output root")
    parent_stat=os.statvfs(out.parent)
    if parent_stat.f_bavail*parent_stat.f_frsize<MINIMUM_FREE:
        raise ValueError("source-declared free-space gate")
    out.mkdir(mode=0o700)
    artifact=out/"artifact";artifact.mkdir()
    fsync_dir(out.parent);fsync_dir(out)
    write(out/"ONCE_CLAIM.json",encoded({"request_id":IDENTITY,"protocol_sha256":protocol_sha,
                                       "replay_allowed":False,"status":"CLAIMED_BEFORE_COMMAND"}))
    write(artifact/"PROTOCOL.original.json",protocol_raw)
    write(artifact/"OFFICIAL_INVOCATION.json",encoded(official))
    repository_root=Path(__file__).resolve().parents[2]
    source_root=artifact/"source"
    phases=[];case_results=[]
    progress={"source_authenticated":False,"compiler_admitted":False,
              "prepare_attempted":False,"prepare_command_qualified":False,
              "build_attempted":False,"build_command_qualified":False,
              "native_attempted":0,"native_command_qualified":0,
              "reference_attempted":0,"reference_command_qualified":0,
              "case_B_not_started_after_A_failure":True}
    failure=None;complete=False;unknown_writer=False;process_module=None
    build_pin=None;original_bytes={};copied={};source_locations={}
    saved_directories={};child_environment={};returned_json_pins={};input_source_pins={}
    known_closed_streams=[]
    final_accepted=False

    def cost():
        own=resource.getrusage(resource.RUSAGE_SELF)
        children=resource.getrusage(resource.RUSAGE_CHILDREN)
        self_cpu=own.ru_utime+own.ru_stime
        waited=children.ru_utime+children.ru_stime
        return {"self_CPU_seconds":self_cpu,"waited_child_CPU_seconds":waited,
                "controlled_CPU_observed_prefix_seconds":self_cpu+waited,
                "complete_controlled_CPU_seconds":None if unknown_writer else self_cpu+waited,
                "wall_seconds":time.monotonic()-WALL_STARTED,
                "nested_phase_wait4_CPU_added_again":False}

    def budget(reserve=False):
        now=cost()
        cpu_max=CPU-(ARCHIVE_RESERVE_CPU if reserve else 0)
        wall_max=WALL-(ARCHIVE_RESERVE_WALL if reserve else 0)
        if now["controlled_CPU_observed_prefix_seconds"]>cpu_max or now["wall_seconds"]>wall_max:
            raise TimeoutError("whole owner self+waited CPU/wall including reference/retention")
        return now

    def stream_pin(path,cap):
        budget()
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
        try:
            before=os.fstat(fd)
            if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or not 0<=before.st_size<=cap:
                raise ValueError("bounded closed artifact member")
            h=hashlib.sha256();count=0
            with os.fdopen(fd,"rb",closefd=False) as stream:
                while True:
                    budget()
                    raw=stream.read(CHUNK)
                    if not raw:break
                    h.update(raw);count+=len(raw)
                os.fsync(fd)
            after=os.fstat(fd)
            if count!=before.st_size or any(getattr(before,k)!=getattr(after,k) for k in
                    ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")):
                raise ValueError("closed artifact identity changed")
            return {"bytes":count,"sha256":h.hexdigest()}
        finally:os.close(fd)

    def inventory(directory,label):
        # Called only when every command writer is proven closed.
        if unknown_writer:raise ValueError("do not walk unknown writer")
        items={};total=0
        if directory.exists():
            if directory.is_symlink() or not stat.S_ISDIR(directory.lstat().st_mode):
                raise ValueError("owned closed directory")
            for path in sorted(directory.rglob("*")):
                budget()
                meta=path.lstat()
                if stat.S_ISDIR(meta.st_mode):
                    if path.is_symlink():raise ValueError("no directory links")
                    continue
                if not stat.S_ISREG(meta.st_mode):raise ValueError("regular closed members only")
                if len(items)>=MAX_FILES:raise ValueError("bounded member count")
                total+=meta.st_size
                if total>RETAINED_FILES:raise ValueError("bounded returned directory bytes")
                name=path.relative_to(directory).as_posix()
                safe_relative(name)
                if len(name.encode("utf-8"))>512:raise ValueError("bounded ZIP member path bytes")
                items[name]=stream_pin(path,RETAINED_FILES)
        result={"label":label,"directory":str(directory),"files":items,"bytes":total,
                "known_closed":True,"new_scientific_evaluations":0}
        # Actual full byte identity precedes all returned JSON/semantic assertions.
        write(artifact/"observations"/(label+".closed-bytes.json"),encoded(result))
        saved_directories[label]=result
        return result

    def phase(name,kind,argv,returned_directory=None):
        nonlocal unknown_writer
        before=budget(reserve=True)
        cap_cpu,cap_wall,file_cap=PHASE_LIMITS[kind]
        remaining_cpu=min(cap_cpu,CPU-ARCHIVE_RESERVE_CPU-before["controlled_CPU_observed_prefix_seconds"])
        # Existing five seconds are charged inside the global clock, not added
        # beyond it. An allowance is an upper cap, not a completion guarantee.
        remaining_wall=min(cap_wall,WALL-ARCHIVE_RESERVE_WALL-before["wall_seconds"]-5)
        if remaining_cpu<=0 or remaining_wall<=0:
            raise TimeoutError("no remaining cumulative allowance for phase")
        row={"name":name,"kind":kind,"argv":argv,"before":before,"started":False,
             "returned":False,"process":None,"output_identity":None,"phase_error":None,
             "CPU_soft_hard":[max(1,math.ceil(remaining_cpu)),max(1,math.ceil(remaining_cpu))+1],
             "wall_limit":remaining_wall,"FSIZE":file_cap}
        phases.append(row)
        write(artifact/"phase_intents"/(name+".json"),encoded(row))
        try:
            row["started"]=True
            process=process_module.supervise(argv,artifact/"logs"/name,remaining_wall,
                tuple(row["CPU_soft_hard"]),child_environment,file_cap,cleanup_seconds=5)
            row["returned"]=True;row["process"]=process
            if not process["cleanup_certain"]:
                unknown_writer=True
                raise RuntimeError("UNKNOWN writer cleanup: "+name)
            known_closed_streams.append({"phase":name,
                "stdout":stream_pin(Path(process["stdout_path"]),file_cap),
                "stderr":stream_pin(Path(process["stderr_path"]),file_cap),
                "stdout_path":process["stdout_path"],"stderr_path":process["stderr_path"],
                "complete_streams":True})
            row["streams"]=known_closed_streams[-1]
            if returned_directory is not None:
                row["output_identity"]=inventory(returned_directory,name)
            # Returned process, streams, available raw output and identity are
            # recorded before the caller inspects numerical success.
            if (process["child_exit_code"]!=0 or process["timed_out"] or
                process["unexpected_descendants"] or process.get("process_receipt_write_error")):
                raise RuntimeError("declared command failed after retained output: "+name)
            budget(reserve=True)
            return process
        except BaseException as exc:
            row["phase_error"]={"type":type(exc).__name__,"message":str(exc)}
            # The supervisor normally returns a closure result even on command
            # failure. A missing returned result must remain UNKNOWN.
            if row["started"] and not row["returned"]:
                unknown_writer=True
            raise
        finally:
            row["after"]=cost()
            write(artifact/"phase_receipts"/(name+".json"),encoded(row))

    def returned_json(path):
        raw=read_regular(path,1<<20)
        relative=path.relative_to(artifact).as_posix()
        record={"path":relative,**pin(raw),"identity_persisted_before_JSON_decode":True}
        write(artifact/"returned_json"/(relative.replace("/","__")+".pin.json"),encoded(record))
        returned_json_pins[relative]=record
        return json.loads(raw)

    try:
        if not os.environ.get("PATH") or not os.environ.get("HOME"):
            raise ValueError("official PATH/HOME missing")
        child_environment.update(PATH=os.environ["PATH"],HOME=os.environ["HOME"],
                                 LANG="C.UTF-8",LC_ALL="C.UTF-8",PYTHONDONTWRITEBYTECODE="1")
        own_hard=resource.getrlimit(resource.RLIMIT_CPU)[1]
        if own_hard!=resource.RLIM_INFINITY and own_hard<CPU+1:
            raise ValueError("cannot establish original whole profile")
        resource.setrlimit(resource.RLIMIT_CPU,(CPU,CPU+1))
        resource.setrlimit(resource.RLIMIT_AS,(AS,AS))
        resource.setrlimit(resource.RLIMIT_FSIZE,(MAX_ARCHIVE,MAX_ARCHIVE))
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
        total=0
        for relative,expected in sorted(original_sources.items()):
            safe_relative(relative)
            if not relative.startswith("qualification/") or not relative.endswith((".py",".rs",".json",".md",".txt")):
                raise ValueError("declared public source file kind")
            original=repository_root/relative
            body=read_regular(original,1<<20);total+=len(body)
            if total>SOURCE_TOTAL or pin(body)!=expected:
                raise ValueError("full source closure bytes")
            original_bytes[relative]=body;source_locations[relative]=original
        for relative,body in sorted(original_bytes.items()):
            target=source_root/relative
            write(target,body);copied[relative]=target
        write(artifact/"SOURCE_MANIFEST.json",encoded(original_sources))
        progress["source_authenticated"]=True
        write(artifact/"ENVIRONMENT.json",encoded({
            "child_environment_keys":sorted(child_environment),"no_tokens_passed":True,
            "python_version":sys.version,"python_executable":sys.executable,
            "system":platform.system(),"machine":platform.machine(),
            "float_info":repr(sys.float_info),"affinity":sorted(os.sched_getaffinity(0)),
            "one_CPU_profile":True,"private_arrays_or_provider_sources":False,
            "whole_transitive_runtime_closure_certified":False}))
        if "hepta33_owned_command" in sys.modules:raise ValueError("preloaded ordinary process module")
        spec=importlib.util.spec_from_file_location("hepta33_owned_command",source_root/MODULE/"command_process.py")
        process_module=importlib.util.module_from_spec(spec);spec.loader.exec_module(process_module)
        compiler=read_regular(Path(RUSTC),64<<20)
        write(artifact/"COMPILER.before.json",encoded({"driver":pin(compiler),
            "expected":RUSTC_PIN,"literal_path":RUSTC,"installation":False,"shim":False}))
        if pin(compiler)!=RUSTC_PIN or not compiler.startswith(b"\x7fELF"):
            raise ValueError("exact previously observed direct compiler")
        phase("01_rustc_version","rustc_version",[RUSTC,"--version","--verbose"])
        version_raw=read_regular(artifact/"logs/01_rustc_version/STDOUT.log",1<<20)
        write(artifact/"RUSTC_VERSION.original.txt",version_raw)
        if pin(version_raw)!=VERSION_PIN or not version_raw.startswith(b"rustc 1.100.0 "):
            raise ValueError("complete original compiler version")
        progress["compiler_admitted"]=True
        protocol_saved=artifact/"PROTOCOL.original.json"
        input_root=artifact/"inputs"
        progress["prepare_attempted"]=True
        phase("02_prepare_inputs","prepare_inputs",
            [sys.executable,"-I","-B","-S",str(copied[bindings["prepare_script"]]),
             "--output",str(input_root),"--protocol",str(protocol_saved),"--protocol-sha",protocol_sha],
            input_root)
        progress["prepare_command_qualified"]=True
        preparation=returned_json(input_root/"PREPARATION_RESULT.json")
        required_fields(preparation,p["returned_fields"]["preparation"])
        for case in CASES:
            directory=input_root/case
            if {x.name for x in directory.iterdir()}!=set(INPUT_FILES):
                raise ValueError("exact six frozen public inputs")
            manifest=json.loads(read_regular(directory/"INPUT_MANIFEST.json",1<<20))
            if (manifest.get("case")!=case or manifest.get("synthetic_only") is not True or
                set(manifest.get("files",{}))!=set(INPUT_FILES)-{"INPUT_MANIFEST.json"}):
                raise ValueError("independent public input manifest")
            for name,expected in manifest["files"].items():
                if pin(read_regular(directory/name,1<<20))!=expected:
                    raise ValueError("whole public fixture byte identity")
            if (directory/"CAPSULE.bin").stat().st_size!=52894 or (directory/"ROOT_WORDS.bin").stat().st_size!=272:
                raise ValueError("fixed root capsule and chart extents")
            names=("MODEL_DEFINITION.json","PUBLIC_DEFINITION.json","INITIAL_CONTROLLER.json")
            expected_source_pins=[pin(read_regular(directory/name,1<<20))["sha256"] for name in names]
            if manifest.get("source_pins")!=expected_source_pins:
                raise ValueError("three externally authenticated native source pins")
            input_source_pins[case]=expected_source_pins
        build_dir=out/"build";build_dir.mkdir()
        elf_path=build_dir/"hepta33-integrated-public"
        progress["build_attempted"]=True
        phase("03_single_build","build",[RUSTC,*COMPILE_FLAGS,
            "--crate-name","hepta33_integrated_public",
            str(copied[bindings["native_main"]]),"-o",str(elf_path)])
        progress["build_command_qualified"]=True
        elf=read_regular(elf_path,8<<20)
        if not elf.startswith(b"\x7fELF"):raise ValueError("standalone native ELF")
        build_pin=write(artifact/"RUNNER.elf",elf);(artifact/"RUNNER.elf").chmod(0o700)
        write(artifact/"BUILD_IDENTITY.json",encoded({"ELF":build_pin,"flags":COMPILE_FLAGS,
            "compiler":RUSTC_PIN,"standalone_builds":1,"Cargo_commands":0,
            "toolchain_installs":0,"Runtime_1_95_qualification":False}))
        for index,case in enumerate(CASES):
            case_dir=artifact/"cases"/case;case_dir.mkdir(parents=True)
            native_dir=case_dir/"native";check_dir=case_dir/"reference"
            progress["native_attempted"]+=1
            phase("%02d_native_%s"%(4+2*index,case),"native_case",
                [str(artifact/"RUNNER.elf"),"--case",case,"--input",str(input_root/case),
                 "--output",str(native_dir),"--model-sha256",input_source_pins[case][0],
                 "--public-sha256",input_source_pins[case][1],
                 "--state-sha256",input_source_pins[case][2]],native_dir)
            progress["native_command_qualified"]+=1
            for name in ("COMPILE_RETURNED.bin","RETURNED.bin","NATIVE_RESULT.json"):
                if not (native_dir/name).is_file():raise ValueError("original native result/wire missing")
            native=returned_json(native_dir/"NATIVE_RESULT.json")
            required_fields(native,p["returned_fields"]["native"])
            if native.get("case")!=case:raise ValueError("native case identity")
            progress["reference_attempted"]+=1
            phase("%02d_reference_%s"%(5+2*index,case),"reference_case",
                [sys.executable,"-I","-B","-S",str(copied[bindings["reference_script"]]),
                 "--case",case,"--input",str(input_root/case),"--native",str(native_dir),
                 "--output",str(check_dir),"--protocol",str(protocol_saved),"--protocol-sha",protocol_sha],
                check_dir)
            progress["reference_command_qualified"]+=1
            for name in REFERENCE_FILES:
                if not (check_dir/name).is_file():raise ValueError("independent reference/wire prefix missing")
            reference=returned_json(check_dir/"REFERENCE_RESULT.json")
            wire=returned_json(check_dir/"WIRE_COMPARE.json")
            required_fields(reference,p["returned_fields"]["reference"])
            required_fields(wire,p["returned_fields"]["wire"])
            if reference.get("case")!=case or wire.get("case")!=case:
                raise ValueError("independent reference case identity")
            case_results.append({"case":case,"status":"RETURNED_FIELDS_AND_REFERENCE_ACCEPTED",
                "original_native_result":returned_json_pins[(native_dir/"NATIVE_RESULT.json").relative_to(artifact).as_posix()],
                "original_reference_result":returned_json_pins[(check_dir/"REFERENCE_RESULT.json").relative_to(artifact).as_posix()],
                "original_wire_comparison":returned_json_pins[(check_dir/"WIRE_COMPARE.json").relative_to(artifact).as_posix()],
                "checked_fields":p["returned_fields"],"original_arrays_or_model_quality_authority":False})
            write(artifact/"case_acceptance"/(case+".json"),encoded(case_results[-1]))
            budget(reserve=True)
        if progress["native_command_qualified"]!=2 or progress["reference_command_qualified"]!=2:
            raise ValueError("both fixed cases returned exactly once")
        for relative,body in original_bytes.items():
            budget()
            if read_regular(source_locations[relative],1<<20)!=body or read_regular(copied[relative],1<<20)!=body:
                raise ValueError("original or staged source changed")
        if pin(read_regular(Path(RUSTC),64<<20))!=RUSTC_PIN:
            raise ValueError("compiler changed")
        complete=True
    except BaseException as exc:
        failure={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc(limit=12)}

    report={"schema":"hepta33-integrated-public-result-v1","request_id":IDENTITY,
        "scientific_cases_complete":complete,"failure":failure,"progress":progress,
        "case_results":case_results,"phases":phases,"standalone_ELF":build_pin,
        "known_closed_streams":known_closed_streams,"cost_before_archive":cost(),
        "unknown_writer":unknown_writer,"automatic_retry":False,
        "original_private_inputs":0,"compiler_installs":0,"Cargo_commands":0,
        "old_control_replays":0,"H_calls":0,"provider_calls":0,
        "Runtime_1_95_or_production_qualification":False,
        "original_Hepta_checkpoint_or_F64_NDU_certified":False,
        "new_public_synthetic_hybrid_tree_scope_only":True,
        "final_receipt_upload_and_exit_tail_measured":False}
    report_raw=encoded(report)
    if len(report_raw)>2<<20:
        # Keep the real unaccepted state, not a success-shaped shortened report.
        write(out/"ENVELOPE_FAILURE.json",encoded({
            "schema":"hepta33-integrated-public-outer-report-refusal-v1",
            "request_id":IDENTITY,"reported_bytes":len(report_raw),
            "original_report_sha256":hashlib.sha256(report_raw).hexdigest(),
            "failure":failure,"progress":progress,"unknown_writer":unknown_writer,
            "cost_prefix":cost(),"full_outer_report_retained":False,
            "scientific_success_claim":False,"automatic_retry":False}))
        return 2
    if unknown_writer:
        # Only owner-owned bytes and original-FD prefix snapshots are exported.
        # Do not inventory source/streams/science directories while a writer may live.
        write(out/"ENVELOPE_FAILURE.json",report_raw)
        return 2
    write(artifact/"RESULT.json",report_raw)
    try:
        budget()
        final_inventory=inventory(artifact,"whole_artifact_before_archive")
        members={}
        for relative,expected in final_inventory["files"].items():
            members[relative]=expected
        # inventory() writes one owner observation outside its original snapshot;
        # include that exact final observation without a recursive manifest cycle.
        observation=artifact/"observations/whole_artifact_before_archive.closed-bytes.json"
        members[observation.relative_to(artifact).as_posix()]=stream_pin(observation,2<<20)
        manifest_raw=encoded({"schema":"hepta33-integrated-artifact-members-v1","files":members})
        if len(manifest_raw)>2<<20:raise ValueError("archive member-manifest reserve")
        if sum(x["bytes"] for x in members.values())+len(manifest_raw)>RETAINED_FILES:
            raise ValueError("raw members plus manifest leave fixed ZIP reserve")
        write(artifact/"MANIFEST.json",manifest_raw)
        members["MANIFEST.json"]=pin(manifest_raw)
        archive_path=out/"RESULTS.zip"
        with zipfile.ZipFile(archive_path,"x",compression=zipfile.ZIP_STORED) as z:
            for relative in sorted(members):
                budget();z.write(artifact/relative,relative)
        with archive_path.open("rb") as stream:os.fsync(stream.fileno())
        fsync_dir(out)
        if archive_path.stat().st_size>MAX_ARCHIVE:
            raise ValueError("actual final archive extent after close/fsync")
        with zipfile.ZipFile(archive_path) as z:
            if len(z.infolist())!=len(members) or set(z.namelist())!=set(members):
                raise ValueError("archive inventory")
            for name,expected in members.items():
                budget()
                if pin(z.read(name))!=expected:
                    raise ValueError("complete original ZIP member CRC/SHA")
        archive_pin=stream_pin(archive_path,MAX_ARCHIVE)
        final_cost=budget()
        final_accepted=complete and not failure
        acceptance={"schema":"hepta33-integrated-public-final-acceptance-v1",
            "request_id":IDENTITY,"scientific_cases_complete":complete,
            "controlled_run_accepted":final_accepted,"archive":archive_pin,
            "members":len(members),"cost_after_complete_ZIP_CRC_SHA":final_cost,
            "cost_includes":"source auth, version command, one rustc build, both public fixture byte constructions, native/tree/85/fee calls, both independent Fraction+word references, wire compare, snapshots/fsync, all hashes/ZIP_STORED/full CRC readback",
            "not_added_twice":"No phase wait4 or child reference CPU is added to the complete RUSAGE_CHILDREN total",
            "final_receipt_stdout_upload_job_exit_tail":"UNKNOWN",
            "official_terminal_and_independent_complete_readback_still_required":True}
        write(out/"FINAL_ACCEPTANCE.json",encoded(acceptance))
        print(json.dumps(acceptance,sort_keys=True),flush=True)
    except BaseException as exc:
        write(out/"ARCHIVE_REFUSAL.json",encoded({
            "schema":"hepta33-integrated-public-archive-refusal-v1","request_id":IDENTITY,
            "scientific_cases_complete":complete,"controlled_run_accepted":False,
            "failure":{"type":type(exc).__name__,"message":str(exc)},
            "cost_prefix":cost(),"original_prefix_not_deleted":True,
            "complete_archive_qualification":False,"automatic_retry":False}))
        return 2
    return 0 if final_accepted else 1


if __name__=="__main__":
    raise SystemExit(main())
