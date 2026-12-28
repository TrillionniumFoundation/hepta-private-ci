"""One source-admitted math child; root must invoke the bounded outer."""
from pathlib import Path
import argparse,json,os,resource,signal,sys,time,traceback
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import h2_io as io
import h2_qualification_contract as Q
from h2_admission import admit,environment,loaded_files

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--source-sha',required=True)
    p.add_argument('--binding',required=True);p.add_argument('--binding-sha',required=True);p.add_argument('--output',required=True)
    a=p.parse_args();root=Path(a.root).resolve(strict=True);output=Path(a.output)
    io.directory(output,exclusive=True)
    writer=io.Writer(output,file_cap=Q.FILE_CAP,count_cap=Q.MAX_SIDE_FILES,total_cap=Q.META_CAP)
    writer.json('REQUEST.json',vars(a));started=time.monotonic();store=None;clients=[];error=None;secondary=[];closed=None;result=None
    resource.setrlimit(resource.RLIMIT_CPU,Q.MATH_CPU);resource.setrlimit(resource.RLIMIT_AS,(Q.MATH_AS,Q.MATH_AS))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    def timeout(signum,frame):raise TimeoutError('Fixed math signal '+str(signum))
    signal.signal(signal.SIGALRM,timeout);signal.signal(signal.SIGXCPU,timeout);signal.alarm(Q.MATH_WALL)
    try:
        admission=admit(root,a.source_sha,a.binding,a.binding_sha)
        if output!=Path(admission['root_binding']['output_root'])/'math':raise ValueError('Exact approved math output')
        writer.json('ADMISSION.json',admission);writer.json('SOURCE_BEFORE.json',admission['source'])
        env=environment(root);writer.json('ENVIRONMENT.json',env)
        from h2_retention import Store
        from h2_experiment import run
        store=Store(output/'evidence',run_identity=admission['run_identity'])
        result=run(root,a.source_sha,store,writer,env,clients)
    except BaseException as exc:
        error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    finally:
        signal.alarm(0)
        if store is not None:
            try:store.begin_closing()
            except BaseException as exc:secondary.append({'phase':'close_transition','error':repr(exc)})
        for client in clients:
            if not client.closed:
                try:client.abort()
                except BaseException as exc:secondary.append({'phase':'native_abort','error':repr(exc)})
        if error is not None:
            try:
                if store is not None:store.snapshot('H2.failed_prefix',error)
                writer.json('FAILED_PREFIX.json',error)
            except BaseException as exc:secondary.append({'phase':'failed_prefix_preservation','error':repr(exc)})
        if store is not None:
            try:closed=store.finish();writer.json('RETENTION_CLOSE.json',closed)
            except BaseException as exc:secondary.append({'phase':'retention_close','error':repr(exc)})
        try:
            after=io.source_inventory(root,a.source_sha,Q.SOURCE_CAP);writer.json('SOURCE_AFTER.json',after)
            if 'admission' in locals() and after!=admission['source']:raise ValueError('Source changed')
            if 'env' in locals():writer.json('LOADED_FILES.json',loaded_files())
        except BaseException as exc:secondary.append({'phase':'source_after','error':repr(exc)})
    passed=error is None and not secondary and result is not None and result['passed'] is True and closed is not None
    usage=resource.getrusage(resource.RUSAGE_SELF)
    process={'schema':'ndu.H2.math-process.v3','source_manifest_sha256':a.source_sha,
        'binding_sha256':a.binding_sha,'passed':passed,'error':error,'preservation_errors':secondary,
        'retention_close':closed,'wall_seconds':time.monotonic()-started,
        'user_cpu_seconds':usage.ru_utime,'system_cpu_seconds':usage.ru_stime,'max_rss_kib':usage.ru_maxrss,
        'new_target_reads':0,'new_encoder_calls':0,'automatic_retry':False}
    writer.json('PROCESS.json',process)
    print(json.dumps({'schema':process['schema'],'passed':passed,'process_sha256':io.sha(io.read_file(output/'PROCESS.json',Q.META_CAP))}),flush=True)
    return 0 if passed else 1

if __name__=='__main__':raise SystemExit(main())
