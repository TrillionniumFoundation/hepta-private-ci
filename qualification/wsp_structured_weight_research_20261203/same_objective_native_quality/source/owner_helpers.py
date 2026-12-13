"""One explicitly authorized build and two-seen-world batch qualification.
Fresh seeds, model edits, planners, downloads, retries and environment installs
are absent.  The owner preserves failures and cannot promote a successful prefix.
"""
import sys
import time
ENTRY_WALL = time.monotonic()
import ctypes
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import traceback
import zipfile

ACTIVE = None
OWNED_PROCESS_GROUPS = []
ISOLATION_ESTABLISHED = False
CHILD_START = resource.getrusage(resource.RUSAGE_CHILDREN)
CHILD_CPU_START = CHILD_START.ru_utime + CHILD_START.ru_stime
CHILDREN_REMAINED_AFTER_NORMAL_EXIT = False
CLEANUP_EVENTS = []

def need(ok, message):
    if not ok:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def exact_json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, "duplicate JSON member")
            result[key] = value
        return result
    return json.loads(raw,object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite JSON")))

def finite_nonnegative(x):
    return type(x) in (int,float) and math.isfinite(x) and x >= 0

def usage():
    own = resource.getrusage(resource.RUSAGE_SELF)
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    waited = children.ru_utime+children.ru_stime-CHILD_CPU_START
    need(waited >= 0, "waited-child accounting went backward")
    return {"owner_CPU_seconds":own.ru_utime+own.ru_stime,
            "waited_child_CPU_seconds":waited,
            "combined_CPU_seconds":own.ru_utime+own.ru_stime+waited,
            "owner_wall_seconds":time.monotonic()-ENTRY_WALL}

def ordinary(path):
    st=path.lstat()
    need(path.is_file() and not path.is_symlink() and st.st_nlink == 1,
         "regular unique-inode file required")
    raw=path.read_bytes()
    need(len(raw) == st.st_size, "read extent changed")
    return raw

def relative(root,name):
    part=Path(name)
    need(bool(name) and not part.is_absolute() and all(x not in ("", ".", "..") for x in part.parts),
         "normal relative path")
    return root/part

def verify_pin(root,pin):
    raw=ordinary(relative(root,pin["path"]))
    need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"],
         "complete pin differs: "+pin["path"])
    return raw

