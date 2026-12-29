"""Root-only one-candidate actual hard N2 comparison, with absolute deadlines and complete originals."""
from pathlib import Path
import argparse,json,os,resource,signal,sys,time,traceback
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import gh_contract as R
import gh_io as io
from gh_admission import admit,imported_numpy

class WorkDeadline(RuntimeError):
    """Not an I/O-retry exception; hard closing deadline is already armed."""

def main():
    entry=time.monotonic();work_expired=False;closing_deadline=None;client_slot=[]
    def hard_exit(*unused):
        # Only this run's one created native child; no waits or cleanup I/O after deadline.
        for client in client_slot:
            process=getattr(client,"process",None)
            if process is not None and not client.closed and process.poll() is None:
                try:os.kill(process.pid,signal.SIGKILL)
                except OSError:pass
        os._exit(124)
    def arm_closing(at):
        nonlocal closing_deadline
        if closing_deadline is None:closing_deadline=min(entry+R.TOTAL_WALL,at+R.CLOSE_WALL)
        signal.signal(signal.SIGALRM,hard_exit);signal.signal(signal.SIGXCPU,hard_exit)
        left=closing_deadline-time.monotonic()
        if left<=0:hard_exit()
        signal.setitimer(signal.ITIMER_REAL,left)
        return closing_deadline
    def work_timeout(*unused):
        nonlocal work_expired
        work_expired=True;arm_closing(time.monotonic())
        raise WorkDeadline("Fixed work expired; absolute closing timer armed")
    signal.signal(signal.SIGALRM,work_timeout);signal.signal(signal.SIGXCPU,work_timeout)
    signal.setitimer(signal.ITIMER_REAL,max(.000001,entry+R.MATH_WALL-time.monotonic()))
    p=argparse.ArgumentParser()
    for name in ("root","source-sha","binding","binding-sha","output"):p.add_argument("--"+name,required=True)
    a=p.parse_args();root=Path(a.root).resolve(strict=True)
    if str(root)!=R.SOURCE_ROOT or str(Path(a.output))!=R.OUTPUT_ROOT:
        raise ValueError("Exact new namespace; no old scientific directory reuse")
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_CPU,R.CPU)
    resource.setrlimit(resource.RLIMIT_AS,(R.ADDRESS_SPACE,R.ADDRESS_SPACE))
    for name in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"):os.environ[name]="1"
    output=io.directory(a.output,exclusive=True);run=io.directory(output/"run")
    writer=io.Writer(run,file_cap=R.FILE_CAP,count_cap=96,total_cap=R.RUN_META_CAP)
    writer.json("REQUEST.json",vars(a))
    result=store=error=closed=archive=source_before=admission=archive_report_pin=None
    secondary=[]
    try:
        fs=os.statvfs(output);free=fs.f_bavail*fs.f_frsize
        writer.json("DISK_BEFORE.json",{"free_bytes":free,"required_bytes":R.FREE_DISK,"caps":R.resources()})
        if free<R.FREE_DISK:raise ValueError("Complete evidence/archive disk admission")
        admission=admit(root,a.source_sha,a.binding,a.binding_sha,writer.raw);writer.json("ADMISSION.json",admission)
        source_before=io.source_inventory(root,a.source_sha,R.SOURCE_CAP)
        writer.json("SOURCE_BEFORE.json",source_before);writer.json("ENVIRONMENT.json",admission["environment"])
        from gh_retention import Store
        from gh_load import run as experiment
        writer.json("IMPORTED_NUMPY.json",imported_numpy(admission))
        with open("/proc/self/status","rb") as f:raw=f.read(65537)
        if len(raw)>65536:raise ValueError("Bounded complete process metadata")
        writer.raw("PRE_INPUT_STATUS.original.txt",raw)
        fields={line.split(":",1)[0]:line.split(":",1)[1].strip() for line in raw.decode("ascii").splitlines() if ":" in line}
        writer.json("PRE_INPUT_MEMORY.json",fields);vm=fields.get("VmSize","").split()
        if len(vm)!=2 or vm[1]!="kB" or int(vm[0])*1024>R.BASELINE_VM_CAP:
            raise ValueError("Actual pre-input virtual-memory admission")
        store=Store(run/"evidence",run_identity=admission["run_identity"],absolute_math_deadline=entry+R.MATH_WALL)
        result=experiment(root,a.source_sha,store,client_slot);writer.json("RESULT.json",result)
    except BaseException as exc:
        error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
    finally:
        math_end=time.monotonic();math_usage=resource.getrusage(resource.RUSAGE_SELF)
        deadline=arm_closing(math_end)
        def guard():
            if time.monotonic()>=deadline:hard_exit()
        if store is not None:store.deadline=deadline
        if error is not None:
            guard()
            try:writer.json("FAILED_PREFIX.json",error)
            except BaseException as exc:secondary.append({"phase":"failed_prefix","error":repr(exc)})
        for client in client_slot:
            if not client.closed:
                guard()
                try:client.abort()
                except BaseException as exc:secondary.append({"phase":"native_abort","error":repr(exc)})
        if store is not None:
            guard()
            try:closed=store.close();guard();writer.json("RETENTION_CLOSE.json",closed)
            except BaseException as exc:
                secondary.append({"phase":"retention_close","error":repr(exc)});guard()
                try:store.preserve_incomplete_index(exc)
                except BaseException as other:secondary.append({"phase":"incomplete_index","error":repr(other)})
        guard()
        try:
            after=io.source_inventory(root,a.source_sha,R.SOURCE_CAP)
            guard();writer.json("SOURCE_AFTER.json",after)
            if source_before is not None and after!=source_before:raise ValueError("Frozen source changed")
            if admission is not None:
                import hl_admission
                guard();writer.json("LOADED_FILES.json",hl_admission.loaded_files())
        except BaseException as exc:secondary.append({"phase":"source_after","error":repr(exc)})
        guard();usage=resource.getrusage(resource.RUSAGE_SELF)
        native_ok=(len(client_slot)==1 and client_slot[0].closed and not client_slot[0].failed
                   and client_slot[0].sequence==34 and len(client_slot[0].contexts)==24)
        passed=(not work_expired and error is None and not secondary and result is not None
                and result.get("passed") is True and closed is not None and not store.failed
                and closed["full_readback"]["passed"] is True and native_ok)
        process={"schema":"ndu.gc-hard.process.v1","passed_before_archive":passed,
            "error":error,"preservation_errors":secondary,"source_manifest_sha256":a.source_sha,
            "binding_sha256":a.binding_sha,"retention_close":closed,"math_wall_seconds":math_end-entry,
            "math_user_cpu_seconds":math_usage.ru_utime,"math_system_cpu_seconds":math_usage.ru_stime,
            "user_cpu_until_process":usage.ru_utime,"system_cpu_until_process":usage.ru_stime,
            "max_rss_kib":usage.ru_maxrss,"absolute_closing_deadline_seconds_from_entry":deadline-entry,
            "work_deadline_expired":work_expired,"native_complete":native_ok,"native_processes":len(client_slot),
            "native_commands":tuple(c.sequence for c in client_slot),
            "native_contexts":tuple(len(c.contexts) for c in client_slot),
            "new_targets":0,"fresh_encoder_calls":0,"candidate_proposals":1,"automatic_retry":False,
            "caps":R.resources(),"timings_are_observed_F64_metadata_not_interval_values":True}
        guard();writer.json("PROCESS.json",process);guard()
        try:
            archive=io.make_archive(run,output/"ORIGINALS.zip",file_cap=R.FILE_CAP,count_cap=R.MAX_FILES+768,
                total_cap=R.EVIDENCE_CAP+R.RUN_META_CAP,archive_cap=R.ARCHIVE_CAP)
            guard()
            archive_report_pin=io.write_file(output/"ARCHIVE_REPORT.json",io.json_bytes(archive),R.ARCHIVE_REPORT_CAP)
        except BaseException as exc:secondary.append({"phase":"archive","error":repr(exc)});passed=False
        guard()
        receipt={"schema":"ndu.gc-hard.receipt.v1","passed":passed and not secondary,
            "source_manifest_sha256":a.source_sha,"binding_sha256":a.binding_sha,"error":error,
            "preservation_errors":secondary,"archive":None if archive is None else
                {k:archive[k] for k in ("path","bytes","sha256","member_count","passed","full_member_sha_and_eof_crc_checked")},
            "archive_report":None if archive_report_pin is None else
                {"path":str(output/"ARCHIVE_REPORT.json"),**archive_report_pin},
            "wall_seconds":time.monotonic()-entry,"closing_seconds":time.monotonic()-math_end,
            "deadline_exit_retains_only_prior_durable_prefix":True,"scientific_retry_performed":False,
            "decision_scope":"one actual finite candidate; HOLD is a complete result",
            "automatic_external_adoption":False}
        guard();io.write_file(output/"RECEIPT.json",io.json_bytes(receipt),R.RECEIPT_CAP)
        guard();print(json.dumps({"schema":receipt["schema"],"passed":receipt["passed"],
                                 "receipt":str(output/"RECEIPT.json")}),flush=True)
        guard();os._exit(0 if receipt["passed"] else 1)

if __name__=="__main__":main()
