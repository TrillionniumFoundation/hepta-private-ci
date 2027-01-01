"""One bounded offline stage. No installation, provider, or scientific job."""
import time
START = time.monotonic()
import signal
signal.signal(signal.SIGALRM, signal.SIG_DFL)
signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM})
signal.setitimer(signal.ITIMER_REAL, 25.0)
import os
import resource
import sys
AS_BYTES = 256 * 1024 * 1024
resource.setrlimit(resource.RLIMIT_AS, (AS_BYTES, AS_BYTES))
resource.setrlimit(resource.RLIMIT_CPU, (20, 21))
resource.setrlimit(resource.RLIMIT_FSIZE, (4 * 1024 * 1024, 4 * 1024 * 1024))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
import hashlib
import json
from pathlib import Path
import stat
import types
import uuid

PINS = {"offline_common.py":"970f67a77dffe6f2f143c4e8f7bba767abfb311aa221535a4d5cec69a4d06651","verify_source_only.py":"d0467436ff751cf85086a34a36a74b90905d7d986244d7fdd61ac2684f9181aa","qualify_retirement_model.py":"16ddec133091aaf0fbc596a82e335c27f9294a907c49eba684b6cd5e9da94bf9","INPUTS.json":"e1571e0fd26aa0d2ee4dae9f9d9678339961a5abefaaa3d33ae42053b0893eac"}
RELATIVE = ("tools/hcsn/parameter_taylor_field_20261231_r14/runtime_contract_audit/"
            "absence_retirement_candidate/offline_qualification")
STAGES = {"source":("verify_source_only.py",27), "model":("qualify_retirement_model.py",10)}

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def need(condition, code):
    if not condition:
        raise ValueError(code)

def raw_file(path, cap=1048576):
    need(path.resolve(strict=True) == path, "CANONICAL_INPUT_REQUIRED")
    info = path.lstat()
    need(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= cap, "INPUT_FILE_BOUND")
    raw = path.read_bytes()
    need(len(raw) == info.st_size, "INPUT_CHANGED_LENGTH")
    return raw

def write(path, value):
    body = json.dumps(value, sort_keys=True, indent=2).encode()+b"\n"
    need(len(body) <= 1048576, "WRAPPER_RESULT_BOUND")
    pending = path.with_name(path.name+".pending")
    with pending.open("wb") as stream:
        stream.write(body)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(pending,path)

