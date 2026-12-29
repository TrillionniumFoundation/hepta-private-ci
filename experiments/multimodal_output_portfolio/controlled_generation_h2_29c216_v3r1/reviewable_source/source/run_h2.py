"""One root-authorized normal: math, independent full readback, three archives."""
from pathlib import Path
import argparse,json,os,resource,shutil,signal,sys,time,traceback
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import h2_io as io
import h2_qualification_contract as Q
from h2_admission import admit
from h2_supervisor import run as supervise

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--source-sha',required=True)
    p.add_argument('--binding',required=True);p.add_argument('--binding-sha',required=True);p.add_argument('--output',required=True)
    a=p.parse_args();root=Path(a.root).resolve(strict=True);output=Path(a.output)
    io.directory(output,exclusive=True);control=io.directory(output/'control')
    writer=io.Writer(control,file_cap=Q.FILE_CAP,count_cap=Q.MAX_SIDE_FILES,total_cap=Q.META_CAP)
    writer.json('REQUEST.json',vars(a));started=time.monotonic();error=None;secondary=[]
    math_control=reader_control=math_result=reader_result=None;source_before=None;archives={}
    # Children must be allowed to set their declared larger hard limits.
    # Only after the final fork are the parent's own hard limits reduced.
    resource.setrlimit(resource.RLIMIT_CPU,(Q.OUTER_CPU[0],Q.MATH_CPU[1]))
    resource.setrlimit(resource.RLIMIT_AS,(Q.OUTER_AS,Q.MATH_AS));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    def timeout(signum,frame):raise TimeoutError('Fixed outer signal '+str(signum))
    signal.signal(signal.SIGALRM,timeout);signal.signal(signal.SIGXCPU,timeout);signal.alarm(Q.OUTER_WALL)
    def parent_only_limits():
        resource.setrlimit(resource.RLIMIT_CPU,Q.OUTER_CPU)
        resource.setrlimit(resource.RLIMIT_AS,(Q.OUTER_AS,Q.OUTER_AS))
    try:
        admission=admit(root,a.source_sha,a.binding,a.binding_sha)
        if output!=Path(admission['root_binding']['output_root']):raise ValueError('Exact approved fresh output directory')
        writer.json('ADMISSION.json',admission);writer.raw('ROOT_BINDING.original.json',io.read_file(a.binding,Q.META_CAP))
        source_before=admission['source'];writer.json('SOURCE_BEFORE.json',source_before)
        for name,pin in {'SOURCE_MANIFEST.json':io.pin(io.read_file(root/'SOURCE_MANIFEST.json',Q.SOURCE_CAP)),
                         **source_before['files']}.items():
            writer.raw('frozen_source/'+name,io.read_file(root/name,Q.SOURCE_CAP,pin))
        space=shutil.disk_usage(output);writer.json('DISK_BEFORE.json',{'free':space.free,'required':Q.MIN_FREE,
            'all_caps_are_unmeasured_upper_limits':True,'compression_ratio_assumed':False})
        if space.free<Q.MIN_FREE:raise ValueError('Actual filesystem lacks full declared evidence/archive reserve')
        env=dict(os.environ,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
        common=[sys.executable,'-I','-B','-u']
        argv=common+[str(root/'source/run_h2_math.py'),'--root',str(root),'--source-sha',a.source_sha,
            '--binding',a.binding,'--binding-sha',a.binding_sha,'--output',str(output/'math')]
        math_control=supervise(argv,cwd=output,output=control,label='MATH',wall=Q.MATH_WALL+Q.MATH_CLOSE_WALL,
            cpu=Q.MATH_CPU,address_space=Q.MATH_AS,log_cap=Q.LOG_CAP,env=env)
        if (output/'math/PROCESS.json').is_file():
            original=io.read_file(output/'math/PROCESS.json',Q.META_CAP);writer.raw('MATH_PROCESS.original.json',original)
            math_result=json.loads(original)
        argv=common+[str(root/'source/finish_h2.py'),'--root',str(root),'--source-sha',a.source_sha,
            '--math',str(output/'math'),'--output',str(output/'readback'),'--run-identity',a.binding_sha]
        reader_control=supervise(argv,cwd=output,output=control,label='READBACK',wall=Q.READER_WALL,
            cpu=Q.READER_CPU,address_space=Q.READER_AS,log_cap=Q.LOG_CAP,env=env,after_spawn=parent_only_limits)
        for original_name,destination in (('readback/RESULT.json','READBACK_RESULT.original.json'),
            ('readback/MATH_ARCHIVE.json','MATH_ARCHIVE.original.json'),('READBACK_ARCHIVE.json','READBACK_ARCHIVE.original.json')):
            path=output/original_name
            if path.is_file():
                body=io.read_file(path,Q.FILE_CAP);writer.raw(destination,body)
                if original_name=='readback/RESULT.json':reader_result=json.loads(body)
                if original_name.endswith('ARCHIVE.json'):archives[original_name]=json.loads(body)
        if not (math_control['passed'] and reader_control['passed'] and math_result is not None and
            math_result['passed'] is True and reader_result is not None and reader_result['passed'] is True and
            len(archives)==2 and all(x.get('passed') is True and x.get('full_member_sha_and_eof_crc_checked') is True for x in archives.values())):
            raise ValueError('Every math/reader/process/complete archive success gate is mandatory')
    except BaseException as exc:error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    finally:
        signal.alarm(0)
        try:
            after=io.source_inventory(root,a.source_sha,Q.SOURCE_CAP);writer.json('SOURCE_AFTER.json',after)
            if source_before is not None and after!=source_before:raise ValueError('Original source bytes changed')
        except BaseException as exc:secondary.append({'phase':'source_after','error':repr(exc)})
    preliminary={'schema':'ndu.H2.normal-result.v3','profile':Q.PROFILE,'source_manifest_sha256':a.source_sha,
        'binding_sha256':a.binding_sha,'passed_before_control_archive':error is None and not secondary,
        'error':error,'preservation_errors':secondary,'math_control':math_control,'readback_control':reader_control,
        'math_result':math_result,'readback_result':reader_result,'wall_seconds':time.monotonic()-started,
        'new_target_reads':0,'new_encoder_calls':0,'automatic_retry':False,'automatic_adoption':False,
        'gradient_scope':'fixed two empirical directions; target-free normalized H2 full-vector probe'}
    writer.json('RESULT.json',preliminary)
    control_archive=None
    try:
        control_archive=io.make_archive(control,output/'CONTROL.original.zip',file_cap=Q.FILE_CAP,
            count_cap=Q.MAX_SIDE_FILES,total_cap=Q.META_CAP+16*Q.LOG_CAP,archive_cap=128*1024**2)
    except BaseException as exc:secondary.append({'phase':'complete_control_archive','error':repr(exc)})
    passed=preliminary['passed_before_control_archive'] and control_archive is not None and not secondary
    receipt={'schema':'ndu.H2.normal-receipt.v3','passed':passed,'source_manifest_sha256':a.source_sha,
        'binding_sha256':a.binding_sha,'error':error,'preservation_errors':secondary,
        'complete_control_archive':control_archive,'math_and_reader_archives':archives,
        'old_frozen_source_changed':False,'old_scientific_job_replayed':False,'automatic_retry':False}
    io.write_file(output/'OUTER_RECEIPT.json',io.json_bytes(receipt),Q.FILE_CAP)
    print(json.dumps({'schema':receipt['schema'],'passed':passed,
        'receipt_sha256':io.sha(io.read_file(output/'OUTER_RECEIPT.json',Q.FILE_CAP))}),flush=True)
    return 0 if passed else 1

if __name__=='__main__':raise SystemExit(main())
