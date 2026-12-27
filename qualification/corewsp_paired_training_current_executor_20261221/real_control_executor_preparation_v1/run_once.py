"""One isolated executor child for one frozen supplementary W/G case; no retry."""
from __future__ import annotations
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
KEY = None
KEYS = ("wsp601614-corewsp-adam-paired-churn-20261221-v1",
        "wsp601614-corewsp-adam-paired-credit-20261221-v1",
        "wsp601614-corewsp-adam-paired-blood-20261221-v1")
MAX_FILE, MAX_RAW, MAX_ZIP = 4194304, 3538944, 4194304

def need(ok, message):
    if not bool(ok):
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def canonical(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()

def raw_file(path, pin=None, cap=MAX_FILE):
    p = Path(path)
    need(p.is_absolute() and p.resolve() == p and not p.is_symlink(), "real absolute origin")
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        first = os.fstat(f.fileno())
        need(stat.S_ISREG(first.st_mode) and first.st_nlink == 1
             and 0 <= first.st_size <= cap, "bounded single regular original")
        raw = f.read(first.st_size + 1)
        last = os.fstat(f.fileno())
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    need(len(raw) == first.st_size and all(getattr(first,k) == getattr(last,k) for k in fields),
         "stable complete original")
    if pin is not None:
        need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "whole original pin")
    return raw

def save_new(path, raw, cap=MAX_FILE):
    need(len(raw) <= cap, "bounded new output")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    done = 0
    try:
        while done < len(raw):
            n = os.write(fd, raw[done:])
            need(type(n) is int and 0 < n <= len(raw)-done, "positive bounded write")
            done += n
        os.fsync(fd)
    finally:
        os.close(fd)
    need(raw_file(path, cap=cap) == raw, "whole new output readback")
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}

def failure(stage, exc):
    return {"stage": stage, "type": type(exc).__name__, "message": str(exc)[:2000],
            "traceback": traceback.format_exc()[-8000:]}

def rusage_fields(r):
    names = ("ru_utime", "ru_stime", "ru_maxrss", "ru_ixrss", "ru_idrss", "ru_isrss",
             "ru_minflt", "ru_majflt", "ru_nswap", "ru_inblock", "ru_oublock",
             "ru_msgsnd", "ru_msgrcv", "ru_nsignals", "ru_nvcsw", "ru_nivcsw")
    return {name: getattr(r, name) for name in names}

def parent_limits():
    values = {resource.RLIMIT_CPU: (8,49), resource.RLIMIT_AS: (1073741824,)*2,
              resource.RLIMIT_FSIZE: (8388608,)*2, resource.RLIMIT_NOFILE: (128,)*2,
              resource.RLIMIT_CORE: (0,0)}
    before = {str(k): list(resource.getrlimit(k)) for k in values}
    for kind, limits in values.items():
        hard = resource.getrlimit(kind)[1]
        need(hard == resource.RLIM_INFINITY or hard >= limits[1], "parent cannot raise inherited hard cap")
        resource.setrlimit(kind, limits)
    signal.alarm(90)
    return {"before": before, "after": {str(k):list(resource.getrlimit(k)) for k in values},
            "wall_alarm_seconds": 90, "not_aggregate_parent_plus_child_CPU_limit": True}

def configure_child(affinity):
    os.setsid()
    values = {resource.RLIMIT_CPU: (45,46), resource.RLIMIT_AS: (1073741824,)*2,
              resource.RLIMIT_FSIZE: (4194304,)*2, resource.RLIMIT_NOFILE: (64,)*2,
              resource.RLIMIT_CORE: (0,0)}
    for kind, limits in values.items():
        resource.setrlimit(kind, limits)
    os.sched_setaffinity(0, {affinity})
    current = os.getpriority(os.PRIO_PROCESS, 0)
    need(current <= 15, "cannot silently undo lower priority")
    os.nice(15-current)
    os.umask(0o077)

