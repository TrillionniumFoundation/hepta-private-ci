"""Verified phase bootstrap. A reviewed request is required; no implicit next phase."""
from pathlib import Path
import hashlib
import json
import os
import resource
import runpy
import signal
import sys
import time

def need(ok,code):
    if not ok:
        raise ValueError(code)

def raw(path,pin=None,maximum=16<<20):
    path=Path(path)
    need(not path.is_symlink() and path.is_file(),"REGULAR_ENTRY_INPUT")
    before=path.stat()
    need(before.st_size<=maximum,"ENTRY_INPUT_SIZE")
    value=path.read_bytes()
    after=path.stat()
    need((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)
         ==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),
         "ENTRY_INPUT_STABILITY")
    if pin is not None:
        need({"bytes":len(value),"sha256":hashlib.sha256(value).hexdigest()}==pin,"ENTRY_INPUT_PIN")
    return value

def verified_prior_receipts(root,phase,request):
    expected={"train":set(),"fit_direct":{"train"},"fit_adam":{"train"},
              "selection":{"train","fit_direct","fit_adam"},"test":{"train","selection"}}[phase]
    pins=request["prior_complete_entry_receipts"]
    need(type(pins) is dict and set(pins)==expected,"EXACT_REQUIRED_PRIOR_PHASES")
    observed={}
    for previous,pin in sorted(pins.items()):
        receipt_raw=raw(root/previous/"ENTRY_RECEIPT.json",pin,65536)
        receipt=json.loads(receipt_raw)
        need(receipt["schema"]=="hepta.learned-lsq159.entry-receipt.v1"
             and receipt["phase"]==previous and type(receipt["exit_code_before_receipt"]) is int
             and receipt["exit_code_before_receipt"]==0
             and receipt["source_request_postcheck_completed"] is True
             and receipt["failure"] is None
             and receipt["source_manifest"]==request["source_manifest"]
             and receipt["protocol"]==request["protocol"],"SUCCESSFUL_BOUND_PRIOR_PHASE")
        observed[previous]=receipt_raw
    return observed

