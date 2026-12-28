"""One root-authorized process; absolute 3600/600/4200 wall and full prefix retention."""
from pathlib import Path
import argparse,json,os,resource,signal,sys,time,traceback
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import am_contract as C
import am_io as io
from am_admission import admit,environment,loaded_files,imported_numpy

class WorkDeadline(RuntimeError):
    """Not an OSError: I/O recovery must not mistake deadline expiry for a retry."""


def main():
    entry=time.monotonic()
    work_expired=False;closing_deadline=None
    def hard_exit(signum=None,frame=None): os._exit(124)
    def arm_closing(at):
        nonlocal closing_deadline
        if closing_deadline is None:closing_deadline=min(entry+C.TOTAL_WALL,at+C.CLOSE_WALL)
        signal.signal(signal.SIGALRM,hard_exit);signal.signal(signal.SIGXCPU,hard_exit)
        if time.monotonic()>=closing_deadline:hard_exit()
        signal.setitimer(signal.ITIMER_REAL,max(.000001,closing_deadline-time.monotonic()))
        return closing_deadline
    def work_timeout(signum,frame):
        nonlocal work_expired
        work_expired=True
        # Arm the irreversible common closing deadline BEFORE unwinding any
        # candidate/retention finally block. Subsequent closure never resets it.
        arm_closing(time.monotonic())
        raise WorkDeadline('Absolute active-mask work deadline; hard closing timer armed')
    signal.signal(signal.SIGALRM,work_timeout);signal.signal(signal.SIGXCPU,work_timeout)
    signal.setitimer(signal.ITIMER_REAL,max(.000001,entry+C.MATH_WALL-time.monotonic()))
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--source-sha',required=True)
    p.add_argument('--binding',required=True);p.add_argument('--binding-sha',required=True);p.add_argument('--output',required=True)
    a=p.parse_args(); root=Path(a.root).resolve(strict=True); output=io.directory(a.output,exclusive=True)
    run=io.directory(output/'run'); writer=io.Writer(run,file_cap=C.RUN_META_CAP,count_cap=64,total_cap=C.RUN_META_CAP)
    writer.json('REQUEST.json',vars(a)); result=None; store=None; error=None; secondary=[]; closed=None; archive=None; archive_report_pin=None
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_CPU,C.CPU)
    resource.setrlimit(resource.RLIMIT_AS,(C.ADDRESS_SPACE,C.ADDRESS_SPACE))
    for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
        os.environ[name]='1'
    try:
        st=os.statvfs(output)
        if st.f_bavail*st.f_frsize<C.FREE_DISK: raise ValueError('Independent 32 GiB free-space admission')
        admission=admit(root,a.source_sha,a.binding,a.binding_sha)
        if str(output)!=admission['root_binding']['output_root']: raise ValueError('Exact root-owned output path')
        writer.json('ADMISSION.json',admission);writer.json('SOURCE_BEFORE.json',admission['source'])
        env=environment(root);writer.json('ENVIRONMENT.json',env)
        from am_retention import Store
        from am_experiment import run as experiment
        writer.json('IMPORTED_NUMPY.json',imported_numpy(env))
        # procfs reports size 0; this is bounded live process metadata, not a pinned regular input.
        with open('/proc/self/status','rb') as f:status_raw=f.read(65537)
        if len(status_raw)>65536:raise ValueError('Bounded full current process status')
        writer.raw('PRE_INPUT_STATUS.original.txt',status_raw);status=status_raw.decode('ascii')
        memory={line.split(':',1)[0]:line.split(':',1)[1].strip() for line in status.splitlines() if ':' in line}
        writer.json('PRE_INPUT_MEMORY.json',memory)
        vm=memory.get('VmSize','').split()
        if len(vm)!=2 or vm[1]!='kB' or int(vm[0])*1024>C.BASELINE_VM_CAP:
            raise ValueError('One GiB pre-input virtual-memory admission; no assumed remaining AS')
        store=Store(run/'evidence',run_identity=admission['run_identity'],absolute_math_deadline=entry+C.MATH_WALL)
        result=experiment(root,a.source_sha,store)
        writer.json('RESULT.json',result)
    except BaseException as exc:
        error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    finally:
        math_end=time.monotonic();deadline=arm_closing(math_end)
        # The same deadline armed by work_timeout is reused, with no new grace.
        def guard():
            if time.monotonic()>=deadline: os._exit(124)
        if store is not None: store.deadline=deadline
        if error is not None:
            guard()
            try: writer.json('FAILED_PREFIX.json',error)
            except BaseException as exc: secondary.append({'phase':'failed_prefix','error':repr(exc)})
        if store is not None:
            guard()
            try:
                closed=store.close();guard();writer.json('RETENTION_CLOSE.json',closed)
            except BaseException as exc:
                secondary.append({'phase':'retention_close','error':repr(exc)})
                guard()
                try:store.preserve_incomplete_index(exc)
                except BaseException as err:secondary.append({'phase':'incomplete_index','error':repr(err)})
        guard()
        try:
            after=io.source_inventory(root,a.source_sha,C.SOURCE_CAP);guard();writer.json('SOURCE_AFTER.json',after)
            if 'admission' in locals() and after!=admission['source']: raise ValueError('Source changed')
            if 'env' in locals(): guard();writer.json('LOADED_FILES.json',loaded_files())
        except BaseException as exc: secondary.append({'phase':'source_after','error':repr(exc)})
        guard();usage=resource.getrusage(resource.RUSAGE_SELF)
        passed=not work_expired and error is None and not secondary and result is not None and result['passed'] is True and closed is not None
        process={'schema':'ndu.active-mask.process.v1','passed':passed,'error':error,'preservation_errors':secondary,
            'source_manifest_sha256':a.source_sha,'binding_sha256':a.binding_sha,'retention_close':closed,
            'math_wall_seconds':math_end-entry,'user_cpu_seconds':usage.ru_utime,'system_cpu_seconds':usage.ru_stime,
            'max_rss_kib':usage.ru_maxrss,'absolute_closing_deadline_seconds_from_entry':deadline-entry,
            'work_deadline_expired':work_expired,
            'new_targets':0,'native_processes':0,'fresh_encoder_calls':0,'automatic_retry':False}
        guard();writer.json('PROCESS.json',process)
        guard()
        try:
            archive=io.make_archive(run,output/'ORIGINALS.zip',file_cap=C.FILE_CAP,count_cap=C.MAX_FILES+64,
                total_cap=C.EVIDENCE_CAP+C.RUN_META_CAP,archive_cap=C.ARCHIVE_CAP)
            guard();archive_report_pin=io.write_file(output/'ARCHIVE_REPORT.json',io.json_bytes(archive),C.ARCHIVE_REPORT_CAP)
        except BaseException as exc:
            secondary.append({'phase':'archive','error':repr(exc)});passed=False
        guard()
        receipt={'schema':'ndu.active-mask.receipt.v1','passed':passed and not secondary,
            'source_manifest_sha256':a.source_sha,'binding_sha256':a.binding_sha,
            'error':error,'preservation_errors':secondary,
            'archive':None if archive is None else {k:archive[k] for k in ('path','bytes','sha256','member_count','passed','full_member_sha_and_eof_crc_checked')},
            'archive_report':None if archive_report_pin is None else {'path':str(output/'ARCHIVE_REPORT.json'),**archive_report_pin},
            'wall_seconds':time.monotonic()-entry,
            'closing_seconds':time.monotonic()-math_end,'deadline_exit_retains_only_prior_durable_prefix':True,
            'scientific_retry_performed':False}
        io.write_file(output/'RECEIPT.json',io.json_bytes(receipt),C.RECEIPT_CAP);guard()
        print(json.dumps({'schema':receipt['schema'],'passed':receipt['passed'],'receipt':str(output/'RECEIPT.json')}),flush=True)
        guard();os._exit(0 if receipt['passed'] else 1)


if __name__=='__main__': main()