def write_bytes(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    need(ordinary(path) == raw,"complete write/readback")
    return {"path":str(path),"bytes":len(raw),"sha256":sha(raw)}

def write_json(path,value):
    return write_bytes(path,(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())

def own_children():
    """Only this owner process's task catalog; never host-wide process scanning."""
    need(sys.platform == "linux","actual Linux owner required")
    pid=os.getpid()
    task=Path("/proc/self/task")
    entries=list(task.iterdir())
    need(bool(entries) and all(p.name.isdecimal() for p in entries),"observable nonempty own task catalog")
    required=task/str(pid)/"children"
    need(required.is_file(),"observable main-thread own children interface required")
    result=set()
    for entry in entries:
        p=entry/"children"
        need(p.is_file(),"observable complete own thread child interface")
        for word in p.read_text("ascii").split():
            need(word.isdecimal() and int(word)>0,"valid owned child PID")
            result.add(int(word))
    return sorted(result)

def reap_adopted_nonblocking():
    while True:
        try:
            pid,status=os.waitpid(-1,os.WNOHANG)
        except ChildProcessError:
            return
        if pid == 0:
            return
        CLEANUP_EVENTS.append({"adopted_reaped_pid":pid,"wait_status":status})

def cleanup(deadline):
    """One shared deadline; only Popen groups and currently adopted own children."""
    global ACTIVE
    if not ISOLATION_ESTABLISHED:
        return {"attempted":False,"complete":False,"reason":"initial isolation not established; no existing child was signalled"}
    event={"attempted":True,"initial_owned_children":own_children(),"signals":[]}
    for sig in (signal.SIGTERM,signal.SIGKILL):
        if ACTIVE is not None and ACTIVE.poll() is None:
            try:
                os.killpg(ACTIVE.pid,sig)
                event["signals"].append({"process_group":ACTIVE.pid,"signal":int(sig)})
            except ProcessLookupError:
                pass
        for pid in own_children():
            if ACTIVE is not None and pid == ACTIVE.pid:
                continue
            try:
                os.kill(pid,sig)
                event["signals"].append({"adopted_owned_pid":pid,"signal":int(sig)})
            except ProcessLookupError:
                pass
        stage_end=min(deadline,time.monotonic()+(0.3 if sig==signal.SIGTERM else 4.5))
        while time.monotonic()<stage_end:
            if ACTIVE is not None:
                ACTIVE.poll()
            reap_adopted_nonblocking()
            if not own_children():
                if ACTIVE is not None and ACTIVE.returncode is None:
                    ACTIVE.wait(timeout=max(0.001,deadline-time.monotonic()))
                event["complete"]=True
                CLEANUP_EVENTS.append(event)
                return event
            time.sleep(0.02)
    event["remaining_owned_children"]=own_children()
    event["complete"]=not event["remaining_owned_children"]
    CLEANUP_EVENTS.append(event)
    return event

def watchdog(signum,frame):
    raise TimeoutError("whole-owner 185-second watchdog; acceptance remains 180 seconds")

def stage(name,argv,cwd,env,out,wall_limit,phase_CPU_limit):
    global ACTIVE,CHILDREN_REMAINED_AFTER_NORMAL_EXIT
    need(not own_children(),"no leftover owned children before next stage")
    begin=usage(); start=time.monotonic(); code=None; launched=False
    stage_failure=None; remaining=[]; local_cleanup=None
    intent={"name":name,"argv":argv,"cwd":str(cwd),"wall_acceptance_seconds":wall_limit,
            "CPU_acceptance_seconds":phase_CPU_limit,"before":begin,
            "automatic_retry":False}
    try:
        write_json(out/(name+"_INTENT.json"),intent)
        logs=out/"logs";logs.mkdir(exist_ok=True)
        with (logs/(name+".stdout")).open("xb") as so,(logs/(name+".stderr")).open("xb") as se:
            ACTIVE=subprocess.Popen(argv,cwd=cwd,env=env,stdin=subprocess.DEVNULL,
                                    stdout=so,stderr=se,start_new_session=True)
            launched=True;OWNED_PROCESS_GROUPS.append(ACTIVE.pid)
            while ACTIVE.poll() is None:
                if time.monotonic()-start > wall_limit:
                    raise TimeoutError(name+" wall deadline exceeded")
                # Accrued returned-child and owner work only. The in-flight
                # compiler/kernel's work remains unknown until it is reaped.
                if usage()["combined_CPU_seconds"]-begin["combined_CPU_seconds"] > phase_CPU_limit:
                    raise TimeoutError(name+" accrued CPU guard exceeded")
                time.sleep(0.02)
            code=ACTIVE.wait();ACTIVE=None
        remaining=own_children()
        if remaining:
            CHILDREN_REMAINED_AFTER_NORMAL_EXIT=True
            local_cleanup=cleanup(time.monotonic()+5.0)
        reap_adopted_nonblocking()
    except BaseException:
        stage_failure=traceback.format_exc()
        try:
            local_cleanup=cleanup(time.monotonic()+5.0)
            if ACTIVE is not None and ACTIVE.poll() is not None:
                code=ACTIVE.wait();ACTIVE=None
        except BaseException:
            local_cleanup={"complete":False,"cleanup_failure":traceback.format_exc()}
    end=usage()
    record={"name":name,"launched":launched,"exit_code":code,"failure":stage_failure,
            "owner_CPU_seconds":end["owner_CPU_seconds"]-begin["owner_CPU_seconds"],
            "waited_CPU_seconds":end["waited_child_CPU_seconds"]-begin["waited_child_CPU_seconds"],
            "combined_CPU_seconds":end["combined_CPU_seconds"]-begin["combined_CPU_seconds"],
            "wall_seconds":time.monotonic()-start,
            "normal_exit_had_owned_children":bool(remaining),
            "remaining_owned_children":own_children(),"cleanup":local_cleanup}
    # Costs and failure detail are persisted before any acceptance or rethrow.
    write_json(out/(name+"_COST.json"),record)
    need(stage_failure is None,"stage failed with full retained receipt: "+name)
    need(code==0,"stage nonzero exit: "+name)
    need(not remaining and not record["remaining_owned_children"],
         "normal exit had remaining descendants; cleanup cannot convert it to success")
    need(record["combined_CPU_seconds"]<=phase_CPU_limit and record["wall_seconds"]<=wall_limit,
         "stage acceptance budget exceeded: "+name)
    return record

def copy_registry(protocol,root,out):
    raw=verify_pin(root,protocol["registry_manifest"])
    manifest=exact_json(raw)
    need(len(manifest)==45,"fixed full offline registry snapshot has 45 files")
    original=Path(protocol["registry_source_root"])
    target=out/"cargo_home"/"registry"
    copied=[]
    for name,pin in sorted(manifest.items()):
        path=Path(name)
        need(path.parts[0]=="registry_snapshot" and ".." not in path.parts,"fixed registry path")
        raw=ordinary(original/path)
        need(len(raw)==pin["bytes"] and sha(raw)==pin["sha256"],"original frozen registry hash")
        dest=target/Path(*path.parts[1:])
        got=write_bytes(dest,raw)
        copied.append({"original_name":name,"bytes":got["bytes"],"sha256":got["sha256"]})
    write_json(out/"PRIVATE_REGISTRY_COPY.json",{"source_root":str(original),"manifest_sha256":sha(verify_pin(root,protocol["registry_manifest"])),"copied_files":copied,"files":45,"network_GETs":0})
    return out/"cargo_home"

def collect_files(out):
    selected=[]
    skip={"target","cargo_home","temporary"}
    for p in sorted(out.rglob("*")):
        rel=p.relative_to(out)
        if not p.is_file() or any(part in skip for part in rel.parts) or p.name in ("FAILURE_RECEIPT_RESERVE.bin","COMPLETE_OR_FAILED_PRIVATE.zip","OWNER_RESULT.json","OWNER_COMPLETE_COST.json"):
            continue
        raw=ordinary(p)
        selected.append({"path":rel.as_posix(),"bytes":len(raw),"sha256":sha(raw)})
    return selected

def finalize_archive(out):
    files=collect_files(out)
    manifest_raw=(json.dumps({"files":files,"excluded_build_cache_and_target":"remain intact on owner host; the copied executed ELF and complete build logs are included"},sort_keys=True,indent=2)+"\n").encode()
    manifest_path=out/"PRE_ARCHIVE_FILE_MANIFEST.json"
    write_bytes(manifest_path,manifest_raw)
    files.append({"path":manifest_path.name,"bytes":len(manifest_raw),"sha256":sha(manifest_raw)})
    archive=out/"COMPLETE_OR_FAILED_PRIVATE.zip"
    with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for pin in files:
            raw=ordinary(relative(out,pin["path"]))
            need(len(raw)==pin["bytes"] and sha(raw)==pin["sha256"],"output changed before archive")
            z.writestr(pin["path"],raw)
    with archive.open("rb") as archive_file:
        os.fsync(archive_file.fileno())
    with zipfile.ZipFile(archive) as z:
        need(set(z.namelist())=={x["path"] for x in files},"archive member set")
        for pin in files:
            raw=z.read(pin["path"])
            need(len(raw)==pin["bytes"] and sha(raw)==pin["sha256"],"archive complete member readback")
    raw=ordinary(archive)
    return {"path":str(archive),"bytes":len(raw),"sha256":sha(raw),"members":len(files)}

def main():
    global ISOLATION_ESTABLISHED
    output=None;reserve=None;reserve_owned=False;archive=None;failure=None
    result={"schema":1,"status":"FAILED_RETAINED","complete":False,
            "whole_owner_acceptance":{"combined_CPU_seconds":90,"wall_seconds":180},
            "whole_owner_watchdog_seconds":185,
            "source_audited_fixed_three_child_schedule":["BUILD","DRIVER","CHECKER"],
            "new_seed_calls":0,"model_edit_or_optimizer_calls":0,
            "unknown_prior_recovery_job":"1a23b19546b-e37d-3800","unknown_prior_recovery_cost":None,
            "escaped_or_unobservable_descendants_proved_absent":False}
    try:
        need(len(sys.argv)==4,"owner PROTOCOL EXPECTED_PROTOCOL_SHA OUTPUT_NEW")
        need(sys.flags.optimize==0,"assert/optimization disabled launch required")
        need(sys.version_info[:3]==(3,14,4),"qualified Python version")
        pp=Path(sys.argv[1]).resolve();root=pp.parent
        raw=ordinary(pp);need(sha(raw)==sys.argv[2],"expected frozen protocol identity")
        protocol=exact_json(raw)
        need(protocol["status"]=="FROZEN_AFTER_PARENT_REVIEW" and protocol["scientific_execution_authorized"] is True,"explicit frozen execution authority")
        need(protocol["fresh_n"] is None and protocol["population_CI_enabled"] is False,"old-graph qualification only")
        need(protocol["budgets"]=={"build_CPU":60,"build_wall":100,"validation_CPU":20,"validation_wall":45,"owner_CPU":90,"owner_wall":180,"watchdog_wall":185},"fixed reviewed budget revision")
        result["protocol"]={"bytes":len(raw),"sha256":sha(raw)}
        remaining=185-(time.monotonic()-ENTRY_WALL)
        need(remaining>0,"entry-based owner deadline")
        signal.signal(signal.SIGALRM,watchdog);signal.setitimer(signal.ITIMER_REAL,remaining)
        need(not own_children(),"initial owner must have no children; never clean foreign pre-existing work")
        libc=ctypes.CDLL(None,use_errno=True)
        need(libc.prctl(36,1,0,0,0)==0,"own-child subreaper capability")
        ISOLATION_ESTABLISHED=True
        need(not own_children(),"subreaper isolation observation")
        need(root.stat().st_dev==protocol["storage"]["st_dev"]==66306,"actual authorized storage device")
        need(shutil.disk_usage(root).free>=2*(1<<30),"at least two GiB actual free storage")
        candidate=Path(sys.argv[3])
        need(candidate.parent.resolve()==root and not candidate.exists(),"new output directly below frozen owner root")
        candidate.mkdir();output=candidate
        reserve=output/"FAILURE_RECEIPT_RESERVE.bin"
        reserve_data=hashlib.shake_256(b"hepta.batch19.failure-reserve.v1").digest(1<<20)
        write_bytes(reserve,reserve_data);reserve_owned=True
        result["storage"]={"st_dev":root.stat().st_dev,"free_before_setup":shutil.disk_usage(root).free,
                           "reserve_bytes":len(reserve_data),"reserve_sha256":sha(reserve_data)}
        write_bytes(output/"PROTOCOL_FROZEN.json",raw)
        need(Path(__file__).resolve()==relative(root,protocol["owner_source"]["path"]).resolve(),"execute exact frozen owner path")
        verify_pin(root,protocol["owner_source"])
        source_manifest=exact_json(verify_pin(root,protocol["source_manifest"]))
        for pin in source_manifest["files"]:verify_pin(root,pin)
        result["source_files_verified"]=len(source_manifest["files"])
        input_pin=protocol["prepared_inputs_manifest"];input_raw=verify_pin(root,input_pin)
        input_path=relative(root,input_pin["path"]);inputs=exact_json(input_raw)
        for pin in inputs["all_files"]:verify_pin(input_path.parent,pin)
        need(len(inputs["models"])==19 and [(x["world"],x["states"]) for x in inputs["worlds"]]==[("IID_003",334),("OOD_006",239)],"complete fixed inputs")
        write_json(output/"INPUT_BINDING.json",{"manifest":input_pin,"files":inputs["all_files"],"original_training_cost":None,"original_training_cost_status":"UNKNOWN_ENOSPC_ORIGINAL_ATTEMPT"})
        for name in ("python","cargo","rustc"):
            pin=protocol["executables"][name];raw_exe=ordinary(Path(pin["path"]))
            need(len(raw_exe)==pin["bytes"] and sha(raw_exe)==pin["sha256"],"fixed executable bytes: "+name)
        need(Path(sys.executable).resolve()==Path(protocol["executables"]["python"]["path"]).resolve(),"actual Python path")
        cargo_home=copy_registry(protocol,root,output)
        temporary=output/"temporary";temporary.mkdir()
        toolbin=str(Path(protocol["executables"]["rustc"]["path"]).parent)
        env={"PATH":toolbin+":/usr/bin:/bin","LANG":"C.UTF-8","LC_ALL":"C.UTF-8","TZ":"UTC",
             "CARGO_HOME":str(cargo_home),"CARGO_TARGET_DIR":str(output/"target"),
             "CARGO_NET_OFFLINE":"true","CARGO_BUILD_JOBS":"1",
             "RUSTC":protocol["executables"]["rustc"]["path"],
             "TMPDIR":str(temporary)}
        result["build_environment"]=env
        result["build"]=stage("BUILD",[protocol["executables"]["cargo"]["path"],"build","--offline","--locked","--release","--jobs","1","--manifest-path",str(root/"Cargo.toml"),"--bin","hepta-batch19-qualification"],root,env,output,100,60)
        built=output/"target"/"release"/"hepta-batch19-qualification"
        # Cargo may hard-link its public target to deps. Copy immutable bytes
        # into a new private inode, then execute that exact SHA-bound copy.
        meta=built.lstat();need(built.is_file() and not built.is_symlink(),"built executable regular")
        elf_raw=built.read_bytes();need(len(elf_raw)==meta.st_size,"complete built ELF")
        elf=output/"bin"/"hepta-batch19-qualification"
        result["elf"]=write_bytes(elf,elf_raw);elf.chmod(0o500)
        vstart=usage();vwall=time.monotonic()
        result["driver"]=stage("DRIVER",[str(elf),str(pp),sys.argv[2],str(input_path),str(output/"driver")],root,env,output,45,20)
        remaining_wall=45-(time.monotonic()-vwall)
        remaining_cpu=20-(usage()["combined_CPU_seconds"]-vstart["combined_CPU_seconds"])
        need(remaining_wall>0 and remaining_cpu>0,"shared validation budget remains for independent checker")
        result["checker"]=stage("CHECKER",[protocol["executables"]["python"]["path"],"-I","-B",str(root/"check.py"),str(pp),sys.argv[2],str(input_path),str(output/"driver"),str(elf),str(output/"checker")],root,env,output,remaining_wall,remaining_cpu)
        check_raw=ordinary(output/"checker"/"CHECK_RESULT.json");check=exact_json(check_raw)
        check_cost=exact_json(ordinary(output/"checker"/"CHECK_COMPLETE_COST.json"))
        driver=exact_json(ordinary(output/"driver"/"DRIVER_RESULT.json"))
        need(check["complete"] is True and check["status"]=="PASS_ALL38_OLD_REFERENCE_PARITIES_AND_FIXED_CONTROLS","complete independent checker")
        need(check["complete_models_checked"]==38 and check["exact_values_compared"]==10887 and check["q_words_compared"]==32661,"complete fixed scientific comparison counts")
        need(check["protocol_sha256"]==sys.argv[2] and check["inputs_sha256"]==sha(input_raw),"checker protocol/input binding")
        need(check_cost["result"]=={"bytes":len(check_raw),"sha256":sha(check_raw)} and check_cost["status"]==check["status"],"checker complete receipt binding")
        need(all(finite_nonnegative(check_cost[k]) for k in ("self_CPU_seconds","wall_seconds")),"finite checker cost record")
        need(driver["complete"] is True and len(driver["normal_worlds"])==2 and len(driver["negative_controls"])==5,"complete driver schedule")
        need(driver["driver_elf"]=={"bytes":len(elf_raw),"sha256":sha(elf_raw)},"driver actual ELF identity")
        vend=usage()
        result["validation"]={"combined_CPU_seconds":vend["combined_CPU_seconds"]-vstart["combined_CPU_seconds"],
                              "wall_seconds":time.monotonic()-vwall}
        need(result["validation"]["combined_CPU_seconds"]<=20 and result["validation"]["wall_seconds"]<=45,"shared full validation cap")
        need(ordinary(pp)==raw,"frozen protocol changed")
        for pin in source_manifest["files"]:verify_pin(root,pin)
        for pin in inputs["all_files"]:verify_pin(input_path.parent,pin)
        need(not own_children() and not CHILDREN_REMAINED_AFTER_NORMAL_EXIT,"clean complete child family")
        result["scientific_and_identity_gates_complete"]=True
    except BaseException:
        failure=traceback.format_exc()
        result["failure"]=failure
        try:result["cleanup"]=cleanup(time.monotonic()+5)
        except BaseException:result["cleanup_failure"]=traceback.format_exc()
    if output is not None:
        try:
            if failure is not None:write_json(output/"FAILURE.json",{"failure":failure,"cleanup_events":CLEANUP_EVENTS,"observed_cost":usage()})
            archive=finalize_archive(output)
        except BaseException:
            result["archive_failure"]=traceback.format_exc();failure=failure or result["archive_failure"]
    if reserve_owned:
        try:reserve.unlink();reserve_owned=False
        except BaseException:
            result["reserve_release_failure"]=traceback.format_exc();failure=failure or result["reserve_release_failure"]
    try:
        remaining=own_children() if ISOLATION_ESTABLISHED else None
        final=usage()
        no_failure_file=output is not None and not (output/"FAILURE.json").exists()
        complete=(failure is None and result.get("scientific_and_identity_gates_complete") is True and archive is not None
                  and remaining==[] and not CHILDREN_REMAINED_AFTER_NORMAL_EXIT and no_failure_file
                  and final["combined_CPU_seconds"]<=90 and final["owner_wall_seconds"]<=180)
        result.update(status="COMPLETE_OLD_GRAPH_BATCH19_QUALIFICATION" if complete else "FAILED_INCOMPLETE_OR_OVER_BUDGET_RETAINED",
                      complete=complete,cost_through_all_substantive_hashing_and_archive_readback=final,
                      remaining_owned_children=remaining,archive=archive,cleanup_events=CLEANUP_EVENTS,
                      prior_child_rusage_at_entry=CHILD_CPU_START,
                      excluded_tail="only final small owner receipts, their readback and process exit; no scientific or large-file work")
        if output is not None:
            rp=write_json(output/"OWNER_RESULT.json",result)
            complete_cost={"status":result["status"],"complete":complete,"result":rp,
                           "measured_through_result_receipt":usage(),
                           "excluded_tail":"this final small cost receipt/readback/stdout/exit",
                           "authoritative_acceptance_snapshot":final}
            write_json(output/"OWNER_COMPLETE_COST.json",complete_cost)
        print(json.dumps(result,sort_keys=True,allow_nan=False))
        signal.setitimer(signal.ITIMER_REAL,0)
        return 0 if complete else 1
    except BaseException:
        result.update(complete=False,status="FAILED_FINAL_RECEIPT_RETAINED_OR_STDOUT_ONLY",
                      final_receipt_failure=traceback.format_exc())
        try:result["final_observed_cost"]=usage()
        except BaseException:pass
        print(json.dumps(result,sort_keys=True,allow_nan=False))
        signal.setitimer(signal.ITIMER_REAL,0)
        return 1

if __name__=="__main__":
    sys.exit(main())