def make_archive(root):
    allowed = (root/"control", root/"work")
    contents, total = [], 0
    for top in allowed:
        if not top.exists():
            continue
        need(top.is_dir() and not top.is_symlink(), "real output prefix root")
        for directory, dirs, files in os.walk(top, followlinks=False):
            need(len(dirs)+len(files) <= 280, "bounded output directory")
            for name in dirs:
                need(not (Path(directory)/name).is_symlink(), "no linked output directory")
            for name in files:
                path = Path(directory)/name
                rel = path.relative_to(root).as_posix()
                need(len(contents) < 280, "bounded full prefix count")
                raw = raw_file(path)
                total += len(raw)
                need(total <= MAX_RAW, "bounded all actual prefixes")
                contents.append((rel, raw))
    contents.sort()
    manifest = {"schema":"corewsp-paired-case-local-prefix-v1", "key":KEY,
                "raw_bytes":total, "files":[{"path":n,"bytes":len(b),"sha256":sha(b)}
                                             for n,b in contents],
                "partial_or_failed_originals_are_retained":True,
                "parent_receipt_is_external_to_avoid_recursive_archive":True}
    manifest_raw = canonical(manifest)
    need(len(manifest_raw) <= 131072, "bounded archive manifest")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_STORED, allowZip64=False) as z:
        for name, raw in contents+[("ARCHIVE_MANIFEST.json",manifest_raw)]:
            info = zipfile.ZipInfo(name,(1980,1,1,0,0,0))
            info.external_attr = (stat.S_IFREG|0o600)<<16
            z.writestr(info,raw)
    raw = buffer.getvalue()
    need(len(raw) <= MAX_ZIP, "complete output ZIP cap")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        need(len(z.infolist()) == len(contents)+1, "complete original ZIP namespace")
        for name, data in contents:
            need(z.read(name) == data, "every original prefix ZIP readback")
        need(z.read("ARCHIVE_MANIFEST.json") == manifest_raw, "manifest ZIP readback")
    return {"ZIP":save_new(root/"OUTPUTS.zip",raw), "original_file_count":len(contents),
            "original_bytes":total, "all_originals_roundtrip":True}