def main():
    result = {"schema":"hepta.hcsn.r14.absence-offline-stage.v1",
        "execution_id":str(uuid.uuid4()),"status":"starting","accepted":False,
        "qualification_invocations_started":0,"qualification_invocations_completed":0,
        "failure":None,"scientific_replays":0,"live_provider_calls":0,
        "deployed":False,"pid":os.getpid(),"source_preflight":{},"source_postflight":{},
        "original_scientific_state":"unknown","original_scientific_counts":None}
    destination = None
    stage_output = None
    try:
        need(len(sys.argv)==5 and sys.argv[1] in STAGES, "FIXED_STAGE_ARGUMENTS")
        stage, root, output = sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3])
        need(sys.argv[4].isdigit(), "CPU_ARGUMENT")
        cpu = int(sys.argv[4])
        allowed = sorted(os.sched_getaffinity(0))
        need(cpu in allowed,"CPU_NOT_AVAILABLE")
        os.sched_setaffinity(0,{cpu})
        need(os.sched_getaffinity(0)=={cpu},"ONE_CPU_AFFINITY")
        need(root.is_absolute() and root.resolve(strict=True)==root,"ROOT_CANONICAL")
        need(output.is_absolute() and root in output.parents,"OUTPUT_UNDER_FIXED_ROOT")
        parent=output.parent
        parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        need(parent.resolve(strict=True)==parent,"OUTPUT_PARENT_CANONICAL")
        space=os.statvfs(parent)
        free=space.f_bavail*space.f_frsize
        need(free>=2*1024*1024,"TWO_MIB_OUTPUT_CAPACITY")
        output.mkdir(mode=0o700,exist_ok=False)
        destination=output/"WRAPPER_STATUS.json"
        stage_output=output/"STAGE_RESULTS.json"
        result.update(stage=stage,root=str(root),output=str(output),
            resources={"cpu_before":allowed,"cpu_after":[cpu],
              "rlimit_as":list(resource.getrlimit(resource.RLIMIT_AS)),
              "rlimit_cpu":list(resource.getrlimit(resource.RLIMIT_CPU)),
              "rlimit_fsize":list(resource.getrlimit(resource.RLIMIT_FSIZE)),
              "inner_seconds":20,"default_alarm_seconds":25,
              "external_25s_supervision_required":True,
              "memory_scope":"single Python qualification process; no aggregate GNU-timeout RSS claim",
              "free_bytes_before_output":free})
        write(destination,result)
        directory=root/RELATIVE
        contents={}
        for name,expected in PINS.items():
            raw=raw_file(directory/name)
            result["source_preflight"][name]={"bytes":len(raw),"sha256":sha(raw)}
            need(sha(raw)==expected,"QUALIFICATION_SOURCE_IDENTITY")
            contents[name]=raw
        need(time.monotonic()-START<20,"PREIMPORT_DEADLINE")
        module=types.ModuleType("offline_common")
        module.__file__=str(directory/"offline_common.py")
        sys.modules["offline_common"]=module
        exec(compile(contents["offline_common.py"],module.__file__,"exec"),module.__dict__)
        name,count=STAGES[stage]
        selected=types.ModuleType("offline_selected")
        selected.__file__=str(directory/name)
        sys.modules[selected.__name__]=selected
        exec(compile(contents[name],selected.__file__,"exec"),selected.__dict__)
        result["qualification_invocations_started"]=1
        result["status"]="qualification_started"
        write(destination,result)
        sys.argv=[str(directory/name),"--root",str(root),"--output",str(stage_output)]
        code=selected.main()
        result["qualification_invocations_completed"]=1
        result["qualification_returncode"]=code
        saved=raw_file(stage_output)
        data=json.loads(saved)
        result["stage_result"]={"bytes":len(saved),"sha256":sha(saved),
                                "execution_id":data.get("execution_id")}
        need(code==0 and data.get("accepted") is True and len(data.get("checks",{}))==count,
             "QUALIFICATION_NOT_ACCEPTED")
        need(data.get("live_provider_calls")==0 and data.get("scientific_replays")==0
             and data.get("deployed") is False,"OFFLINE_EFFECT_BOUNDARY")
        result["status"]="qualification_complete"
    except BaseException as exc:
        result["status"]="failed"
        result["failure"]={"type":type(exc).__name__,
            "code":str(exc) if isinstance(exc,ValueError) else None}
    finally:
        if result["source_preflight"]:
            try:
                for name,expected in PINS.items():
                    raw=raw_file(directory/name)
                    result["source_postflight"][name]={"bytes":len(raw),"sha256":sha(raw)}
                    need(sha(raw)==expected,"POSTFLIGHT_SOURCE_CHANGED")
            except BaseException as exc:
                result["status"]="failed"
                result["postflight_failure"]={"type":type(exc).__name__}
        result["accepted"]=(result["status"]=="qualification_complete"
            and result["source_preflight"]==result["source_postflight"]
            and result["qualification_invocations_completed"]==1)
        result["elapsed_seconds"]=time.monotonic()-START
        result["peak_rss_bytes"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
        if result["elapsed_seconds"]>25:
            result["accepted"]=False
            result["status"]="deadline_exceeded"
        if destination is not None:
            write(destination,result)
        print(json.dumps(result,sort_keys=True),flush=True)
    return 0 if result["accepted"] else 2

if __name__=="__main__":
    raise SystemExit(main())
