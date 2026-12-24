"""SOURCE TEMPLATE ONLY: three fixed actual-quality candidates and full retention.

Final builder must bind every scientific source, scientific namespace, full
private-input descriptors, all limits, and the exact one-run adapter.  This
template must never dispatch itself or retry a scientific action.
"""
import base64
import contextlib
import hashlib
import importlib
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import re
import resource
import stat
import sys
import time
import traceback
import zlib

PAYLOAD_B64 = "__PAYLOAD_B64__"
PAYLOAD_SHA256 = "__PAYLOAD_SHA256__"
ROOT = Path.cwd()
STAGE = ROOT/"actual_backtrack_sources"
OUT = ROOT/"actual_backtrack_results"
PROVENANCE = OUT/"provenance"
SCIENCE = OUT/"science"
MAX_FILE = 4 << 20
MAX_PAYLOAD = 768 << 10
MAX_ENTRY = 256 << 10
PARTS = tuple("actual_backtrack_results.part%02d" % i for i in range(1,25))
DECLARED = PARTS + ("actual_backtrack_artifact_index.json","actual_backtrack_execution_status.json")
EXPECTED_PACKAGES = {"numpy":"2.4.6","scipy":"1.16.3","mpmath":"1.3.0","torch":"2.14.1+cpu"}
STARTED = None
IO = None

def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def unique_json(raw):
    def pairs(items):
        value={}
        for k,v in items:
            if k in value: raise ValueError("Duplicate JSON field")
            value[k]=v
        return value
    def reject(token): raise ValueError("Nonfinite JSON token: "+token)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=reject)

def relative(name):
    p=Path(name)
    if (type(name) is not str or not name or p.is_absolute() or str(p)!=name
            or ".." in p.parts or any(not re.fullmatch(r"[A-Za-z0-9_.-]+",x) for x in p.parts)):
        raise ValueError("Canonical relative name required")
    return p

def stamp(s):
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

