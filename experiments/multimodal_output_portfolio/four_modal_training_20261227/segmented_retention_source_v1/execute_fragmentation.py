"""One published bounded pure8 job; no scientific calls or automatic retry."""
import argparse,hashlib,json,os,platform,re,resource,shutil,signal,subprocess,sys,time,traceback
from pathlib import Path
IO_SHA='d0bcb897b150d4ff37a7d3a394889feefa09c2e4c7ba90174cdf67dcd42f7b37'
def limits():
    resource.setrlimit(resource.RLIMIT_CPU,(180,200))
    resource.setrlimit(resource.RLIMIT_AS,(2<<30,2<<30))
    resource.setrlimit(resource.RLIMIT_FSIZE,(512<<20,512<<20))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_NOFILE,(128,128));os.nice(15)
def main():
    ap=argparse.ArgumentParser()
    for n in ('source','output','publication','authorization'):ap.add_argument('--'+n,type=Path,required=True)
    for n in ('source-sha','published-commit','publication-sha','authorization-sha'):ap.add_argument('--'+n,required=True)
    a=ap.parse_args();source=a.source;out=a.output;start=time.monotonic()
    if hashlib.sha256((source/'vendor/actor72_io.py').read_bytes()).hexdigest()!=IO_SHA:raise ValueError('Pinned IO helper')
    sys.dont_write_bytecode=True;sys.path[:0]=[str(source/'vendor')]
    from actor72_io import read,record,write,save,identity,manifest,copy_members,preserve
    created=False;child=None;failure=None;errors=[];success=False;process=None;files=None
    try:
        if (not all(p.is_absolute() for p in (source,out,a.publication,a.authorization))
            or source.name!='source' or out!=source.parent/'first_pure8_v1'
            or a.publication!=source.parent/'ROOT_ACTUAL_PUBLICATION.json'
            or a.authorization!=source.parent/'ROOT_INPUT_BINDING.json'
            or any(p.is_symlink() for p in (source,out,a.publication,a.authorization,*source.parents))):raise ValueError('Fixed owned paths')
        for v,n in ((a.source_sha,64),(a.published_commit,40),(a.publication_sha,64),(a.authorization_sha,64)):
            if re.fullmatch('[0-9a-f]{%d}'%n,v) is None:raise ValueError('Actual identities')
        os.umask(0o077);out.mkdir(exist_ok=False);created=True
        files=manifest(source,'SOURCE_MANIFEST.json',a.source_sha)
        raw=read(a.publication,65536);write(out/'PUBLICATION.original.json',raw)
        if identity(raw)['sha256']!=a.publication_sha:raise ValueError('Publication original SHA')
        pub=json.loads(raw)
        if (pub.get('schema')!='ndu.modal4.fragmentation-publication.v1' or pub.get('commit')!=a.published_commit
            or pub.get('source_manifest_sha256')!=a.source_sha or pub.get('publication_verified') is not True
            or pub.get('authorize_once')!='first_pure8_v1' or pub.get('scope')!='synthetic_storage_only'
            or re.fullmatch('[0-9a-f]{40}',pub.get('tree','')) is None):raise ValueError('Actual publication gate')
        raw=read(a.authorization,65536);write(out/'AUTHORIZATION.original.json',raw)
        if identity(raw)['sha256']!=a.authorization_sha:raise ValueError('Authorization original SHA')
        expected={'schema':'ndu.modal4.fragmentation-authorization.v1','execution_authorized':True,
            'source_manifest_sha256':a.source_sha,'synthetic_cases':8,'new_targets':False,
            'new_model_native_LP_codec_calls':0,'automatic_retry':False}
        if json.loads(raw)!=expected:raise ValueError('Only fixed synthetic cases authorized')
        lock=json.loads(read(source/'ENVIRONMENT_LOCK.original.json',65536))
        def environment():
            return {'python':record(lock['python']['path'],16<<20),'dependency_files':{
                k:record(pin['path'],16<<20) for k,pin in lock['dependency_files'].items()}}
        before=environment();save(out/'ENVIRONMENT_BEFORE.original.json',before)
        if (sys.executable!=lock['python']['path'] or platform.python_version()!=lock['version']
            or before['python']!={k:lock['python'][k] for k in ('bytes','sha256')}
            or any(before['dependency_files'][k]!={f:pin[f] for f in ('bytes','sha256')} for k,pin in lock['dependency_files'].items())):raise ValueError('Pinned selected Python/NumPy words')
        disk=shutil.disk_usage(out)
        save(out/'ADMISSION.json',{'free_bytes':disk.free,'minimum_free_bytes':2<<30,
            'normal_job_id':os.environ.get('HEPTA_RUNTIME_JOB_ID'),'child_CPU_soft_hard':(180,200),
            'child_AS':2<<30,'child_wait_seconds':240,'scope':'pure_storage_only'})
        if disk.free<2<<30:raise ValueError('Fixed pure qualification disk reserve')
        frozen=copy_members(source,out/'source',files,'SOURCE_MANIFEST.json')
        command=[lock['python']['path'],'-I','-B',str(frozen/'qualify_fragmentation.py'),
                 '--output',str(out/'qualification'),'--source-sha',a.source_sha]
        env=os.environ.copy()
        for n in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):env[n]='1'
        env['PYTHONDONTWRITEBYTECODE']='1'
        save(out/'CHILD_REQUEST.original.json',{'command':command,'cwd':str(out),'wait_seconds':240,
            'CPU':(180,200),'AS':2<<30,'FSIZE':512<<20,'NOFILE':128,'automatic_retry':False})
        timed_out=False;began=time.monotonic()
        with (out/'stdout.original').open('xb') as stdout,(out/'stderr.original').open('xb') as stderr:
            child=subprocess.Popen(command,cwd=out,env=env,stdout=stdout,stderr=stderr,start_new_session=True,preexec_fn=limits)
            save(out/'CHILD_START.original.json',{'pid':child.pid,'command':command})
            try:code=child.wait(timeout=240)
            except subprocess.TimeoutExpired:timed_out=True;os.killpg(child.pid,signal.SIGKILL);code=child.wait()
            finally:stdout.flush();stderr.flush();os.fsync(stdout.fileno());os.fsync(stderr.fileno())
        process={'exit_code':code,'timed_out':timed_out,'wall_seconds':time.monotonic()-began,
            'stdout':record(out/'stdout.original',4<<20),'stderr':record(out/'stderr.original',4<<20)}
        save(out/'CHILD_PROCESS.original.json',process)
        if code!=0 or timed_out:raise RuntimeError('Pure child failed or timed out')
        raw=read(out/'qualification/RESULT.json',16<<20);value=json.loads(raw)
        save(out/'RESULT_ORIGINAL_IDENTITY.json',identity(raw))
        expected_cases=('Q01_registry_words_aliases','Q02_large_logical_graph','Q03_missing_reordered_tampered_parts',
            'Q04_tail_and_marker','Q05_partial_logical_no_ACK','Q06_target_before_seal','Q07_only191_payloads','Q08_all192_before_callback')
        if (value.get('passed') is not True or value['error'] is not None
            or tuple(x['case'] for x in value['cases'])!=expected_cases or any(x['passed'] is not True for x in value['cases'])
            or len(value['checks'])!=40 or any(x['passed'] is not True for x in value['checks'])
            or value['source_manifest_sha256']!=a.source_sha or value['new_model_native_LP_FD_VJP_codec_target_calls']!=0):raise ValueError('Eight complete cases/40 fixed checks')
        for row in value['original_returns']:
            if record(out/'qualification'/row['name'],16<<20)!={k:row[k] for k in ('bytes','sha256')}:
                raise ValueError('Independent original-return bytes')
        actual_env=json.loads(read(out/'qualification/ENVIRONMENT.original.json',65536))
        if actual_env['numpy_version']!=lock['numpy_version'] or actual_env['numpy_origin']!=lock['numpy_origin']:raise ValueError('Actual imported NumPy identity')
        if manifest(source,'SOURCE_MANIFEST.json',a.source_sha)!=files or manifest(frozen,'SOURCE_MANIFEST.json',a.source_sha)!=files:raise ValueError('Source changed')
        after=environment();save(out/'ENVIRONMENT_AFTER.original.json',after)
        if after!=before:raise ValueError('Selected runtime words changed')
        save(out/'SOURCE_AFTER.json',{'source_manifest_sha256':a.source_sha,'files':files,'unchanged':True});success=True
    except BaseException as error:
        failure={'type':type(error).__name__,'message':str(error),'traceback':traceback.format_exc()}
    finally:
        if child is not None and child.poll() is None:
            try:os.killpg(child.pid,signal.SIGKILL);child.wait()
            except BaseException as e:errors.append({'stage':'child_finalization','error':repr(e)})
        if created:
            def attempt(stage,fn):
                try:return fn()
                except BaseException as e:errors.append({'stage':stage,'error':repr(e)});return None
            attempt('error_original',lambda:save(out/'ERROR.original.json',failure));inner=None
            if (out/'qualification').is_dir():
                inner=attempt('qualification_archive',lambda:preserve(out/'qualification',out/'qualification.original.zip',768<<20))
                attempt('qualification_receipt',lambda:save(out/'qualification.RECEIPT.json',inner))
                if inner is None or not inner['preservation_passed']:errors.append({'stage':'qualification_archive_gate','error':'Full archive incomplete'})
            else:errors.append({'stage':'qualification_not_entered','error':'No original fixture directory'})
            body={'schema':'ndu.modal4.fragmentation-outer.v1','passed':success and failure is None and not errors,
                'error':failure,'finalization_errors':list(errors),'child':process,'qualification_archive':inner,
                'source_manifest_sha256':a.source_sha,'commit':a.published_commit,
                'wall_seconds':time.monotonic()-start,'new_scientific_calls':0}
            attempt('outer_result',lambda:save(out/'OUTER_RESULT.json',body))
            outer=attempt('outer_archive',lambda:preserve(out,Path(str(out)+'.original.zip'),1<<30))
            if outer is None or not outer['preservation_passed']:errors.append({'stage':'outer_archive_gate','error':'Full archive incomplete'})
            receipt={'passed':body['passed'] and not errors,'error':failure,'finalization_errors':errors,'archive':outer,'output':str(out)}
            attempt('outer_receipt',lambda:save(Path(str(out)+'.RECEIPT.json'),receipt))
            print(json.dumps({'passed':receipt['passed'] and not errors,'error':failure,'finalization_errors':errors,
                'archive':None if outer is None else outer['archive_record']},sort_keys=True))
    if not success or failure is not None or errors:raise SystemExit(1)

if __name__=='__main__':main()