def main():
    global KEY
    need(len(sys.argv)==3, "one frozen envelope and digest")
    ep = Path(sys.argv[1]).resolve()
    eraw = raw_file(ep, cap=131072)
    need(sha(eraw)==sys.argv[2], "exact request envelope")
    env = json.loads(eraw)
    KEY=env["key"]
    need(KEY in KEYS and env["root_review_required"] is True, "fixed paired case identity")
    need(Path(__file__).resolve()==Path(env["parent"]["path"]), "fixed parent origin")
    raw_file(__file__,env["parent"])
    py = env["python"]
    need(Path(sys.executable).resolve()==Path(py["path"]), "same observed executor Python")
    raw_file(py["path"],py,67108864)
    limits = parent_limits()
    start, cpu = time.monotonic(), time.process_time()
    parent_before = rusage_fields(resource.getrusage(resource.RUSAGE_SELF))
    root = Path(env["execution_root"])
    need(root.is_absolute() and root.parent.is_dir() and not root.exists()
         and not root.is_symlink(), "unique absent scientific execution root")
    free = os.statvfs(root.parent)
    need(free.f_bavail*free.f_frsize >= 16777216, "at least16MiB output space")
    root.mkdir(mode=0o700,exist_ok=False)
    control = root/"control"; control.mkdir(mode=0o700)
    work_parent = root/"work"; work_parent.mkdir(mode=0o700)
    work = work_parent/KEY; work.mkdir(mode=0o700)
    save_new(control/"CLAIM.json",canonical({"key":KEY,"pid":os.getpid(),
        "envelope_sha256":sys.argv[2],"no_automatic_retry":True,"claim_is_intent_only":True}))
    errors, signals = [], []
    stage, attempt, process, child_usage, exit_code = "whole_source_metadata_preflight", False, None, None, None
    returned, timed_out, unchanged, archive, entry, entry_pin = False, False, False, None, None, None
    try:
        for pin in env["all_preparation_pins"]:
            raw_file(pin["path"],pin)
        protocol = json.loads(raw_file(env["protocol"]["path"],env["protocol"]))
        need(protocol["key"]==KEY and protocol["ready_for_science"] is True,
             "same actual-bound paired protocol")
        affinity = sorted(os.sched_getaffinity(0))
        need(affinity, "current allowed CPU set")
        need(protocol["cpu"] in affinity, "frozen CPU remains available")
        affinity = [protocol["cpu"]]
        child_env = dict(os.environ)
        removed = []
        for name in ("PYTHONPATH","PYTHONHOME","PYTHONSTARTUP","LD_PRELOAD","LD_LIBRARY_PATH"):
            if name in child_env:
                removed.append(name); child_env.pop(name)
        for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS",
                     "NUMEXPR_NUM_THREADS","NUMEXPR_MAX_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS"):
            child_env[name]="1"
        child_env["PYTHONDONTWRITEBYTECODE"]="1"
        child_env["HEPTA_PAIRED_INPUT_ROOT"]=env["preparation_root"]
        child_env["PYTHONHASHSEED"]="0" # requested only; -I ignores Python environment
        args=[py["path"],"-I","-B",env["entry"]["path"],
              env["protocol"]["path"],env["protocol"]["sha256"]]
        save_new(control/"PREFLIGHT.json",canonical({"key":KEY,"python":py,
            "all_preparation_pins":env["all_preparation_pins"],"argv":args,
            "parent_limits":limits,"child_affinity":[affinity[0]],
            "removed_environment_keys":removed,"metadata_is_new_executor":True,
            "old_Colab_profile_not_claimed":True,"target_calls_before_launch":0}))
        stage="single_child_Popen"
        save_new(control/"CHILD_INTENT.json",canonical({"key":KEY,"argv":args,
            "intent_is_not_confirmed_target_execution":True}))
        attempt=True
        t_child=time.monotonic()
        with (control/"stdout.log").open("xb",buffering=0) as out, \
             (control/"stderr.log").open("xb",buffering=0) as err:
            try:
                process=subprocess.Popen(args,cwd=work,env=child_env,stdin=subprocess.DEVNULL,
                    stdout=out,stderr=err,close_fds=True,
                    preexec_fn=lambda:configure_child(affinity[0]))
            finally:
                # Child can lower inherited hard49 to46; parent then retains only8/10.
                resource.setrlimit(resource.RLIMIT_CPU,(8,10))
                limits["parent_CPU_after_Popen_attempt"]=[8,10]
            save_new(control/"CHILD_STARTED.json",canonical({"pid":process.pid,
                "Popen_returned":True,"child_target_result_not_yet_observed":True}))
            stage="independent_wait4"
            term_at=None
            while True:
                pid,status,usage=os.wait4(process.pid,os.WNOHANG)
                if pid:
                    child_usage=rusage_fields(usage)
                    exit_code=os.waitstatus_to_exitcode(status)
                    process.returncode=exit_code
                    returned=True
                    break
                elapsed=time.monotonic()-t_child
                if elapsed>=60 and term_at is None:
                    timed_out=True;term_at=time.monotonic()
                    try:os.killpg(process.pid,signal.SIGTERM);signals.append("SIGTERM")
                    except ProcessLookupError:signals.append("SIGTERM_group_already_absent")
                elif term_at is not None and time.monotonic()-term_at>=1 and "SIGKILL" not in signals:
                    signals.append("SIGKILL")
                    try:os.killpg(process.pid,signal.SIGKILL)
                    except ProcessLookupError:signals.append("SIGKILL_group_already_absent")
                time.sleep(.02)
            os.fsync(out.fileno());os.fsync(err.fileno())
        stage="entry_receipt_readback"
        if (work/"ENTRY_RESULT.json").exists():
            entry_raw=raw_file(work/"ENTRY_RESULT.json",cap=131072)
            entry=json.loads(entry_raw)
            entry_pin={"path":str(work/"ENTRY_RESULT.json"),
                       "bytes":len(entry_raw),"sha256":sha(entry_raw)}
    except BaseException as exc:
        errors.append(failure(stage,exc))
    finally:
        if process is not None and not returned:
            # Reap only our one child; never start a replacement.
            try:
                try:os.killpg(process.pid,signal.SIGKILL);signals.append("finally_SIGKILL")
                except ProcessLookupError:signals.append("finally_group_already_absent")
                pid,status,usage=os.wait4(process.pid,0)
                need(pid==process.pid,"original child wait4")
                exit_code=os.waitstatus_to_exitcode(status)
                process.returncode=exit_code;child_usage=rusage_fields(usage);returned=True
            except BaseException as exc:
                errors.append(failure("original_child_final_reap",exc))
        try:
            need(raw_file(ep)==eraw,"same envelope after")
            for pin in env["all_preparation_pins"]:
                raw_file(pin["path"],pin)
            raw_file(py["path"],py,67108864)
            unchanged=True
        except BaseException as exc:
            errors.append(failure("source_and_input_closeout",exc))
        try:archive=make_archive(root)
        except BaseException as exc:errors.append(failure("whole_original_archive",exc))
    body_qualified=bool(entry and entry.get("key")==KEY
        and entry.get("entry_completed") is True and entry.get("scientific_completed") is True
        and not entry.get("errors") and entry.get("denied",{}).get("count")==0
        and entry.get("source_and_provenance_unchanged") is True
        and entry.get("closeout",{}).get("all_evidence_closed_and_readback") is True)
    completed=bool(attempt and process is not None and returned and exit_code==0
        and not timed_out and body_qualified and unchanged and archive
        and archive["all_originals_roundtrip"] and not errors)
    parent_after=rusage_fields(resource.getrusage(resource.RUSAGE_SELF))
    receipt={"schema":"corewsp-paired-case-executor-process-v1","key":KEY,
        "success":completed,"scientific_completed":completed,
        "entry_qualification_passed":body_qualified,"collection_complete":bool(archive),
        "child_Popen_attempted":attempt,"child_Popen_returned":process is not None,
        "child_pid":None if process is None else process.pid,
        "child_wait4_returned":returned,"child_exit_code":exit_code,
        "child_wait4_rusage":child_usage,"timeout":timed_out,"signals":signals,
        "errors":errors,"all_original_preparation_bytes_unchanged":unchanged,
        "entry_receipt":entry_pin,
        "archive":archive,"parent_limits":limits,
        "parent_rusage_at_start":parent_before,"parent_rusage_before_receipt":parent_after,
        "parent_CPU_increment_before_receipt":time.process_time()-cpu,
        "parent_wall_increment_before_receipt":time.monotonic()-start,
        "parent_cost_excludes_child_CPU_and_final_receipt_write":True,
        "parent_plus_child_CPU_is_not_a_single_hard_RLIMIT":True,
        "child_wall_stop_60_seconds_plus_at_most_one_second_grace":True,
        "independent_parent_watchdog_for_this_one_child":True,
        "metadata_venue":"existing_executor","official_Colab_attestation":False,
        "no_automatic_retry_or_secondary_venue":True,"fixed_real_case_control_only":True,"new_synthetic_qualification_calls":0}
    pin=save_new(root/"PROCESS_RECEIPT.json",canonical(receipt),131072)
    signal.alarm(0)
    print(json.dumps({"key":KEY,"success":completed,"scientific_completed":completed,
        "child_exit_code":exit_code,"PROCESS_RECEIPT":pin},sort_keys=True),flush=True)
    return 0 if completed else 2

if __name__=="__main__":
    raise SystemExit(main())