def read(path,cap=MAX_FILE):
    path=Path(path)
    if any(p.is_symlink() for p in (path,*path.parents)): raise ValueError("Symlink")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        before=os.fstat(f.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or not 0<=before.st_size<=cap:
            raise ValueError("Bounded regular single-link file required")
        raw=f.read(cap+1);after=os.fstat(f.fileno())
    if len(raw)!=before.st_size or stamp(before)!=stamp(after) or stamp(after)!=stamp(path.lstat()):
        raise ValueError("File changed while reading")
    return raw

def create(path,raw):
    if type(raw) is not bytes or len(raw)>MAX_FILE: raise ValueError("Raw file limit")
    path=Path(path)
    if any(p.is_symlink() for p in (path,*path.parents)): raise ValueError("Destination symlink")
    path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as f:
        if f.write(raw)!=len(raw): raise OSError("Short write")
        f.flush();os.fsync(f.fileno())
    if read(path)!=raw: raise ValueError("Write/readback identity")

def record(path,value):
    create(path,(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())

def error(exc):
    return {"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}

def checkpoint_time(seconds):
    if time.monotonic()-STARTED>=seconds: raise TimeoutError("Prospective elapsed-time limit")

def stage_payload():
    decoder=zlib.decompressobj()
    packed=base64.b64decode(PAYLOAD_B64,validate=True)
    raw=decoder.decompress(packed,MAX_PAYLOAD+1)
    if (len(raw)>MAX_PAYLOAD or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail
            or identity(raw)["sha256"]!=PAYLOAD_SHA256):
        raise ValueError("Bounded source envelope differs")
    payload=unique_json(raw)
    if payload["schema"]!="actual-backtrack-source-envelope-v1": raise ValueError("Envelope schema")
    cfg=payload["configuration"]
    if cfg["schema"]!="actual-backtrack-single-execution-v1": raise ValueError("Configuration schema")
    if not isinstance(payload["files"],list) or not 1<=len(payload["files"])<=96:
        raise ValueError("Complete source count")
    paths,wanted={},{}
    for row in payload["files"]:
        name=row["name"]; path=STAGE/relative(name); raw=row["text"].encode()
        if name in paths or name=="ENTRY.py": raise ValueError("Duplicate/reserved source")
        want={"bytes":row["bytes"],"sha256":row["sha256"]}
        if identity(raw)!=want: raise ValueError("Embedded original source differs")
        create(path,raw); paths[name]=path; wanted[name]=want
    entry=Path(__file__).resolve()
    paths["ENTRY.py"]=entry;wanted["ENTRY.py"]=identity(read(entry,MAX_ENTRY))
    record(PROVENANCE/"CONFIGURATION.json",cfg)
    return cfg,paths,wanted

def snapshots(paths,wanted,label,*,before=False):
    observed,changed,errors={},{},[]
    for name,path in sorted(paths.items()):
        try:
            raw=read(path);observed[name]=identity(raw)
            if before:
                create(PROVENANCE/"originals"/relative(name),raw)
            elif observed[name]!=wanted.get(name):
                create(PROVENANCE/(label+"_changed_originals")/relative(name),raw)
                changed[name]=observed[name]
        except BaseException as exc:
            errors.append({"name":name,**error(exc)})
    value={"expected":wanted,"observed":observed,"changed_originals":changed,
           "equal":bool(paths) and not errors and observed==wanted,"errors":errors}
    record(PROVENANCE/(label+".json"),value)
    return value

def admit_inputs(cfg):
    root=Path(os.environ.get("HEPTA_PRIVATE_INPUT_ROOT",""))
    proof_path=Path(os.environ.get("HEPTA_PRIVATE_INPUT_ATTESTATION",""))
    if not root.is_absolute() or root.is_symlink() or proof_path!=ROOT/"hepta-input-attestation.json":
        raise ValueError("Installed private input environment differs")
    raw=read(proof_path,65536);proof=unique_json(raw);binding=proof["router_binding"]
    if (proof["schema"]!="hepta-colab-private-input-attestation-cpu600-v1"
            or proof["manifest_sha256"]!=cfg["private_manifest"]["sha256"]
            or binding["task_id"]!=cfg["request_id"]
            or set(binding)!={"task_id","intent_sha256","account_identity_sha256"}
            or any(not re.fullmatch(r"[a-f0-9]{64}",binding[n])
                   for n in ("intent_sha256","account_identity_sha256"))
            or proof["all_file_bytes_verified_before_child"] is not True
            or proof["all_file_bytes_unchanged_after_child"] is not None
            or proof["input_root"]!=str(root)):
        raise ValueError("Native BEFORE input attestation differs")
    if any(set(row)!={"name","bytes","sha256"} for row in proof["files"]):
        raise ValueError("Native input descriptor fields")
    values={row["name"]:{k:row[k] for k in ("bytes","sha256")} for row in proof["files"]}
    if (len(values)!=len(proof["files"]) or values!=cfg["inputs"]
            or set(p.name for p in root.iterdir())!=set(values)
            or set(values)!={"before.words","gradient_recursive.words","backtrack_metadata.private.zip"}
            or type(proof["total_bytes"]) is not int
            or any(type(row["bytes"]) is not int or not 0<row["bytes"]<=MAX_FILE for row in values.values())
            or sum(row["bytes"] for row in values.values())!=proof["total_bytes"]
            or proof["total_bytes"]>8<<20):
        raise ValueError("Exact three-file input declaration or bounds differ")
    create(PROVENANCE/"NATIVE_INPUT_ATTESTATION_BEFORE.original.json",raw)
    return {"input/"+n:root/n for n in values},{"input/"+n:d for n,d in values.items()},proof

def admit_resources(cfg,input_proof):
    raw=read(ROOT/"hepta-process-resources.json",65536)
    native=unique_json(raw);observed=usage()
    claim={k:input_proof[k] for k in ("job_id","payload_sha256","endpoint","kernel_id","session_id")}
    maxima={"CPU":(550,560),"AS":(16<<30,16<<30),"FSIZE":(4<<20,4<<20),
            "NOFILE":(64,64),"CORE":(0,0)}
    if (native["schema"]!="hepta-colab-private-process-resource-cpu600-v1"
            or native["profile"]!=cfg["process_profile"] or native["identity"]!=claim
            or native["code_sha256"]!=identity(read(Path(__file__).resolve(),MAX_ENTRY))["sha256"]
            or native["cgroup_enforced"] is not False
            or native["actual_rlimits"]!=observed["rlimits"]
            or native["affinity"]!=observed["affinity"] or native["nice"]!=observed["nice"]
            or len(observed["affinity"])!=1 or observed["nice"]<15):
        raise ValueError("Native bounded-child resource identity differs")
    for name,bounds in maxima.items():
        values=observed["rlimits"][name]
        if len(values)!=2 or any(type(v)is not int or not 0<=v<=upper for v,upper in zip(values,bounds)):
            raise ValueError("Native process limits exceed fixed maxima")
    disk=os.statvfs(ROOT)
    available=disk.f_bavail*disk.f_frsize
    if available<cfg["minimum_free_work_bytes"]:
        raise ValueError("Insufficient observed disk for complete raw and compressed evidence")
    create(PROVENANCE/"NATIVE_RESOURCE_ATTESTATION.original.json",raw)
    record(PROVENANCE/"DISK_ADMISSION.json",{"available_bytes":available,
        "minimum_free_work_bytes":cfg["minimum_free_work_bytes"],
        "scope":"Observed local filesystem free space, not a future reservation",
        "complete_raw_cap":cfg["complete_raw_cap"],"archive_byte_cap":cfg["archive_byte_cap"]})

def load_module(name,path):
    if name in sys.modules: raise ValueError("Module already imported: "+name)
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module
    spec.loader.exec_module(module)
    if Path(module.__file__).resolve()!=path.resolve(): raise ValueError("Module origin")
    return module

def environment():
    value={"python":sys.version,"python_version":".".join(map(str,sys.version_info[:3])),
           "executable":sys.executable,"packages":{}}
    for name,expected in EXPECTED_PACKAGES.items():
        m=importlib.import_module(name)
        value["packages"][name]={"metadata":importlib.metadata.version(name),
           "actual":str(m.__version__),"module_file":str(m.__file__),**identity(read(Path(m.__file__)))}
    import torch
    value["torch_threads"]=torch.get_num_threads()
    value["torch_interop_threads"]=torch.get_num_interop_threads()
    return value

def environment_comparison(value,cfg):
    old=cfg["original_environment"]
    differences=[]
    for key in ("python","python_version","executable","torch_threads","torch_interop_threads"):
        if value.get(key)!=old.get(key):
            differences.append({"field":key,"original":old.get(key),"current":value.get(key),
                                "critical":key!="executable"})
    for name in EXPECTED_PACKAGES:
        for key in ("actual","metadata","bytes","sha256","module_file"):
            a=old["packages"][name].get(key);b=value["packages"][name].get(key)
            if a!=b:
                differences.append({"field":"packages."+name+"."+key,"original":a,"current":b,
                                    "critical":key!="module_file"})
    return {"schema":"actual-backtrack-environment-comparison-v1","original":old,
        "current":value,"differences":differences,
        "critical_numerical_interfaces_equal":not any(d["critical"] for d in differences),
        "full_compiled_library_or_hardware_identity_claimed":False}

def environment_valid(value,cfg):
    return environment_comparison(value,cfg)["critical_numerical_interfaces_equal"]

def usage():
    r=resource.getrusage(resource.RUSAGE_SELF)
    return {"user_seconds":r.ru_utime,"system_seconds":r.ru_stime,"maxrss_KiB_linux":r.ru_maxrss,
            "cumulative_process_counters_not_reset_by_entry":True,
            "affinity":sorted(os.sched_getaffinity(0)),"nice":os.nice(0),
            "rlimits":{name:list(resource.getrlimit(getattr(resource,"RLIMIT_"+name)))
                       for name in ("CPU","AS","FSIZE","NOFILE","CORE")}}

def imported_science(cfg):
    roots=[STAGE/relative(n) for n in cfg["import_roots"]]
    if any(not p.is_dir() or p.is_symlink() for p in roots): raise ValueError("Import roots")
    sys.path[:0]=[str(p) for p in roots]
    modules={}
    for row in cfg["modules"]:
        if row["name"] in modules: raise ValueError("Duplicate module binding")
        module=importlib.import_module(row["name"])
        if Path(module.__file__).resolve()!=(STAGE/relative(row["path"])).resolve():
            raise ValueError("Frozen import origin differs")
        modules[row["name"]]=module
    return modules

def main():
    global STARTED,IO
    os.umask(0o077);sys.dont_write_bytecode=True
    if any(p.exists() for p in (OUT,STAGE,*(ROOT/n for n in DECLARED))):
        raise FileExistsError("Create-only actual-backtracking output")
    for p in (OUT,STAGE,PROVENANCE,SCIENCE):p.mkdir(mode=0o700)
    STARTED=time.monotonic()
    os.environ.update(OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1")
    cfg,sources,wanted,inputs,input_wanted=None,{},{},{},{}
    env_before=None;errors=[];scientific_started=False;scientific_completed=False
    identity_ok=False;archive_info=None;complete_archive=False;result=None;store=None;progress={}
    record(PROVENANCE/"LAUNCH_INTENT.json",{"payload_sha256":PAYLOAD_SHA256,"scientific_retries":0,
        "science_kind":"three fixed independent original-gradient candidates; all24 actual trees then first-pass selection"})
    record(PROVENANCE/"PROCESS_USAGE_BEFORE.json",usage())
    try:
        cfg,sources,wanted=stage_payload()
        # This pure byte utility is source-hashed before it is imported.
        IO=load_module("stateful_joint_io",STAGE/relative(cfg["io_module_path"]))
        inputs,input_wanted,input_proof=admit_inputs(cfg)
        admit_resources(cfg,input_proof)
        all_paths={**sources,**inputs};all_wanted={**wanted,**input_wanted}
        before=snapshots(all_paths,all_wanted,"IDENTITIES_BEFORE",before=True)
        if not before["equal"]:raise ValueError("Exact source/input BEFORE identity")
        import torch
        torch.set_num_threads(1);torch.set_num_interop_threads(1)
        env_before=environment();record(PROVENANCE/"ENVIRONMENT_BEFORE.json",env_before)
        comparison=environment_comparison(env_before,cfg)
        record(PROVENANCE/"ENVIRONMENT_COMPARISON_BEFORE.json",comparison)
        if not comparison["critical_numerical_interfaces_equal"]:
            raise ValueError("Original numerical interface differs; see saved environment differences; no forward executed")
        modules=imported_science(cfg)
        store=IO.ByteStore(SCIENCE,total_cap=cfg["science_raw_cap"],
            file_cap=cfg["science_file_cap"],allowed_names=cfg["science_file_caps"],
            deadline=lambda:checkpoint_time(cfg["scientific_deadline_seconds"]))
        checkpoint_time(cfg["scientific_deadline_seconds"])
        with (PROVENANCE/"science_stdout.original.txt").open("x") as out, \
             (PROVENANCE/"science_stderr.original.txt").open("x") as err:
            try:
                with contextlib.redirect_stdout(out),contextlib.redirect_stderr(err):
                    scientific_started=True
                    result=modules[cfg["adapter_module"]].run(
                        cfg,modules,{n.removeprefix("input/"):p for n,p in inputs.items()},store,progress)
                record(PROVENANCE/"SCIENTIFIC_RETURN.json",result)
                store.verify(complete=True)
                if not isinstance(result,dict) or any(
                        type(result.get(k)) is not type(v) or result[k]!=v
                        for k,v in cfg["required_result"].items()):
                    raise ValueError("Fixed scientific return contract differs")
                scientific_completed=True
            finally:
                out.flush();err.flush();os.fsync(out.fileno());os.fsync(err.fileno())
    except BaseException as exc:
        errors.append(error(exc))
        try:record(PROVENANCE/"SCIENTIFIC_EXCEPTION.original.json",errors[-1])
        except BaseException as retain_error:
            errors.append(error(retain_error));traceback.print_exc()
        traceback.print_exc()
    finally:
        try:
            record(PROVENANCE/"SCIENTIFIC_PROGRESS.json",progress)
        except BaseException as exc:
            errors.append(error(exc));traceback.print_exc()
        try:
            current=snapshots({**sources,**inputs},{**wanted,**input_wanted},"IDENTITIES_AFTER")
            identity_ok=current["equal"] and bool(sources) and bool(inputs)
            if env_before is not None:
                after=environment();record(PROVENANCE/"ENVIRONMENT_AFTER.json",after)
                record(PROVENANCE/"ENVIRONMENT_COMPARISON_AFTER.json",environment_comparison(after,cfg))
                identity_ok=identity_ok and environment_valid(after,cfg) and after==env_before
            if store is not None:
                record(PROVENANCE/"SCIENTIFIC_PREFIX_INDEX.json",store.verify(complete=scientific_completed))
            record(PROVENANCE/"PROCESS_USAGE_AFTER.json",usage())
        except BaseException as exc:
            identity_ok=False;errors.append(error(exc));traceback.print_exc()
        try:
            record(PROVENANCE/"SCIENTIFIC_TERMINAL.json",{
                "started":scientific_started,"completed":scientific_completed,
                "identity_ok":identity_ok,"errors":errors,"scientific_retries":0,
                "native_exit_and_after_attestation_require_external_collection":True})
            if IO is None or cfg is None:raise ValueError("No admitted archive utility/configuration")
            checkpoint_time(cfg["total_cooperative_seconds"])
            archive_info=IO.archive(OUT,tuple(ROOT/n for n in PARTS),
                raw_cap=cfg["complete_raw_cap"],file_cap=cfg["complete_file_cap"],
                archive_cap=cfg["archive_byte_cap"],
                deadline=lambda:checkpoint_time(cfg["total_cooperative_seconds"]))
            record(ROOT/"actual_backtrack_artifact_index.json",archive_info)
            complete_archive=True
        except BaseException as exc:
            errors.append(error(exc));traceback.print_exc()
    passed=scientific_completed and identity_ok and complete_archive and not errors
    status={"schema":"actual-backtrack-complete-execution-v1","passed":passed,
        "scientific_started":scientific_started,"scientific_completed":scientific_completed,
        "complete_archive":complete_archive,"source_and_inputs_unchanged":identity_ok,
        "hold_runtime":not (complete_archive and identity_ok),
        "payload_sha256":PAYLOAD_SHA256,"archive":archive_info,"errors":errors,
        "wall_seconds":time.monotonic()-STARTED,"scope":"entry staging/import/science/postcheck/archive",
        "external_gate_required_for_native_after_attestations_and_total_all_artifacts":True,
        "large_encoder_calls":0,"evaluation_contexts":0,"scientific_retries":0}
    existing={n:identity(read(ROOT/n)) for n in DECLARED
              if n!="actual_backtrack_execution_status.json" and (ROOT/n).exists()}
    # Measure our complete declarations before the final create-only status.
    # Native attestations/provider logs remain an independent aggregate gate.
    provisional=json.dumps(status,sort_keys=True,indent=2,allow_nan=False).encode()+bytes([10])
    own_complete=set(existing)==set(DECLARED)-{"actual_backtrack_execution_status.json"}
    if not own_complete or sum(v["bytes"] for v in existing.values())+len(provisional)>96<<20:
        status["passed"]=False;status["hold_runtime"]=True;passed=False
        status["declaration_failure"]="Missing or oversize original output; keep this owned runtime"
    record(ROOT/"actual_backtrack_execution_status.json",status)
    files={n:identity(read(ROOT/n)) for n in DECLARED if (ROOT/n).exists()}
    if set(files)!=set(DECLARED) or sum(v["bytes"] for v in files.values())>96<<20:
        raise ValueError("Declared outputs missing/oversize; retain runtime")
    fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    print(json.dumps({"passed":passed,"hold_runtime":status["hold_runtime"],
                     "artifacts":files,"scientific_completed":scientific_completed},sort_keys=True))
    return 0 if passed else 1

if __name__=="__main__":
    raise SystemExit(main())
