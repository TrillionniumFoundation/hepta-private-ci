"""SOURCE_ONLY. Inspect the exact Actions interpreter; never execute controls or a model."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import signal
import stat
import sys
import time
import traceback

REPO = "TrillionniumFoundation/hepta-private-ci"
REF = "refs/heads/research/pft-joint-transport-20261229-9712"
NAMESPACE = "pft971240-held24-runtime-stat-v1"
PREFIX = "research/pft_stable_transport_20261230_9712/runtime_weight_held24_runtime_diagnostic_v1"
LIMITS = {"wall_seconds":15, "finalization_grace_seconds":5, "cpu_soft_seconds":5,
          "cpu_hard_seconds":10, "as_bytes":134217728, "file_bytes":1048576,
          "result_bytes":262144, "exe_read_bytes":67108864, "max_ancestors":16}
SETUP = {"action":"actions/setup-python@bb5e5575e12eb054fcabfc659449102a2e4d0c9d",
         "python":"3.13.18", "architecture":"x64",
         "mirror":"https://raw.githubusercontent.com/actions/python-versions/955bee08215d4a64ebeed41119915bb55c1af231"}
IO = {}
def count(key, amount=1):
    IO[key] = IO.get(key, 0) + amount
def need(value, code):
    if not value:
        raise RuntimeError(code)
def encoded(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",",":"),
                      allow_nan=False).encode("ascii") + b"\n"
def loads(raw):
    def pairs(items):
        result = {}
        for k,v in items:
            need(k not in result, "DUPLICATE_JSON_KEY")
            result[k] = v
        return result
    def invalid(value):
        raise ValueError("NONFINITE_JSON")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid)
def failure(exc, stage):
    return {"stage":stage, "type":type(exc).__name__, "message":str(exc)[:4096],
            "errno":getattr(exc,"errno",None), "filename":getattr(exc,"filename",None),
            "traceback":traceback.format_exc()[:16384]}
def ident(raw):
    return {"bytes":len(raw), "sha256":hashlib.sha256(raw).hexdigest()}
def attributes(s):
    return {"device":str(s.st_dev), "inode":str(s.st_ino), "mode":s.st_mode,
            "permission_octal":oct(stat.S_IMODE(s.st_mode)),
            "uid":s.st_uid, "gid":s.st_gid, "nlink":s.st_nlink, "size":s.st_size,
            "mtime_ns":str(s.st_mtime_ns), "ctime_ns":str(s.st_ctime_ns),
            "regular":stat.S_ISREG(s.st_mode), "symlink":stat.S_ISLNK(s.st_mode),
            "directory":stat.S_ISDIR(s.st_mode)}
def lstat(path):
    count("lstat_attempted")
    result = Path(path).lstat()
    count("lstat_returned")
    return result
def identity_tuple(s):
    return (s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid,s.st_nlink,
            s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def source_read(path, cap):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True)==path, "SOURCE_CANONICAL")
    before = lstat(path)
    need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and
         before.st_uid==os.geteuid() and not before.st_mode&0o022 and
         0<=before.st_size<=cap, "SOURCE_REGULAR_IDENTITY")
    count("source_open_attempted")
    fd = os.open(path, os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    count("source_open_returned")
    try:
        initial = os.fstat(fd)
        chunks,total=[],0
        while True:
            chunk=os.read(fd,min(65536,cap+1-total))
            count("source_read_returned"); count("source_bytes_read",len(chunk))
            total+=len(chunk)
            need(total<=cap,"SOURCE_READ_CAP")
            if not chunk:
                break
            chunks.append(chunk)
        after_fd=os.fstat(fd)
    finally:
        os.close(fd)
    need(identity_tuple(before)==identity_tuple(initial)==identity_tuple(after_fd)==
         identity_tuple(lstat(path)) and total==before.st_size, "SOURCE_CHANGED")
    return b"".join(chunks)
def write_once(path, raw):
    need(type(raw) is bytes and len(raw)<=LIMITS["result_bytes"], "RECEIPT_CAP")
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o600)
    try:
        offset=0
        while offset<len(raw):
            n=os.write(fd,raw[offset:])
            count("write_returned"); count("bytes_written",n)
            need(n>0,"SHORT_WRITE")
            offset+=n
        os.fsync(fd); count("file_fsync_returned")
    finally:
        os.close(fd)
    parent=os.open(Path(path).parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        os.fsync(parent); count("directory_fsync_returned")
    finally:
        os.close(parent)
def audit(event,args):
    if event.startswith("socket.") or event in (
        "subprocess.Popen","os.system","os.fork","os.forkpty","os.exec","os.posix_spawn"):
        raise RuntimeError("DIAGNOSTIC_NO_NETWORK_OR_CHILD")

def observe_executable(report, output):
    supplied=Path(sys.executable)
    report["supplied_executable"]={"path":str(supplied),"lstat":attributes(lstat(supplied))}
    resolved=supplied.resolve(strict=True)
    report["resolved_executable"]=str(resolved)
    before=lstat(resolved)
    report["before"]=attributes(before)
    predicates={"regular":stat.S_ISREG(before.st_mode), "nlink_equals_1":before.st_nlink==1,
        "uid_root_or_current":before.st_uid in (0,os.geteuid()),
        "no_group_or_other_write":not bool(before.st_mode&0o022),
        "size_within_0_to_67108864":0<=before.st_size<=67108864}
    report["old_regular_file_identity_predicates"]=predicates
    report["old_guard_would_pass_on_this_new_observation"]=all(predicates.values())
    report["old_guard_failing_predicates"]=[k for k,v in predicates.items() if not v]
    ancestors=[]
    for p in [resolved.parent,*resolved.parent.parents]:
        need(len(ancestors)<LIMITS["max_ancestors"],"ANCESTOR_CAP")
        ancestors.append({"path":str(p),"lstat":attributes(lstat(p))})
    report["resolved_parent_chain"]=ancestors
    write_once(output/"EXECUTABLE_STAT.json",encoded(report))
    report["proc_self_exe"]={"path":"/proc/self/exe"}
    try:
        link=os.readlink("/proc/self/exe")
        need(len(link)<=4096,"PROC_LINK_CAP")
        report["proc_self_exe"].update(link=link,lstat=attributes(lstat("/proc/self/exe")))
        followed=os.stat("/proc/self/exe")
        report["proc_self_exe"]["followed_stat"]=attributes(followed)
        report["proc_self_exe"]["same_device_inode_as_resolved"]=(
            followed.st_dev==before.st_dev and followed.st_ino==before.st_ino)
    except (OSError,RuntimeError) as exc:
        report["proc_self_exe"]["error"]=failure(exc,"optional_proc_exe_metadata")
    # Read-only measurement, not admission: an old uid/nlink/mode failure is
    # retained verbatim. No result from this read may authorize a control child.
    if not stat.S_ISREG(before.st_mode) or not 0<=before.st_size<=LIMITS["exe_read_bytes"]:
        report["content_read"]={"attempted":False,"reason":"not_regular_or_over_fixed_read_cap"}
        report["after"]=attributes(lstat(resolved))
        return
    item={"attempted":True,"returned":False,"validated":False}
    report["content_read"]=item
    count("executable_open_attempted")
    fd=os.open(resolved,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    count("executable_open_returned")
    try:
        opened=os.fstat(fd)
        item["opened_fstat"]=attributes(opened)
        need(stat.S_ISREG(opened.st_mode) and identity_tuple(opened)==identity_tuple(before),
             "EXECUTABLE_OPEN_IDENTITY_CHANGED")
        digest,total=hashlib.sha256(),0
        while True:
            chunk=os.read(fd,min(65536,LIMITS["exe_read_bytes"]+1-total))
            count("executable_read_returned"); count("executable_bytes_read",len(chunk))
            total+=len(chunk)
            need(total<=LIMITS["exe_read_bytes"],"EXECUTABLE_READ_CAP")
            if not chunk:
                break
            digest.update(chunk)
        final_fd=os.fstat(fd)
        item.update(returned=True,bytes=total,sha256=digest.hexdigest(),
                    final_fstat=attributes(final_fd))
    finally:
        os.close(fd)
    after=lstat(resolved)
    report["after"]=attributes(after)
    need(identity_tuple(before)==identity_tuple(opened)==identity_tuple(final_fd)==
         identity_tuple(after) and total==before.st_size,"EXECUTABLE_CHANGED_DURING_MEASUREMENT")
    item["validated"]=True


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--admission",required=True)
    p.add_argument("--admission-sha256",required=True)
    p.add_argument("--freeze-sha256",required=True)
    p.add_argument("--output",required=True)
    args=p.parse_args()
    start,cpu=time.monotonic(),time.process_time()
    report={"schema":"pft.held24.runtime-file-observation.v1","status":"entered",
        "source_only_template":False,"limits":LIMITS,"errors":[],"io":IO,
        "controls_owner_execs":0,"control_child_launches":0,"control_API_calls":0,
        "helper_launches":0,"ELF_calls":0,"model_calls":0,"network_calls":0,
        "interpreter_admitted_for_controls":False,"old_failure_predicate_proven":False,
        "old_run":{"head":"5c05db83de550bbea9207669127c59698c7175a4",
                   "run_id":"53217020192","job_id":"164798683067"},
        "original_run_stat_was_not_recorded":True,
        "result_file_completion":"Requires external exit0 and full byte readback; not preasserted"}
    out=None
    alarm_count=0
    def alarm(signum,frame):
        nonlocal alarm_count
        alarm_count+=1
        if alarm_count>1:
            os._exit(124)
        raise TimeoutError("DIAGNOSTIC_DEADLINE")
    signal.signal(signal.SIGALRM,alarm)
    signal.signal(signal.SIGXCPU,alarm)
    signal.setitimer(signal.ITIMER_REAL,LIMITS["wall_seconds"],LIMITS["finalization_grace_seconds"])
    try:
        sys.addaudithook(audit)
        os.umask(0o077)
        resource.setrlimit(resource.RLIMIT_CPU,(5,10))
        resource.setrlimit(resource.RLIMIT_AS,(134217728,134217728))
        resource.setrlimit(resource.RLIMIT_FSIZE,(1048576,1048576))
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        out=Path(args.output)
        need(out.is_absolute() and out.resolve(strict=True)==out,"OUTPUT_CANONICAL")
        st=lstat(out)
        need(stat.S_ISDIR(st.st_mode) and st.st_uid==os.geteuid() and not st.st_mode&0o022,
             "OUTPUT_OWNERSHIP")
        # This durable prefix precedes admission/source/interpreter reads. The
        # workflow already opened stdout/stderr and retained its own intent.
        write_once(out/"ENTERED.json",encoded({"schema":"pft.held24.stat-entered.v1",
            "namespace":NAMESPACE,"controls_owner_execs":0,"control_child_launches":0,
            "model_calls":0,"diagnostic_only":True}))
        need(sys.platform=="linux" and sys.implementation.name=="cpython" and
             platform.machine()=="x86_64" and platform.python_version()=="3.13.18",
             "EXACT_ACTIONS_RUNTIME")
        need(os.environ["GITHUB_REPOSITORY"]==REPO and os.environ["GITHUB_REF"]==REF and
             os.environ["GITHUB_EVENT_NAME"]=="push" and os.environ["GITHUB_RUN_ATTEMPT"]=="1",
             "ONE_PUSH_SCOPE")
        run_id=os.environ["GITHUB_RUN_ID"]
        need(run_id.isascii() and run_id.isdecimal() and len(run_id)<=20,"RUN_ID")
        temp=Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
        need(out==temp/(NAMESPACE+"-"+run_id),"OUTPUT_RUN_BINDING")
        root=Path(__file__).resolve().parent.parent
        need(root==Path(os.environ["GITHUB_WORKSPACE"]).resolve(strict=True)/PREFIX,
             "CHECKOUT_SOURCE_LOCATION")
        raw=source_read(Path(args.admission).resolve(strict=True),65536)
        need(ident(raw)["sha256"]==args.admission_sha256,"ROOT_ADMISSION_SHA")
        admission=loads(raw)
        need(admission["root_admitted"] is True and
             admission["diagnostic_only_authorized"] is True and
             admission["controls24_authorized"] is False and admission["model152_authorized"] is False and
             admission["namespace"]==NAMESPACE and admission["repository"]==REPO and
             admission["ref"]==REF and admission["setup_python"]==SETUP and
             admission["limits"]==LIMITS,"DIAGNOSTIC_ONLY_ROOT_ADMISSION")
        event=loads(source_read(Path(os.environ["GITHUB_EVENT_PATH"]).resolve(strict=True),1<<20))
        need(event["before"]==admission["expected_before"] and
             event["after"]==os.environ["GITHUB_SHA"] and event["deleted"] is False,"ROOT_FRESH_PUSH")
        frozen_raw=source_read(root/"SOURCE_FREEZE_V1.json",65536)
        frozen=loads(frozen_raw)
        need(ident(frozen_raw)["sha256"]==args.freeze_sha256==admission["freeze_sha256"],
             "SOURCE_FREEZE_SHA")
        report["source_before"]={}
        for name,expected in sorted(frozen["files"].items()):
            need(type(name) is str and not Path(name).is_absolute() and ".." not in Path(name).parts,
                 "SOURCE_RELATIVE_PATH")
            got=ident(source_read(root/name,1<<20))
            need(got==expected,"SOURCE_BYTES")
            report["source_before"][name]=got
        report["root_admission"]=ident(raw)
        report["execution_identity"]={"run_id":run_id,"run_attempt":1,
            "head":os.environ["GITHUB_SHA"],"before":event["before"],"repository":REPO}
        def short(value,cap=4096):
            if value is None:
                return None
            text=str(value)
            return {"text":text[:cap],"characters":len(text),"truncated":len(text)>cap}
        report["runtime"]={"version":short(sys.version,2048),"implementation":sys.implementation.name,
            "machine":platform.machine(),"uid":os.getuid(),"euid":os.geteuid(),
            "gid":os.getgid(),"egid":os.getegid(),"groups":os.getgroups(),
            "sys_executable":short(sys.executable),"setup_python_output":short(os.environ.get("PFT_EXACT_PYTHON")),
            "setup_python_location":short(os.environ.get("pythonLocation")),
            "runner_image_os":short(os.environ.get("ImageOS"),512),
            "runner_image_version":short(os.environ.get("ImageVersion"),512),
            "isolated":sys.flags.isolated,"dont_write_bytecode":sys.flags.dont_write_bytecode,
            "no_site":sys.flags.no_site,"all_other_environment_values_retained":False}
        report["interpreter"]={}
        observe_executable(report["interpreter"],out)
        report["source_after"]={}
        for name,expected in sorted(frozen["files"].items()):
            got=ident(source_read(root/name,1<<20))
            need(got==expected,"SOURCE_CHANGED_AFTER_OBSERVATION")
            report["source_after"][name]=got
        need(report["source_after"]==report["source_before"] and
             ident(source_read(root/"SOURCE_FREEZE_V1.json",65536))==ident(frozen_raw),
             "FINAL_SOURCE_BINDING")
        need(not any(k=="torch" or k=="transformers" or k=="hepta" or
                     k.startswith(("torch.","transformers.","hepta.","weight_runtime."))
                     for k in sys.modules),"NO_SCIENTIFIC_IMPORTS")
        need(time.monotonic()-start<LIMITS["wall_seconds"],"OBSERVATION_LATE")
        report["status"]="diagnostic_completed"
    except BaseException as exc:
        report["status"]="diagnostic_failed"
        report["errors"].append(failure(exc,"read_only_diagnostic"))
    finally:
        report["owner_prefix_wall_seconds"]=time.monotonic()-start
        report["owner_prefix_cpu_seconds"]=time.process_time()-cpu
        report["cost_scope"]={"prefix":"main entry through this snapshot, excluding final encoding/writes and imports",
            "whole_process_wait4":None,"native_per_query_cpu_rss":None,
            "retention":"workflow keeps original stdout/stderr, entry intent, final or partial files",
            "causality":"new runner observation cannot retrospectively identify unrecorded old-run stat"}
        report["io_before_result_encoding"]=dict(IO)
        # One encoded result is used for both successful file and stdout writes.
        raw=encoded(report)
        retention_errors=[]
        try:
            if out is not None:
                write_once(out/"DIAGNOSTIC_RESULT.json",raw)
        except BaseException as exc:
            retention_errors.append(failure(exc,"result_file_retention"))
        try:
            sys.stdout.buffer.write(raw);sys.stdout.buffer.flush()
        except BaseException as exc:
            retention_errors.append(failure(exc,"result_stdout_retention"))
        if retention_errors:
            report["status"]="diagnostic_failed"
            try:
                sys.stderr.buffer.write(encoded({"schema":"pft.held24.stat-retention-failure.v1",
                    "errors":retention_errors,"original_result":ident(raw),
                    "partial_file_preserved":True}))
                sys.stderr.buffer.flush()
            except BaseException:
                pass
        signal.setitimer(signal.ITIMER_REAL,0)
    return 0 if report["status"]=="diagnostic_completed" and time.monotonic()-start<15 else 1

if __name__=="__main__":
    raise SystemExit(main())
