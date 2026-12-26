"""One current-executor child for fixed T4/C593, with independent wait4."""
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import time
import traceback
import zipfile
sys.dont_write_bytecode = True
KEY = "wsp601614-gate4-c593-phase-one-separation-20261221-v1"
MAX_FILE, MAX_RAW, MAX_ZIP = 4194304, 33554432, 37748736
BASE = Path(__file__).resolve().parent

def need(ok, message):
    if not ok:
        raise ValueError(message)

def canon(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")

def read_file(path, pin=None, cap=MAX_FILE):
    p = Path(path)
    need(p.is_absolute() and p.resolve() == p and not p.is_symlink(), "real absolute origin")
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        a = os.fstat(f.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and
             0 <= a.st_size <= cap, "bounded regular origin")
        raw = f.read(a.st_size + 1)
        b = os.fstat(f.fileno())
    fields = ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")
    need(len(raw) == a.st_size and all(getattr(a,k) == getattr(b,k) for k in fields),
         "stable complete origin")
    if pin is not None:
        need(len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == pin["sha256"],
             "whole-byte origin pin")
    return raw

def save(path, raw, cap=MAX_FILE):
    need(type(raw) is bytes and len(raw) <= cap, "bounded new output")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        done = 0
        while done < len(raw):
            n = os.write(fd, raw[done:])
            need(n > 0, "positive partial-write progress")
            done += n
        os.fsync(fd)
    finally:
        os.close(fd)
    need(read_file(path, cap=cap) == raw, "new artifact full readback")
    return {"path":str(path),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def failure(stage, exc):
    return {"stage":stage,"type":type(exc).__name__,"message":str(exc)[:3000],
            "traceback":traceback.format_exc()[-10000:]}

def usage(r):
    names = ("ru_utime","ru_stime","ru_maxrss","ru_ixrss","ru_idrss","ru_isrss",
             "ru_minflt","ru_majflt","ru_nswap","ru_inblock","ru_oublock",
             "ru_msgsnd","ru_msgrcv","ru_nsignals","ru_nvcsw","ru_nivcsw")
    return {n:getattr(r,n) for n in names}

def parent_limits():
    values = {resource.RLIMIT_CPU:(8,34),resource.RLIMIT_AS:(805306368,)*2,
              resource.RLIMIT_FSIZE:(41943040,)*2,resource.RLIMIT_NOFILE:(128,)*2,
              resource.RLIMIT_CORE:(0,0)}
    before = {str(k):list(resource.getrlimit(k)) for k in values}
    for k,v in values.items():
        hard = resource.getrlimit(k)[1]
        need(hard == resource.RLIM_INFINITY or hard >= v[1], "cannot raise inherited hard limit")
        resource.setrlimit(k,v)
    signal.alarm(90)
    return {"before":before,"before_fork":{str(k):list(resource.getrlimit(k)) for k in values},
            "parent_CPU_after_successful_Popen":[8,10],"parent_wall_alarm":90,
            "aggregate_after_Popen_parent_child_CPU_hard_upper":41,
            "conservative_temporary_parent_plus_child_hard_sum":65,
            "no_single_aggregate_CPU_limit_claimed":True,
            "resource_limits_are_per_process":True}

def child_setup():
    os.setsid()
    for kind, value in {resource.RLIMIT_CPU:(30,31),resource.RLIMIT_AS:(536870912,)*2,
                        resource.RLIMIT_FSIZE:(4194304,)*2,resource.RLIMIT_NOFILE:(64,)*2,
                        resource.RLIMIT_CORE:(0,0)}.items():
        resource.setrlimit(kind,value)
    os.sched_setaffinity(0,{0})
    priority = os.getpriority(os.PRIO_PROCESS,0)
    need(priority <= 15, "cannot raise scheduling priority")
    os.nice(15-priority)
    os.umask(0o077)

def collect(root):
    objects, total = [], 0
    for top in (root/"control",root/"entry",root/"scientific"):
        for directory, dirs, files in os.walk(top, followlinks=False):
            need(len(dirs)+len(files) <= 160, "bounded output directory")
            for name in dirs:
                need(not (Path(directory)/name).is_symlink(), "no symlink directory")
            for name in files:
                need(len(objects) < 160, "bounded retained file count")
                path = Path(directory)/name
                raw = read_file(path)
                total += len(raw)
                need(total <= MAX_RAW, "complete prefix total cap")
                objects.append((path.relative_to(root).as_posix(),raw))
    objects.sort()
    manifest = {"schema":"hepta.gate4.complete-prefix.v4","key":KEY,"raw_bytes":total,
                "files":[{"name":name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
                         for name,raw in objects],
                "partial_and_failed_originals_retained":True,
                "process_receipt_external_to_archive":True}
    manifest_raw = canon(manifest)
    need(len(manifest_raw) <= 262144, "manifest cap")
    stream = io.BytesIO()
    with zipfile.ZipFile(stream,"w",compression=zipfile.ZIP_STORED,allowZip64=False) as z:
        for name,raw in objects+[("ARCHIVE_MANIFEST.json",manifest_raw)]:
            info = zipfile.ZipInfo(name, date_time=(2026,12,21,0,0,0))
            info.compress_type = zipfile.ZIP_STORED
            info.external_attr = 0o100600 << 16
            z.writestr(info,raw)
            need(stream.tell() <= MAX_ZIP, "archive cap during creation")
    blob = stream.getvalue()
    need(len(blob) <= MAX_ZIP, "whole archive cap")
    archive = save(root/"OUTPUTS.zip",blob,MAX_ZIP)
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        need(z.namelist() == [n for n,_ in objects]+["ARCHIVE_MANIFEST.json"], "archive member axis")
        for name,raw in objects+[("ARCHIVE_MANIFEST.json",manifest_raw)]:
            need(z.read(name) == raw, "archive complete member readback")
    saved_manifest = save(root/"OUTPUT_MANIFEST.json",manifest_raw)
    return {"archive":archive,"manifest":saved_manifest,"raw_files":len(objects),"raw_bytes":total}

def main():
    need(len(sys.argv) == 1, "no alternate execution arguments")
    sys.stderr.write("gate4_supervisor_reached\n")
    sys.stderr.flush()
    started, own_cpu = time.monotonic(), time.process_time()
    os.umask(0o077)
    limits = parent_limits()
    envelope_raw = read_file(BASE/"ENVELOPE_FROZEN.json")
    envelope = json.loads(envelope_raw)
    need(envelope["key"] == KEY and envelope["schema"] == "hepta.gate4.local-envelope.v4",
         "frozen envelope")
    protocol_raw = read_file(envelope["protocol"]["path"],envelope["protocol"])
    protocol = json.loads(protocol_raw)
    need(protocol["key"] == KEY and protocol["execution_root"] == envelope["execution_root"],
         "same protocol and output identity")
    root, claim = Path(envelope["execution_root"]),Path(envelope["claim_path"])
    workspace = Path("/workspace/scratch/601614ff46a5/wsp_v57_recovery")
    need(root.parent == workspace and claim.parent == workspace and
         root.resolve() == root and claim.resolve() == claim and
         not root.exists() and not claim.exists(), "new exact workspace root and durable claim")
    root.mkdir(mode=0o700)
    for name in ("control","entry","scientific"):
        (root/name).mkdir(mode=0o700)
    save(claim,canon({"key":KEY,"envelope_sha256":hashlib.sha256(envelope_raw).hexdigest(),
                     "protocol_sha256":envelope["protocol"]["sha256"],"parent_pid":os.getpid(),
                     "at_most_one_Popen":True}))
    errors, stages, child_usage, child_pid, child_rc = [], [], None, None, None
    process = None
    launch_intent = unknown_launch = timed_out = False
    child_wait_wall = None
    preflight_ok = postflight_ok = False
    collection = None
    entry_result = None
    save(root/"control/PARENT_BEFORE.json",canon({"key":KEY,"limits":limits,
          "parent_CPU_start_snapshot":own_cpu,"parent_PID":os.getpid(),
          "envelope_sha256":hashlib.sha256(envelope_raw).hexdigest()}))
    try:
        need(read_file(__file__,envelope["parent"]) == Path(__file__).read_bytes(), "actual supervisor")
        for pin in envelope["closure"]:
            read_file(pin["path"],pin)
        read_file(envelope["python"]["path"],envelope["python"],cap=67108864)
        need(0 in os.sched_getaffinity(0), "CPU0 available")
        stages.append("complete_source_and_input_preflight")
        preflight_ok = True
        argv = [envelope["python"]["path"],"-I","-S","-B","-u",protocol["entry"]["path"],
                envelope["protocol"]["path"],envelope["protocol"]["sha256"],str(root)]
        need(argv == envelope["child_argv"], "frozen unique child argv")
        env = {"PATH":"/usr/bin:/bin","LANG":"C.UTF-8","LC_ALL":"C.UTF-8","TZ":"UTC",
               "PYTHONHASHSEED":"0","PYTHONDONTWRITEBYTECODE":"1"}
        for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS",
                     "NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS"):
            env[name]="1"
        save(root/"control/LAUNCH_INTENT.json",canon({"key":KEY,"argv":argv,"environment":env,
             "Popen_intents":1,"child_CPU":[30,31],"child_wall45":True,
             "source_or_science_started_not_inferred_from_intent":True}))
        launch_intent = True
        with (root/"control/STDOUT.log").open("xb") as out, (root/"control/STDERR.log").open("xb") as err:
            start_wait = time.monotonic()
            try:
                process = subprocess.Popen(argv,cwd=str(root),env=env,stdin=subprocess.DEVNULL,
                                           stdout=out,stderr=err,preexec_fn=child_setup,close_fds=True)
                child_pid = process.pid
                resource.setrlimit(resource.RLIMIT_CPU,(8,10))
                save(root/"control/PID.json",canon({"pid":child_pid,"Popen_returned":True,
                     "target_entry_started_not_inferred_from_Popen":True,
                     "parent_CPU_after_Popen":list(resource.getrlimit(resource.RLIMIT_CPU))}))
                while True:
                    pid,status,ru = os.wait4(child_pid,os.WNOHANG)
                    if pid == child_pid:
                        child_rc = os.waitstatus_to_exitcode(status)
                        process.returncode = child_rc
                        child_usage = usage(ru)
                        break
                    if time.monotonic()-start_wait > 45.0:
                        timed_out = True
                        try:
                            os.killpg(child_pid,signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                        pid,status,ru = os.wait4(child_pid,0)
                        need(pid == child_pid, "same child waited after timeout")
                        child_rc = os.waitstatus_to_exitcode(status)
                        process.returncode = child_rc
                        child_usage = usage(ru)
                        break
                    time.sleep(0.025)
            except BaseException:
                unknown_launch = child_pid is None
                raise
            finally:
                child_wait_wall = time.monotonic()-start_wait
                out.flush(); err.flush()
                os.fsync(out.fileno()); os.fsync(err.fileno())
        stages.append("child_wait4_terminal")
        if (root/"entry/ENTRY_RESULT.json").exists():
            entry_result = json.loads(read_file(root/"entry/ENTRY_RESULT.json"))
            need(entry_result["key"] == KEY and
                 entry_result["protocol_sha256"] == envelope["protocol"]["sha256"],
                 "actual entry identity")
        for pin in envelope["closure"]:
            read_file(pin["path"],pin)
        read_file(envelope["python"]["path"],envelope["python"],cap=67108864)
        need(read_file(BASE/"ENVELOPE_FROZEN.json") == envelope_raw, "envelope unchanged")
        postflight_ok = True
        stages.append("source_and_input_postflight")
    except BaseException as exc:
        errors.append(failure("execution_or_binding",exc))
        if process is not None and process.returncode is None:
            try:
                os.killpg(process.pid,signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                pid,status,ru = os.wait4(process.pid,0)
                child_rc = os.waitstatus_to_exitcode(status)
                process.returncode = child_rc
                child_usage = usage(ru)
            except BaseException as wait_exc:
                errors.append(failure("cleanup_wait4",wait_exc))
    finally:
        try:
            save(root/"control/PARENT_OBSERVATION.json",canon({
                "key":KEY,"completed_stages":stages,"preflight_ok":preflight_ok,
                "postflight_ok":postflight_ok,"launch_intent":launch_intent,
                "unknown_launch_outcome":unknown_launch,"child_pid":child_pid,
                "child_returncode":child_rc,"timeout":timed_out,"errors":errors,
                "wait4_rusage":child_usage,"Popen_to_wait4_wall":child_wait_wall,
                "parent_direct_LP_RREF_Actor_DP_or_native_calls":0}))
            collection = collect(root)
        except BaseException as exc:
            errors.append(failure("complete_prefix_collection",exc))
        signal.alarm(0)
    overall = (preflight_ok and postflight_ok and child_rc == 0 and not timed_out and
               not unknown_launch and not errors and entry_result is not None and
               entry_result.get("overall_passed") is True and collection is not None)
    receipt = {"schema":"hepta.gate4.process-receipt.v4","key":KEY,"overall_passed":overall,
               "envelope_sha256":hashlib.sha256(envelope_raw).hexdigest(),
               "protocol_sha256":envelope["protocol"]["sha256"],
               "Popen_intents":int(launch_intent),"child_pid":child_pid,
               "child_returncode":child_rc,"timeout":timed_out,
               "unknown_launch_outcome":unknown_launch,"errors":errors,
               "wait4_rusage":child_usage,
               "wait4_CPU":None if child_usage is None else child_usage["ru_utime"]+child_usage["ru_stime"],
               "Popen_to_wait4_wall":child_wait_wall,
               "parent_self_CPU_delta":time.process_time()-own_cpu,
               "parent_wall_elapsed":time.monotonic()-started,
               "collection":collection,"entry_result":entry_result,
               "parent_direct_target_calls":0,"retry_or_second_child":False,
               "raw_outputs_start_in_workspace":True}
    pin = save(root/"PROCESS_RECEIPT.json",canon(receipt))
    print(json.dumps({"key":KEY,"overall_passed":overall,"process_receipt":pin,
                      "collection":collection},sort_keys=True),flush=True)
    return 0 if overall else 2

if __name__ == "__main__":
    raise SystemExit(main())