def main():
    need(len(sys.argv)==2,"EXPLICIT_PHASE_REQUEST")
    request_path=Path(sys.argv[1])
    request_raw=raw(request_path,maximum=65536)
    request=json.loads(request_raw)
    need(request["schema"]=="hepta.learned-lsq159.execution-request.v1"
         and request["reviewed_execution_authorized"] is True,"ROOT_REVIEWED_REQUEST_REQUIRED")
    package=Path(__file__).resolve().parents[1]
    manifest_raw=raw(package/"SOURCE_MANIFEST.json",request["source_manifest"])
    manifest=json.loads(manifest_raw)
    for name,pin in manifest["files"].items():
        p=Path(name)
        need(not p.is_absolute() and ".." not in p.parts,"SOURCE_RELATIVE_PATH")
        raw(package/p,pin)
    need("candidate/entry.py" in manifest["files"],"ENTRY_SELF_PIN")
    protocol_raw=raw(package/"PROTOCOL.json",request["protocol"])
    protocol=json.loads(protocol_raw)
    need(protocol["source_manifest"]==request["source_manifest"]
         and protocol["stage"]=="prepared_for_separately_reviewed_phases"
         and protocol["assets"]==request["assets"],
         "FROZEN_PROTOCOL_AND_SOURCE")
    phase=request["phase"]
    need(phase in ("train","fit_direct","fit_adam","selection","test"),"ALLOWED_PHASE")
    root=Path(request["run_root"]).resolve()
    root.mkdir(parents=True,exist_ok=True)
    need(not (root/phase).exists(),"PHASE_ALREADY_EXISTS_NO_AUTOMATIC_REPLAY")
    limits=protocol["resources"][phase]
    import shutil
    need(shutil.disk_usage(root).free >= limits["output_bytes"]+(128<<20),
         "TASK_FILESYSTEM_FREE_SPACE_PREFLIGHT_NOT_A_QUOTA_GUARANTEE")
    for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS",
                "NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS"):
        need(os.environ.get(key)=="1","FIXED_SINGLE_THREAD_ENVIRONMENT")
    def expired(signum,frame):
        raise TimeoutError("frozen phase resource deadline")
    resource.setrlimit(resource.RLIMIT_CPU,(limits["cpu_soft_seconds"],limits["cpu_hard_seconds"]))
    resource.setrlimit(resource.RLIMIT_AS,(limits["address_space_bytes"],)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(limits["file_bytes"],)*2)
    signal.signal(signal.SIGALRM,expired)
    signal.signal(signal.SIGXCPU,expired)
    signal.alarm(limits["alarm_seconds"])
    sys.path.insert(0,str(package/"candidate"))
    actual_limits={k:list(resource.getrlimit(v)) for k,v in
                   (("CPU",resource.RLIMIT_CPU),("AS",resource.RLIMIT_AS),("FSIZE",resource.RLIMIT_FSIZE))}
    started=time.monotonic(),time.process_time()
    exitcode=1
    verification_completed=False
    failure=None
    try:
        prior_before=verified_prior_receipts(root,phase,request)
        if phase in ("fit_direct","fit_adam"):
            fit_name="spectral_lsq159" if phase=="fit_direct" else "adam_lsq159"
            fit_path=root/"train"/(fit_name+".FIT_REQUEST.private.json")
            fit_raw=raw(fit_path,request["bindings"]["fit_request"])
            fit=json.loads(fit_raw)
            need(fit["arm"]==fit_name and fit["constraints"]==protocol["fit_constraints"]
                 and fit["numeric_profile"]==request["numeric_profile"]
                 and fit["output_bytes"]==limits["output_bytes"]
                 and Path(fit["gram_directory"]).resolve()==root/"train"/"GRAM"
                 and fit["gram_manifest"]==request["bindings"]["gram_manifest"],
                 "MATCHED_SEALED_FIT_PACKET")
            sys.argv=[str(package/"candidate/fit_worker.py"),str(fit_path),str(root/phase)]
            namespace=runpy.run_path(str(package/"candidate/fit_worker.py"),run_name="_verified_fit_worker")
            exitcode=namespace["main"]()
            raw(fit_path,request["bindings"]["fit_request"])
        else:
            from orchestrate import run
            exitcode=run(request,package,protocol)
        # Code, protocol and request bytes remain fixed through the complete phase.
        for name,pin in manifest["files"].items():
            raw(package/name,pin)
        raw(package/"PROTOCOL.json",request["protocol"])
        need(raw(request_path,maximum=65536)==request_raw,"CONTROLLING_REQUEST_UNCHANGED")
        need(verified_prior_receipts(root,phase,request)==prior_before,"PRIOR_RECEIPTS_UNCHANGED_AFTER")
        verification_completed=True
    except BaseException as exc:
        exitcode=1
        failure={"type":type(exc).__name__,"message":str(exc)}
        raise
    finally:
        signal.alarm(0)
        receipt={"schema":"hepta.learned-lsq159.entry-receipt.v1","phase":phase,
                 "request":{"bytes":len(request_raw),"sha256":hashlib.sha256(request_raw).hexdigest()},
                 "source_manifest":request["source_manifest"],"protocol":request["protocol"],
                 "prior_complete_entry_receipts":request["prior_complete_entry_receipts"],
                 "prior_receipts_verified_before_after":verification_completed,
                 "exit_code_before_receipt":exitcode,
                 "source_request_postcheck_completed":verification_completed,"failure":failure,
                 "observed_process_limits":actual_limits,
                 "wall_seconds_before_receipt":time.monotonic()-started[0],
                 "CPU_seconds_before_receipt":time.process_time()-started[1],
                 "maxrss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                 "cgroup_enforcement_not_independently_observed_here":True,
                 "automatic_retry":False}
        location=root/phase
        if location.is_dir():
            with (location/"ENTRY_RECEIPT.json").open("xb") as stream:
                stream.write((json.dumps(receipt,sort_keys=True,indent=2)+"\n").encode())
                stream.flush()
                os.fsync(stream.fileno())
    return exitcode

if __name__=="__main__":
    raise SystemExit(main())
