"""One normal-host dispatch over real main types; no scientific fallback/retry.

Validation-only starts the real artifact-admission binary with zero Python
worker children. Scientific mode requires separately pinned root approval.
"""
import argparse,hashlib,json,os,re,resource,shutil,signal,stat,subprocess,time,traceback,zipfile
from pathlib import Path
from host_wire import canonical,checked,descriptor,parse,stable,token,write
from prepare_dispatch import prepare


def dispatch_environment(normal_job_id):
    """Forward the observed normal parent ID; this is provenance, not authority.

    The accepted syntax is exactly the existing natural400_runtime.bind_job
    predicate. Missing or malformed provenance is rejected before dispatch.
    Production callers pass os.environ's value without a substitute or default.
    """
    if (type(normal_job_id) is not str
        or re.fullmatch('[0-9a-f]{1,32}-[0-9a-f]{1,8}-[0-9a-f]{1,16}',normal_job_id) is None):
        raise ValueError('Original normal runtime job identity required')
    env={k:'1' for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS')}
    env.update(PATH='/usr/bin:/bin',PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1')
    env['HEPTA_RUNTIME_JOB_ID']=normal_job_id
    return env


def file_ref(path,cap):
    path=Path(path)
    if any(p.is_symlink() for p in (path,*path.parents)):raise ValueError('No symbolic archive originals')
    h=hashlib.sha256();n=0
    with path.open('rb') as f:
        before=os.fstat(f.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or not 0<=before.st_size<=cap:
            raise ValueError('Bounded single-link original')
        for block in iter(lambda:f.read(1<<20),b''):h.update(block);n+=len(block)
        after=os.fstat(f.fileno())
    if token(before)!=token(after) or n!=before.st_size:raise ValueError('Original changed during hashing')
    return {'bytes':n,'sha256':h.hexdigest()}


def child_limits():
    # The numerical worker reserves its native child's 25 CPU seconds from
    # the request's 450. The Rust supervisor has a separate soft60/hard450
    # limit so its child can install the frozen425-second scientific limit.
    resource.setrlimit(resource.RLIMIT_CPU,(60,450))
    resource.setrlimit(resource.RLIMIT_AS,(4<<30,4<<30))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))


def validation_child_limits():
    # Validation-only never creates the numeric worker. Its 60-second hard
    # CPU bound is compatible with the pure preparer's 260-second hard bound.
    # The scientific execute path keeps child_limits() exactly unchanged.
    resource.setrlimit(resource.RLIMIT_CPU,(60,60))
    resource.setrlimit(resource.RLIMIT_AS,(4<<30,4<<30))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    if resource.getrlimit(resource.RLIMIT_CPU)!=(60,60):
        raise ValueError('Actual validation-only CPU limit differs')


def main():
    p=argparse.ArgumentParser();p.add_argument('--mode',choices=('validate-only','execute'),required=True)
    p.add_argument('--source-manifest-sha256',required=True)
    p.add_argument('--publication');p.add_argument('--publication-sha256')
    p.add_argument('--authorization');p.add_argument('--authorization-sha256')
    args=p.parse_args();source=Path(__file__).resolve().parent;started=time.monotonic();os.umask(0o077)
    mraw=stable(source/'SOURCE_MANIFEST.json',1<<20)
    if descriptor(mraw)['sha256']!=args.source_manifest_sha256:raise ValueError('Fixed host source manifest')
    mf=parse(mraw);source_before={n:descriptor(checked(source/n,r,1<<20)) for n,r in mf['files'].items()}
    plan=parse(stable(source/'HOST_PLAN.json',65536));execute=args.mode=='execute'
    out=Path(plan['output_parent'])/(plan['execution_output'] if execute else plan['validation_output'])
    out.mkdir(mode=0o700,exist_ok=False);write(out/'SOURCE_MANIFEST.original.json',mraw)
    write(out/'SOURCE_BEFORE.json',canonical(source_before));write(out/'ACTUAL_ARGS.json',canonical(vars(args)))
    error=None;final_errors=[];passed=False;setup=None;exit_code=None;archive=None;child=None
    def save(name,value):return write(out/name,canonical(value))
    try:
        if execute:
            if not all((args.publication,args.publication_sha256,args.authorization,args.authorization_sha256)):
                raise ValueError('Root publication and one-shot authorization required')
            controls={}
            for label,path,sha in [('PUBLICATION',args.publication,args.publication_sha256),('AUTHORIZATION',args.authorization,args.authorization_sha256)]:
                raw=stable(Path(path),65536);write(out/(label+'.original.json'),raw)
                if descriptor(raw)['sha256']!=sha:raise ValueError('Actual root control hash')
                controls[label]=parse(raw)
            pub,auth=controls['PUBLICATION'],controls['AUTHORIZATION']
            if (pub['publication_verified'] is not True or pub['source_manifest_sha256']!=args.source_manifest_sha256
                or pub['worker_source_commit']!=pub['published_commit']
                or pub['worker_source_manifest']!=plan['worker_manifest']
                or auth['execution_authorized'] is not True or auth['new_scientific_dispatches']!=1
                or auth['source_manifest_sha256']!=args.source_manifest_sha256
                or auth['input_metadata']!=plan['metadata']['artifact']
                or auth['idempotency_key']!=plan['stable_ids']['idempotency_key']
                or auth['operation_id']!=plan['stable_ids']['operation_id']
                or auth['generation']!=plan['stable_ids']['generation']
                or auth['reconciles_failed_normal_job']!=plan['prior_failure']['normal_job_id']
                or auth['automatic_retry'] is not False
                or auth['published_commit']!=pub['published_commit']):
                raise ValueError('Fixed complete root publication/input authorization conjunction')
            qualification=auth['runtime_identity_qualification']
            qraw=checked(Path(plan['runtime_identity_result']),qualification['result'],1<<20)
            write(out/'RUNTIME_IDENTITY_QUALIFICATION.original.json',qraw);q=parse(qraw)
            if (q['passed'] is not True or q['error'] is not None or q['finalization_errors']
                or q['scientific_calls']!=0 or q['result']['pure_cases']!=4
                or q['result']['pure_rejected']!=3 or q['result']['rust_tests_passed']!=1
                or q['result']['old17_tests_replayed']!=0
                or q['result']['new_pure_cases']!=0 or q['result']['new_rust_tests']!=0
                or q['original_preparation_failed_status_preserved'] is not True
                or q['result']['propagation_test_normal_job_id']!=plan['identity_preparation_failed_job']
                or q['result']['normal_parent_job_id']!=qualification['normal_job_id']
                or q['source_bindings']['worker_manifest']!=plan['runtime_identity_source_inheritance']['worker_manifest']
                or q['source_bindings']['host_manifest']['sha256']!=plan['runtime_identity_source_inheritance']['host_manifest']['sha256']):
                raise ValueError('Accepted actual normal-parent qualification for these sources')
            if shutil.disk_usage(out).free<plan['outer']['minimum_free_bytes']:
                raise ValueError('Fixed thirteen-GiB complete-prefix disk admission')
        normal_job_id=os.environ.get('HEPTA_RUNTIME_JOB_ID')
        save('RUNTIME_PARENT.original.json',{'schema':'ndu.normal-parent-observation.v1',
            'environment_key':'HEPTA_RUNTIME_JOB_ID','job_id':normal_job_id,'pid':os.getpid(),
            'ppid':os.getppid(),'source':'actual normal parent environment',
            'provenance_only':True,'authority':'DENY_ALL'})
        env=dispatch_environment(normal_job_id)
        setup=prepare(source,out,plan,execute=execute)
        timeout=plan['outer']['dispatcher_timeout_seconds'] if execute else 60
        save('DISPATCH_REQUEST.json',{'argv':setup['argv'],'env':env,'timeout_seconds':timeout,
            'execute':execute,'attempt_limit':1,'new_scientific_dispatches':1 if execute else 0})
        start=time.monotonic()
        with (out/'DISPATCH_STDOUT.original').open('xb') as stdout,(out/'DISPATCH_STDERR.original').open('xb') as stderr:
            child=subprocess.Popen(setup['argv'],cwd=str(out),env=env,stdin=subprocess.DEVNULL,
                stdout=stdout,stderr=stderr,start_new_session=True,
                preexec_fn=child_limits if execute else validation_child_limits)
            save('DISPATCH_START.json',{'pid':child.pid,'argv':setup['argv']})
            try:exit_code=child.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                # The adapter normally stops its numerical child at600s. If
                # the supervisor itself hangs, only its original group is
                # signalled here; the normal job's cgroup remains the final
                #900s bound. This path is FAILED, never a success/clean-close.
                os.killpg(child.pid,signal.SIGKILL);exit_code=child.wait();raise
            finally:
                stdout.flush();stderr.flush();os.fsync(stdout.fileno());os.fsync(stderr.fileno())
                save('DISPATCH_PROCESS.json',{'exit_code':exit_code,'wall_seconds':time.monotonic()-start,
                    'stdout':file_ref(out/'DISPATCH_STDOUT.original',1<<20),
                    'stderr':file_ref(out/'DISPATCH_STDERR.original',1<<20)})
        if exit_code!=0:raise RuntimeError('Actual registered dispatcher did not finish successfully')
        product=parse(stable(out/'dispatch'/('DISPATCH_RESULT.json' if execute else 'VALIDATE_ONLY_RESULT.json'),1<<20))
        if product['passed'] is not True:raise ValueError('Complete native dispatcher return')
        if not execute:
            if product['new_python_child_calls']!=0 or product['new_scientific_calls']!=0:
                raise ValueError('Validation-only executed a scientific child')
            summary=product['actual_body_summary']
        else:
            if (product['new_adapter_dispatch_calls']!=1 or product['native_receipt_matches_intent'] is not True
                or product['authority']!='DENY_ALL'):raise ValueError('Real native receipt and one dispatch')
            summary=product['body_summary'];worker=Path(product['worker_output'])
            # Published adapter uses Digest32::of_parts(tool_id, NUL, key),
            # not the literal idempotency string, as its owned directory.
            expected_name=hashlib.sha256(plan['stable_ids']['tool_id'].encode()+b'\0'
                +plan['stable_ids']['idempotency_key'].encode()).hexdigest()
            if worker.parent!=out/'runs' or worker.name!=expected_name:
                raise ValueError('One exact owned worker operation')
            science=worker/'science';result=parse(stable(science/'RESULT.json',16<<20))
            job_originals={name:parse(stable(science/name,8<<20)) for name in
                ('RUNTIME_PARENT.original.json','ENVIRONMENT_BEFORE.json','ENVIRONMENT_AFTER.json')}
            observed_ids=[job_originals['RUNTIME_PARENT.original.json']['job_id'],
                job_originals['ENVIRONMENT_BEFORE.json']['runtime_job_id'],
                job_originals['ENVIRONMENT_AFTER.json']['runtime_job_id']]
            save('RUNTIME_PARENT_CHAIN.json',{'normal_job_id':normal_job_id,
                'child_observed_job_ids':observed_ids,'all_equal':all(x==normal_job_id for x in observed_ids),
                'originals':{name:file_ref(science/name,8<<20) for name in job_originals},
                'provenance_only':True,'authority':'DENY_ALL'})
            if any(value!=normal_job_id for value in observed_ids):
                raise ValueError('Actual normal parent/child provenance differs')
            final=parse(stable(science/'FINAL_STATUS.json',65536));numeric=parse(stable(science/'NUMERICAL_RESULT.json',2<<20))
            close=parse(stable(science/'records/GROUP_CLOSE.json',2<<20))
            if (result['passed'] is not True or result['errors'] or final['status']!='COMPLETE'
                or numeric['owner_identity']!=parse(stable(out/'INPUT_METADATA.original.json',1<<20))['owner_identity']
                or numeric['private_target_reads']!=0 or numeric['new_encoder_calls']!=0 or numeric['new_fd_calls']!=0
                or close['status']!='ACKNOWLEDGED_COMPLETE' or close['error'] is not None
                or close['storage_failed'] is not False or close['pending_capture_names']
                or close['frontier']['pending_complete_frames']):raise ValueError('Original science and durable-close success')
            save('NUMERIC_RETURN_SUMMARY.json',{'native_runtime_receipt':product['runtime_receipt'],
                'numeric_result':file_ref(science/'NUMERICAL_RESULT.json',2<<20),
                'recursive_ndu_f64_le':numeric['recursive_ndu_f64_le'],'external_ce_f64_le':numeric['external_ce_f64_le'],
                'array_descriptors':len(numeric['arrays']),'original_counts':file_ref(science/'ACTUAL_COUNTS.json',2<<20),
                'full_numeric_runtime_path_observed':True,'new_hard_quality_or_latest_main_CI_claimed':False})
        if summary['tensor_words']!=835449 or summary['leaf_words']!=84:
            raise ValueError('Exact N2/22-block artifact cardinality')
        save('ACTUAL_RETURN.json',product);passed=True
    except BaseException as exc:
        error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
        save('FAILURE.json',error)
    finally:
        try:
            after={n:descriptor(checked(source/n,r,1<<20)) for n,r in mf['files'].items()}
            save('SOURCE_AFTER.json',{'unchanged':after==source_before,'files':after})
            if after!=source_before:raise ValueError('Frozen host source changed')
            if setup is not None:
                w=Path(plan['worker_source_root']);after={r['path']:descriptor(checked(w/r['path'],r,1<<20)) for r in setup['worker_manifest']['members']}
                save('WORKER_SOURCE_AFTER.json',{'unchanged':after==setup['worker_before'],'files':after})
                if after!=setup['worker_before']:raise ValueError('Published worker source changed')
        except BaseException as exc:final_errors.append({'stage':'source_after','error':repr(exc)})
        usage=resource.getrusage(resource.RUSAGE_SELF);children=resource.getrusage(resource.RUSAGE_CHILDREN)
        save('PROCESS.json',{'passed_before_archive':passed,'error':error,'finalization_errors':final_errors,
            'execute':execute,'dispatch_exit_code':exit_code,'wall_seconds':time.monotonic()-started,
            'self_CPU_seconds':usage.ru_utime+usage.ru_stime,'child_CPU_seconds':children.ru_utime+children.ru_stime,
            'automatic_retry':False,'actual_normal_success_separately_required':True})
        try:
            rows={};total=0;cap=plan['outer']['outer_archive_cap_bytes']
            for path in sorted(out.rglob('*')):
                if path.is_symlink():raise ValueError('No symbolic original')
                if not path.is_file():continue
                ref=file_ref(path,cap);total+=ref['bytes']
                if total>cap:raise ValueError('Whole outer inventory byte bound')
                rows[path.relative_to(out).as_posix()]=ref
            manifest=save('FILE_MANIFEST.json',{'files':rows,'inventory_errors':[]})
            names=dict(rows,**{'FILE_MANIFEST.json':manifest});archive_path=out/'COMPLETE_DISPATCH_EVIDENCE.zip'
            with zipfile.ZipFile(archive_path,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=1,allowZip64=True) as z:
                for name in names:z.write(out/name,name)
            with archive_path.open('rb') as f:os.fsync(f.fileno())
            with zipfile.ZipFile(archive_path) as z:
                if z.namelist()!=list(names):raise ValueError('Exact outer member order')
                for name,ref in names.items():
                    h=hashlib.sha256();n=0
                    with z.open(name) as f:
                        for block in iter(lambda:f.read(1<<20),b''):h.update(block);n+=len(block)
                    if {'bytes':n,'sha256':h.hexdigest()}!=ref:raise ValueError('Full archive SHA/CRC/EOF')
            archive={'path':str(archive_path),**file_ref(archive_path,cap),'members':len(names),'full_SHA_CRC_EOF':True}
            save('ARCHIVE_RECEIPT.json',archive)
        except BaseException as exc:final_errors.append({'stage':'archive','error':repr(exc)})
    outcome={'schema':'ndu.numeric-dispatch.actual-normal.v1','passed':passed and error is None and not final_errors,
        'error':error,'finalization_errors':final_errors,'execute':execute,'archive':archive,
        'wall_seconds':time.monotonic()-started,'actual_normal_terminal_separately_required':True}
    save('OUTER_RESULT.json',outcome);print(json.dumps(outcome,sort_keys=True),flush=True)
    if not outcome['passed']:raise SystemExit(1)

if __name__=='__main__':main()
